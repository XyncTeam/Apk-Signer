import os
import zipfile
from signer import generate_keystore, sign_apk, verify_apk, detect_engine

HERE = os.path.dirname(os.path.abspath(__file__))
KS = os.path.join(HERE, "keystore", "test.p12")
SRC = os.path.join(HERE, "uploads", "test-unsigned.apk")
OUT = os.path.join(HERE, "signed", "test-signed.apk")
ALIAS = "release"
STORE_PASS = "android"
KEY_PASS = "android"

# 1) minimal APK (just a zip with a manifest so signing has something to chew on)
os.makedirs(os.path.dirname(SRC), exist_ok=True)
manifest = b'<?xml version="1.0" encoding="utf-8"?><manifest package="com.example.test" android:versionCode="1" android:versionName="1.0"></manifest>'
with zipfile.ZipFile(SRC, "w") as z:
    z.writestr("AndroidManifest.xml", manifest)
    z.writestr("classes.dex", b"\x64\x65\x78\x0a\x30\x33\x35\x00\x00\x00\x00")  # tiny fake dex
print("created test APK:", SRC)

# 2) keystore
generate_keystore(KS, ALIAS, STORE_PASS, KEY_PASS)
print("keystore generated:", KS)

# 3) sign
res = sign_apk(SRC, KS, ALIAS, STORE_PASS, KEY_PASS, OUT)
print("engine:", res.engine, "| signed:", res.ok)
if not res.ok:
    print(res.log)
    raise SystemExit(1)
print("signed APK:", OUT)

# 4) verify
v = verify_apk(OUT)
print("verify:", v.ok, "| engine:", v.engine)
print(v.log[:800])
assert v.ok, "verification failed"
print("\nALL GOOD ✅")
