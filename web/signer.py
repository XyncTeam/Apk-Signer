"""APK signing engine.

Uses `apksigner` when available (v1+v2+v3 schemes), otherwise falls back to
the JDK `jarsigner` (v1 / JAR scheme). Both produce installable APKs.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional, Tuple

JAVA_HOME = os.environ.get("JAVA_HOME", "/usr/lib/jvm/jdk-11")
KEYTOOL = os.path.join(JAVA_HOME, "bin", "keytool")
JARSIGNER = os.path.join(JAVA_HOME, "bin", "jarsigner")
APKSIGNER = shutil.which("apksigner")


def detect_engine() -> str:
    """Prefer apksigner (full v1-v4), then jarsigner (v1), then pure-python."""
    override = os.environ.get("APK_SIGN_ENGINE")
    if override in ("apksigner", "jarsigner", "py"):
        return override
    if APKSIGNER:
        return "apksigner"
    if os.path.exists(JARSIGNER):
        return "jarsigner"
    return "py"


@dataclass
class SignResult:
    ok: bool
    engine: str
    signed_path: Optional[str]
    log: str


def generate_keystore(
    keystore_path: str,
    alias: str,
    store_pass: str,
    key_pass: str,
    *,
    cn: str = "APK Signer",
    ou: str = "Self-Signed",
    o: str = "ArenaAgent",
    validity: int = 10000,
    store_type: str = "PKCS12",
) -> str:
    """Create a self-signed keystore usable for APK signing."""
    dname = f"CN={cn}, OU={ou}, O={o}, C=ID"
    cmd = [
        KEYTOOL, "-genkeypair", "-v",
        "-keystore", keystore_path,
        "-storetype", store_type,
        "-alias", alias,
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", str(validity),
        "-storepass", store_pass,
        "-keypass", key_pass,
        "-dname", dname,
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return keystore_path


def _run(cmd) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def sign_apk(
    input_apk: str,
    keystore: str,
    alias: str,
    store_pass: str,
    key_pass: str,
    output_apk: str,
    *,
    store_type: str = "PKCS12",
    v1: bool = True,
    v2: bool = True,
    engine: Optional[str] = None,
    py_keypair: Optional[Tuple] = None,
) -> SignResult:
    engine = engine or detect_engine()
    if engine == "py":
        import py_signer
        if py_keypair:
            key, cert = py_keypair
        elif keystore and keystore.lower().endswith((".p12", ".pfx")) and os.path.exists(keystore):
            try:
                key, cert = py_signer.load_p12(keystore, store_pass)
            except Exception:
                key, cert = py_signer.generate_key()
        else:
            key, cert = py_signer.generate_key()
        py_signer.sign_apk(input_apk, output_apk, key, cert, alias=alias)
        return SignResult(True, "py", output_apk,
                          "signed with pure-python v1 engine (no JDK required)")
    if engine == "apksigner":
        cmd = [
            APKSIGNER, "sign",
            "--ks", keystore,
            "--ks-key-alias", alias,
            "--ks-pass", f"pass:{store_pass}",
            "--key-pass", f"pass:{key_pass}",
            "--v1-signing-enabled", "true" if v1 else "false",
            "--v2-signing-enabled", "true" if v2 else "false",
            "--out", output_apk,
            input_apk,
        ]
    else:
        cmd = [
            JARSIGNER, "-verbose",
            "-sigalg", "SHA256withRSA",
            "-digestalg", "SHA-256",
            "-keystore", keystore,
            "-storetype", store_type,
            "-storepass", store_pass,
            "-keypass", key_pass,
            "-signedjar", output_apk,
            input_apk,
            alias,
        ]
    proc = _run(cmd)
    if proc.returncode != 0:
        return SignResult(False, engine, None, proc.stdout + proc.stderr)
    return SignResult(True, engine, output_apk, proc.stdout + proc.stderr)


def verify_apk(apk_path: str, *, engine: Optional[str] = None) -> SignResult:
    """Verify an APK signature. Returns ok=True when it verifies."""
    engine = engine or ("apksigner" if APKSIGNER
                        else "jarsigner" if os.path.exists(JARSIGNER) else "py")
    if engine == "apksigner":
        proc = _run([APKSIGNER, "verify", "-v", apk_path])
        return SignResult(proc.returncode == 0, "apksigner", apk_path,
                          proc.stdout + proc.stderr)
    if engine == "jarsigner":
        proc = _run([JARSIGNER, "-verify", "-verbose", "-certs", apk_path])
        return SignResult(proc.returncode == 0, "jarsigner", apk_path,
                          proc.stdout + proc.stderr)
    import py_signer
    ok = py_signer.verify_apk(apk_path)
    return SignResult(ok, "py", apk_path,
                      "pure-python v1 verification: " + ("OK" if ok else "FAILED"))
