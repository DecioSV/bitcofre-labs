#!/usr/bin/env bash
# BitCofre LABS (Android) — monta o APK assinado sem Gradle/AndroidX:
#   aapt2 (recursos) -> javac -> d8 (dex) -> zipalign -> apksigner
# Só precisa de curl, unzip, zip e python3 no sistema; JDK 17, SDK
# (platform 34 + build-tools 34), Bouncy Castle e jarjar são baixados
# para .tools/ na primeira vez (pasta apagável; nada é instalado no
# sistema). O Bouncy Castle é realocado de org.bouncycastle para
# bitcofre.bc para não colidir com o BC reduzido interno do Android.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
TOOLS="$ROOT/.tools"
mkdir -p "$TOOLS" dist signing app/libs

download() { # url destino
    if [ ! -s "$2" ]; then
        echo "Baixando $(basename "$2")…"
        curl -sL --fail -o "$2" "$1"
    fi
}

bootstrap() {
    # JDK 17 (Temurin)
    if ! ls -d "$TOOLS"/jdk-*/bin/java >/dev/null 2>&1; then
        download "https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse" \
                 "$TOOLS/jdk.tar.gz"
        tar xzf "$TOOLS/jdk.tar.gz" -C "$TOOLS"
    fi
    JAVA_HOME="$(ls -d "$TOOLS"/jdk-* | head -1)"
    export JAVA_HOME
    # Android SDK: platform 34 + build-tools 34 (zips oficiais)
    if [ ! -f "$TOOLS/sdk/platforms/android-34/android.jar" ]; then
        download "https://dl.google.com/android/repository/platform-34-ext7_r03.zip" \
                 "$TOOLS/platform34.zip"
        mkdir -p "$TOOLS/sdk/platforms"
        unzip -q -o "$TOOLS/platform34.zip" -d "$TOOLS/sdk/platforms"
    fi
    if [ ! -x "$TOOLS/sdk/build-tools/34.0.0/aapt2" ]; then
        download "https://dl.google.com/android/repository/build-tools_r34-linux.zip" \
                 "$TOOLS/buildtools34.zip"
        mkdir -p "$TOOLS/sdk/build-tools"
        unzip -q -o "$TOOLS/buildtools34.zip" -d "$TOOLS/sdk/build-tools"
        [ -d "$TOOLS/sdk/build-tools/android-14" ] && \
            mv "$TOOLS/sdk/build-tools/android-14" \
               "$TOOLS/sdk/build-tools/34.0.0"
    fi
    mkdir -p "$TOOLS/sdk/licenses"
    if [ ! -f "$TOOLS/sdk/licenses/android-sdk-license" ]; then
        printf '\n8933bad161af4178b1185d1a37fbf41ea5269c55\nd56f5187479451eabf01fb78af6dfcb131a6481e\n24333f8a63b6825ea9c5514f83c2829b004d1fee\n' \
            > "$TOOLS/sdk/licenses/android-sdk-license"
    fi
    # Bouncy Castle (Argon2id) realocado
    if [ ! -s app/libs/bcprov-relocated.jar ]; then
        download "https://repo.maven.apache.org/maven2/org/bouncycastle/bcprov-jdk18on/1.78.1/bcprov-jdk18on-1.78.1.jar" \
                 "$TOOLS/bcprov.jar"
        download "https://repo.maven.apache.org/maven2/org/pantsbuild/jarjar/1.7.2/jarjar-1.7.2.jar" \
                 "$TOOLS/jarjar.jar"
        for a in asm asm-commons asm-tree asm-analysis asm-util; do
            download "https://repo.maven.apache.org/maven2/org/ow2/asm/$a/9.6/$a-9.6.jar" \
                     "$TOOLS/$a.jar"
        done
        printf 'rule org.bouncycastle.** bitcofre.bc.@1\n' > "$TOOLS/jarjar.rules"
        "$JAVA_HOME/bin/java" \
            -cp "$TOOLS/jarjar.jar:$TOOLS/asm.jar:$TOOLS/asm-commons.jar:$TOOLS/asm-tree.jar:$TOOLS/asm-analysis.jar:$TOOLS/asm-util.jar" \
            org.pantsbuild.jarjar.Main process "$TOOLS/jarjar.rules" \
            "$TOOLS/bcprov.jar" app/libs/bcprov-relocated.jar 2>/dev/null
        echo "Bouncy Castle realocado: app/libs/bcprov-relocated.jar"
    fi
}

if [ "${1:-}" = "--bootstrap" ]; then
    bootstrap
    echo "Ferramentas prontas em .tools/ (JDK: $JAVA_HOME)"
    exit 0
fi

bootstrap
export PATH="$JAVA_HOME/bin:$PATH"
BT="$TOOLS/sdk/build-tools/34.0.0"
ANDROID_JAR="$TOOLS/sdk/platforms/android-34/android.jar"
VERSION="2026-12-22a"
APK="dist/BitCofre-LABS-Android-$VERSION.apk"
BUILD="$ROOT/build"
rm -rf "$BUILD"
mkdir -p "$BUILD/gen" "$BUILD/classes" "$BUILD/dex"

echo "== Recursos (aapt2) =="
"$BT/aapt2" compile --dir app/res -o "$BUILD/res.zip"
"$BT/aapt2" link -o "$BUILD/unsigned.apk" -I "$ANDROID_JAR" \
    --manifest app/AndroidManifest.xml --java "$BUILD/gen" \
    "$BUILD/res.zip"

echo "== Java (javac, alvo 8, minSdk 26) =="
find app/src/main/java "$BUILD/gen" -name '*.java' > "$BUILD/sources.txt"
"$JAVA_HOME/bin/javac" -encoding UTF-8 -source 8 -target 8 \
    -bootclasspath "$ANDROID_JAR" -cp app/libs/bcprov-relocated.jar \
    -d "$BUILD/classes" @"$BUILD/sources.txt" 2>&1 | grep -v "bootstrap class path" || true
"$JAVA_HOME/bin/jar" cf "$BUILD/classes.jar" -C "$BUILD/classes" .

echo "== Dex (d8) =="
"$BT/d8" --min-api 26 --lib "$ANDROID_JAR" --output "$BUILD/dex" \
    "$BUILD/classes.jar" app/libs/bcprov-relocated.jar
(cd "$BUILD/dex" && zip -q "$BUILD/unsigned.apk" classes.dex)
"$BT/zipalign" -f -p 4 "$BUILD/unsigned.apk" "$BUILD/aligned.apk"

echo "== Assinatura =="
# Chave própria do Seu Bit LABS (autoassinada, fora de loja). Quem
# guarda signing/ guarda a identidade do app: atualizações futuras
# precisam da MESMA chave. Ver MANUAL-ANDROID.md.
if [ ! -f signing/bitcofre.keystore ]; then
    umask 077
    PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
    printf 'storePassword=%s\nkeyPassword=%s\nkeyAlias=bitcofre\n' \
        "$PASSWORD" "$PASSWORD" > signing/keystore.properties
    "$JAVA_HOME/bin/keytool" -genkeypair -keystore signing/bitcofre.keystore \
        -alias bitcofre -keyalg RSA -keysize 4096 -validity 10000 \
        -storepass "$PASSWORD" -keypass "$PASSWORD" \
        -dname "CN=Seu Bit LABS, O=Seu Bit LABS, C=BR" >/dev/null 2>&1
    unset PASSWORD
    chmod 600 signing/bitcofre.keystore signing/keystore.properties
    echo "Chave de assinatura criada em signing/ (guarde com cuidado)."
fi
STORE_PASS="$(sed -n 's/^storePassword=//p' signing/keystore.properties)"
"$BT/apksigner" sign --ks signing/bitcofre.keystore \
    --ks-key-alias bitcofre --ks-pass "pass:$STORE_PASS" \
    --key-pass "pass:$STORE_PASS" --out "$APK" "$BUILD/aligned.apk"
unset STORE_PASS
chmod 644 "$APK"

echo "== Verificação =="
"$BT/apksigner" verify --verbose --print-certs "$APK" | head -8
"$BT/aapt2" dump badging "$APK" | grep -E "^package|sdkVersion|targetSdkVersion|application-label:" || true
echo "Permissões pedidas:"
"$BT/aapt2" dump permissions "$APK" || true
(cd dist && sha256sum "$(basename "$APK")" > "$(basename "$APK").sha256")
ls -lh "$APK"
cat "$APK.sha256"
echo "APK pronto: $APK"
