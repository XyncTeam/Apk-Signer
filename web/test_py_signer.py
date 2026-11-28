import os, zipfile
from py_signer import generate_key, sign_apk, verify_apk

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "uploads", "py-test-unsigned.apk")
OUT = os.path.join(HERE, "signed", "py-test-signed.apk")

# minimal APK
with zipfile.ZipFile(SRC, "w") as z:
    z.writestr("AndroidManifest.xml", b'<manifest package="com.example.py" android:versionCode="1"></manifest>')
    z.writestr("classes.dex", b"\x64\x65\x78\x0a\x30\x33\x35\x00\x00\x00\x00")
    z.writestr("res/values/strings.xml", b'<resources><string name="app">Hi</string></resources>')
    z.writestr("META-INF/old.RSA", b"stale-signature-should-be-removed")

print("signing with pure-python engine...")
key, cert = generate_key()
sign_apk(SRC, OUT, key, cert, alias="release")

print("py verify:", verify_apk(OUT, "release"))
assert verify_apk(OUT, "release")

# ensure stale signature removed
with zipfile.ZipFile(OUT) as z:
    print("entries:", z.namelist())
    assert "META-INF/old.RSA" not in z.namelist()
    assert "META-INF/MANIFEST.MF" in z.namelist()
    assert "META-INF/release.SF" in z.namelist()
    assert "META-INF/release.RSA" in z.namelist()
print("\nPY SIGNER OK ✅")
