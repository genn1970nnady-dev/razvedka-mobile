#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

ANDROID_JAR="$HOME/android-sdk/platforms/android-34/android.jar"
BUILD_TOOLS="$HOME/android-sdk/build-tools/34.0.0"
JSOUP_JAR="$HERE/libs/jsoup.jar"

OUT="$HERE/build"
APK="razvedka-1.0.0.apk"

export _JAVA_OPTIONS="-Xmx128m -XX:MaxMetaspaceSize=64m -XX:ReservedCodeCacheSize=32m"

echo "== 1/5 aapt2 compile =="
rm -rf "$OUT" && mkdir -p "$OUT/compiled" "$OUT/classes" "$OUT/dex"
aapt2 compile --dir res -o "$OUT/compiled/res.zip"

echo "== 2/5 aapt2 link =="
aapt2 link \
  -o "$OUT/base.apk" \
  -I "$ANDROID_JAR" \
  --manifest AndroidManifest.xml \
  -A assets \
  --min-sdk-version 21 --target-sdk-version 29 \
  --version-code 1 --version-name 1.0 \
  --no-compress \
  "$OUT/compiled/res.zip"

echo "== 3/5 javac =="
find java -name '*.java' > "$OUT/sources.txt"
javac -source 8 -target 8 -encoding UTF-8 -nowarn \
  -classpath "$ANDROID_JAR:$JSOUP_JAR" \
  -d "$OUT/classes" @"$OUT/sources.txt"

echo "== 4/5 d8 =="
find "$OUT/classes" -name '*.class' > "$OUT/classes.txt"
# ВАЖНО: добавили "$JSOUP_JAR" в конец, чтобы он вшился в classes.dex
"$BUILD_TOOLS/d8" --min-api 21 --lib "$ANDROID_JAR" --output "$OUT/dex" @"$OUT/classes.txt" "$JSOUP_JAR"
(cd "$OUT/dex" && zip -q -X "$OUT/base.apk" classes.dex)

echo "== 5/5 zipalign & apksigner =="
zipalign -f -p 4 "$OUT/base.apk" "$OUT/base-aligned.apk"

KS="$HOME/razvedka-mobile/debug.keystore"
if [ ! -f "$KS" ]; then
  keytool -genkeypair -keystore "$KS" -storepass android -keypass android \
    -alias razvedka -keyalg RSA -keysize 2048 -validity 10950 \
    -dname "CN=Razvedka,OU=Fayerprom,O=Fayerprom,L=SPb,C=RU" >/dev/null 2>&1
fi

"$BUILD_TOOLS/apksigner" sign \
  --ks "$KS" --ks-pass pass:android --key-pass pass:android \
  --min-sdk-version 21 --out "$HERE/$APK" "$OUT/base-aligned.apk"

echo "готово: $HERE/$APK"
