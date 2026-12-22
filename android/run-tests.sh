#!/usr/bin/env bash
# Testes do BitCofre Android com dados fictícios:
#  1) núcleo Java na JVM (regras do formato e de segurança);
#  2) compatibilidade cruzada com o código Python real do Linux
#     (../bitcofre-labs, somente leitura): backup/cofre criados pelo
#     núcleo Android abrem no Linux e vice-versa.
set -euo pipefail
cd "$(dirname "$0")"
./build.sh --bootstrap >/dev/null
TOOLS="$PWD/.tools"
JAVA_HOME="$(ls -d "$TOOLS"/jdk-* | head -1)"
export JAVA_HOME PYTHONDONTWRITEBYTECODE=1

FIXTURES="$PWD/build/test-fixtures"
rm -rf "$FIXTURES" build/test-classes
mkdir -p "$FIXTURES" build/test-classes

echo "== Compilando núcleo + testes =="
"$JAVA_HOME/bin/javac" -encoding UTF-8 \
    -cp app/libs/bcprov-relocated.jar -d build/test-classes \
    app/src/main/java/br/seubit/bitcofre/Json.java \
    app/src/main/java/br/seubit/bitcofre/VaultCore.java \
    tests/TestVaultCore.java

run_java() {
    "$JAVA_HOME/bin/java" -Dfile.encoding=UTF-8 \
        -cp "build/test-classes:app/libs/bcprov-relocated.jar" \
        br.seubit.bitcofre.TestVaultCore "$@"
}

echo "== 1) Núcleo Java =="
run_java selftest

echo "== 2) Android -> Linux =="
run_java make-fixture "$FIXTURES"
if [ ! -x "$TOOLS/pyvenv/bin/python" ]; then
    python3 -m venv "$TOOLS/pyvenv"
    "$TOOLS/pyvenv/bin/pip" -q install argon2-cffi cryptography
fi
"$TOOLS/pyvenv/bin/python" tests/cross_test.py verify-android "$FIXTURES"

echo "== 3) Linux -> Android =="
"$TOOLS/pyvenv/bin/python" tests/cross_test.py make-linux "$FIXTURES"
run_java open-fixture "$FIXTURES"
"$TOOLS/pyvenv/bin/python" tests/cross_test.py verify-final "$FIXTURES"

echo "TODOS OS TESTES PASSARAM."
