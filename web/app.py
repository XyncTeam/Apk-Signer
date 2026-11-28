"""APK Signer — a tiny web app to sign Android APKs.

Upload an APK (and optionally your own keystore), and download a signed APK.
Engine selection (see signer.detect_engine):
  * `apksigner`   -> full v1..v4 (needs Android build-tools)
  * `jarsigner`   -> v1 scheme        (needs a JDK)
  * `py` (pure)   -> v1 scheme, no JDK (cryptography + asn1crypto) — works on Vercel

Runtime files (uploads/signed/keystore) live under /tmp on Vercel because the
serverless filesystem is read-only except /tmp.
"""
from __future__ import annotations

import os
import sys
import tempfile
import uuid
from flask import Flask, request, render_template, send_from_directory, url_for
from werkzeug.utils import secure_filename

from signer import (
    generate_keystore,
    sign_apk,
    verify_apk,
    detect_engine,
)

BASE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE, "templates")

# On Vercel serverless the FS is read-only except /tmp.
IS_VERCEL = bool(os.environ.get("VERCEL"))
RUNTIME = tempfile.gettempdir() if IS_VERCEL else BASE
UPLOAD_DIR = os.path.join(RUNTIME, "uploads")
SIGNED_DIR = os.path.join(RUNTIME, "signed")
KS_DIR = os.path.join(RUNTIME, "keystore")
for d in (UPLOAD_DIR, SIGNED_DIR, KS_DIR):
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass  # never crash the serverless bootstrap on FS quirks

ALLOWED = {".apk", ".aab"}
MAX_MB = int(os.environ.get("MAX_UPLOAD_MB", "100"))

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024


def _safe(name: str) -> str:
    base = secure_filename(name or "")
    if not base:
        base = "file"
    return f"{uuid.uuid4().hex}_{base}"


def _allowed(filename: str) -> bool:
    return os.path.splitext(filename)[1].lower() in ALLOWED


def _p12_bytes(key, cert, alias: str, password: str) -> bytes:
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.hazmat.primitives import serialization
    return pkcs12.serialize_key_and_certificates(
        name=alias.encode(),
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(password.encode()),
    )


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", engine=detect_engine(), max_mb=MAX_MB)


@app.route("/sign", methods=["POST"])
def sign():
    apk = request.files.get("apk")
    if not apk or not apk.filename:
        return render_template("index.html", engine=detect_engine(),
                               max_mb=MAX_MB, error="No APK file uploaded.")
    if not _allowed(apk.filename):
        return render_template("index.html", engine=detect_engine(),
                               max_mb=MAX_MB, error="Only .apk / .aab files are allowed.")

    src_name = _safe(apk.filename)
    src_path = os.path.join(UPLOAD_DIR, src_name)
    apk.save(src_path)

    engine = detect_engine()
    alias = (request.form.get("alias") or "release").strip()
    store_pass = request.form.get("store_pass") or "android"
    key_pass = request.form.get("key_pass") or store_pass

    ks_file = request.files.get("keystore")
    py_keypair = None
    ks_download = None

    if ks_file and ks_file.filename:
        ks_name = _safe(ks_file.filename)
        ks_path = os.path.join(KS_DIR, ks_name)
        ks_file.save(ks_path)
        ks_download = ks_name
    else:
        ks_name = f"{uuid.uuid4().hex}_keystore.p12"
        ks_path = os.path.join(KS_DIR, ks_name)
        if engine == "py":
            import py_signer
            key, cert = py_signer.generate_key()
            with open(ks_path, "wb") as f:
                f.write(_p12_bytes(key, cert, alias, store_pass))
            py_keypair = (key, cert)
        else:
            generate_keystore(ks_path, alias, store_pass, key_pass)
        ks_download = ks_name

    out_name = "signed_" + src_name
    out_path = os.path.join(SIGNED_DIR, out_name)

    res = sign_apk(src_path, ks_path, alias, store_pass, key_pass, out_path,
                   engine=engine, py_keypair=py_keypair)
    if not res.ok:
        return render_template("index.html", engine=engine,
                               max_mb=MAX_MB,
                               error="Signing failed:\n" + res.log[:2000])

    verify = verify_apk(out_path, engine=engine)
    return render_template(
        "result.html",
        engine=res.engine,
        verify_engine=verify.engine,
        verified=verify.ok,
        signed_file=out_name,
        keystore_file=ks_download,
        log=res.log[-1500:],
    )


@app.route("/download/<folder>/<filename>")
def download(folder, filename):
    directory = {"signed": SIGNED_DIR, "keystore": KS_DIR}.get(folder)
    if not directory:
        return "not found", 404
    return send_from_directory(directory, filename, as_attachment=True)


@app.route("/health")
def health():
    return {"status": "ok", "engine": detect_engine(), "vercel": IS_VERCEL}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
