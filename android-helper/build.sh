#!/usr/bin/env bash
# Builds out/adb-helper.apk with SDK build-tools only (no Gradle).
# Env: ANDROID_HOME, BUILD_TOOLS (default 34.0.0), HELPER_KEYSTORE + HELPER_KEYSTORE_PASS (optional).
set -euo pipefail
cd "$(dirname "$0")"
SDK=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}
BT=$SDK/build-tools/${BUILD_TOOLS:-34.0.0}
JAR=$SDK/platforms/android-34/android.jar

rm -rf out && mkdir -p out/classes
"$BT/aapt2" compile --dir res -o out/res.zip
"$BT/aapt2" link -o out/unsigned.apk -I "$JAR" --manifest AndroidManifest.xml --java out/gen out/res.zip
javac --release 8 -Xlint:-options -classpath "$JAR" -d out/classes *.java $(find out/gen -name '*.java')
"$BT/d8" --release --min-api 21 --lib "$JAR" --output out $(find out/classes -name '*.class')
(cd out && zip -q unsigned.apk classes.dex)
"$BT/zipalign" -f 4 out/unsigned.apk out/aligned.apk

KS=${HELPER_KEYSTORE:-}
PASS=${HELPER_KEYSTORE_PASS:-android}
if [ -z "$KS" ]; then
  # Throwaway key every build (not in the repo); ADB Manager reinstalls the helper on signature mismatch.
  KS=out/throwaway.keystore
  keytool -genkeypair -keystore "$KS" -storepass "$PASS" -alias helper -keyalg RSA -keysize 2048 \
    -validity 10000 -dname CN=adb-helper -noprompt
fi
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$PASS" --out out/adb-helper.apk out/aligned.apk
"$BT/apksigner" verify --print-certs out/adb-helper.apk | grep -i "SHA-256 digest" | head -1  # which key
echo "built: $(pwd)/out/adb-helper.apk"
