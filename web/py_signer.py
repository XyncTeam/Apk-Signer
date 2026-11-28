"""Pure-Python APK/JAR v1 signer (no Java required).

Builds a valid JAR v1 signature (MANIFEST.MF + <alias>.SF + <alias>.RSA
PKCS#7 SignedData) so APKs can be signed on runtimes without a JDK
(e.g. Vercel serverless). Signed APKs are installable on Android devices
(v1 scheme only — not v2/v3/v4, and not Google Play compliant).

Uses `cryptography` for keys/certs/signing and `asn1crypto` for the CMS
PKCS#7 structure.
"""
from __future__ import annotations

import hashlib
import zipfile
from typing import Optional, Tuple

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.x509.oid import NameOID

import asn1crypto.cms
import asn1crypto.x509 as ac_x509


def _b64(b: bytes) -> str:
    import base64
    return base64.b64encode(b).decode("ascii")


def generate_key(
    cn: str = "APK Signer",
    o: str = "ArenaAgent",
    validity_days: int = 10000,
) -> Tuple[rsa.RSAPrivateKey, x509.Certificate]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, cn),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, o),
        x509.NameAttribute(NameOID.COUNTRY_NAME, "ID"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(_now())
        .not_valid_after(_now(validity_days))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    return key, cert


def _now(days: int = 0):
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone.utc) + timedelta(days=days)


def load_p12(path: str, password: str) -> Tuple[rsa.RSAPrivateKey, x509.Certificate]:
    with open(path, "rb") as f:
        data = f.read()
    key, cert, _ = pkcs12.load_key_and_certificates(
        data, password.encode() if password else None
    )
    if key is None or cert is None:
        raise ValueError("PKCS12 keystore missing key or cert")
    return key, cert


def _sha256(b: bytes) -> bytes:
    return hashlib.sha256(b).digest()


def _build_manifest(entries: list) -> Tuple[bytes, dict]:
    """entries: list of (name, sha256_digest_bytes). Returns (manifest_bytes, {name: section_bytes})."""
    main = "Manifest-Version: 1.0\r\nCreated-By: APK Signer (pure-python)\r\n\r\n"
    sections = {}
    body = ""
    for name, dig in entries:
        sec = "Name: %s\r\nSHA-256-Digest: %s\r\n\r\n" % (name, _b64(dig))
        sections[name] = sec.encode("utf-8")
        body += sec
    manifest = (main + body).encode("utf-8")
    return manifest, sections


def _build_sf(manifest: bytes, sections: dict) -> bytes:
    main = (
        "Signature-Version: 1.0\r\n"
        "Created-By: APK Signer (pure-python)\r\n"
        "SHA-256-Digest-Manifest: %s\r\n\r\n" % _b64(_sha256(manifest))
    )
    body = ""
    for name, sec_bytes in sections.items():
        body += "Name: %s\r\nSHA-256-Digest: %s\r\n\r\n" % (name, _b64(_sha256(sec_bytes)))
    return (main + body).encode("utf-8")


def _build_pkcs7(private_key, cert: x509.Certificate, sf_bytes: bytes) -> bytes:
    from asn1crypto import algos
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    ac_cert = ac_x509.Certificate.load(cert_der)
    signature = private_key.sign(sf_bytes, padding.PKCS1v15(), hashes.SHA256())

    eci = asn1crypto.cms.ContentInfo()
    eci["content_type"] = asn1crypto.cms.ContentType("data")
    eci["content"] = sf_bytes

    signer_info = asn1crypto.cms.SignerInfo()
    signer_info["version"] = 1
    signer_info["sid"] = asn1crypto.cms.IssuerAndSerialNumber({
        "issuer": ac_cert.subject,
        "serial_number": ac_cert.serial_number,
    })
    signer_info["digest_algorithm"] = algos.DigestAlgorithm({"algorithm": "sha256"})
    signer_info["signature_algorithm"] = algos.SignedDigestAlgorithm({"algorithm": "sha256_rsa"})
    signer_info["signature"] = signature

    sd = asn1crypto.cms.SignedData()
    sd["version"] = 1
    sd["digest_algorithms"] = asn1crypto.cms.DigestAlgorithms([
        algos.DigestAlgorithm({"algorithm": "sha256"})
    ])
    sd["encap_content_info"] = eci
    sd["certificates"] = asn1crypto.cms.CertificateSet([ac_cert])
    sd["signer_infos"] = asn1crypto.cms.SignerInfos([signer_info])

    ci = asn1crypto.cms.ContentInfo()
    ci["content_type"] = asn1crypto.cms.ContentType("signed_data")
    ci["content"] = sd
    return ci.dump()


def sign_apk(
    input_apk: str,
    output_apk: str,
    private_key,
    cert: x509.Certificate,
    alias: str = "release",
) -> str:
    # collect digestable entries
    entries = []
    with zipfile.ZipFile(input_apk, "r") as zin:
        infos = zin.infolist()
        raw = {i.filename: zin.read(i.filename) for i in infos}

    for name in raw:
        if name.upper().startswith("META-INF/"):
            base = name.upper().split("/")[-1]
            if base in ("MANIFEST.MF",) or base.endswith((".SF", ".RSA", ".DSA", ".EC")):
                continue  # drop any pre-existing signature
        entries.append((name, _sha256(raw[name])))

    manifest, sections = _build_manifest(entries)
    sf = _build_sf(manifest, sections)
    pkcs7 = _build_pkcs7(private_key, cert, sf)

    with zipfile.ZipFile(output_apk, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in raw.items():
            if name.upper().startswith("META-INF/"):
                base = name.upper().split("/")[-1]
                if base in ("MANIFEST.MF",) or base.endswith((".SF", ".RSA", ".DSA", ".EC")):
                    continue
            zi = zipfile.ZipInfo(name)
            zout.writestr(zi, data)
        zout.writestr("META-INF/MANIFEST.MF", manifest)
        zout.writestr("META-INF/%s.SF" % alias, sf)
        zout.writestr("META-INF/%s.RSA" % alias, pkcs7)
    return output_apk


def verify_apk(apk: str, alias: Optional[str] = None) -> bool:
    """Lightweight verification: re-check PKCS#7 signature over the .SF.

    Auto-detects the alias by scanning META-INF for a .RSA/.SF pair when
    no alias is supplied.
    """
    with zipfile.ZipFile(apk, "r") as z:
        names = set(z.namelist())
        if "META-INF/MANIFEST.MF" not in names:
            return False
        if alias is None:
            cand = [n for n in names
                    if n.startswith("META-INF/") and n.endswith(".RSA")]
            if not cand:
                return False
            alias = cand[0][len("META-INF/"):-len(".RSA")]
        sf_name = "META-INF/%s.SF" % alias
        rsa_name = "META-INF/%s.RSA" % alias
        if sf_name not in names or rsa_name not in names:
            return False
        sf = z.read(sf_name)
        pkcs7 = asn1crypto.cms.ContentInfo.load(z.read(rsa_name))
        sd = pkcs7["content"]
        si = sd["signer_infos"][0]
        cert_der = sd["certificates"][0].dump()
        cert = x509.load_der_x509_certificate(cert_der)
        pub = cert.public_key()
        try:
            pub.verify(
                bytes(si["signature"]),
                sf,
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
            return True
        except Exception:
            return False
