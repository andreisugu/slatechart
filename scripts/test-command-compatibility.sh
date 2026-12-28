#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ensure_server() {
    local mc_version="$1"
    if [ ! -f "libs/server-${mc_version}.jar" ] || [ ! -d "libs/mc-libs-${mc_version}" ]; then
        ./scripts/setup-deps.sh "$mc_version"
    fi
}

ensure_server '26.3'
ensure_server '26.4.1'

ensure_fapi() {
    local version="$1"
    if [ -f "libs/fabric-api-${version}.jar" ] && [ -d "libs/fabric-modules-${version}" ]; then
        return
    fi
    echo "Downloading Fabric API ${version} for compatibility tests..."
    rm -rf "libs/fabric-modules-${version}" libs/META-INF
    curl -fSL "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/${version}/fabric-api-${version}.jar" \
        -o "libs/fabric-api-${version}.jar"
    (cd libs && jar -xf "fabric-api-${version}.jar" META-INF/jars)
    mkdir -p "libs/fabric-modules-${version}"
    find libs/META-INF/jars -name '*.jar' -exec mv {} "libs/fabric-modules-${version}/" \;
    rm -rf libs/META-INF
}

ensure_fapi '0.166.2+26.3'
ensure_fapi '0.170.1+26.4.1'

TEST_PARENT="${TMPDIR:-/tmp}"
if [ -d /tmp/opencode ]; then
    TEST_PARENT=/tmp/opencode
fi
TEST_BIN=$(mktemp -d "$TEST_PARENT/slatechart-command-compatibility.XXXXXX")
trap 'rm -rf "$TEST_BIN"' EXIT
COMPILE_CP='libs/server-26.4.1.jar:libs/fabric-loader-0.20.1.jar:libs/fabric-api-0.170.1+26.4.1.jar:libs/fabric-modules-0.170.1+26.4.1/*:libs/mc-libs-26.4.1/*'
javac --release 21 -cp "$COMPILE_CP" -d "$TEST_BIN" \
    src/main/java/xyz/chaonius/webmap/*.java \
    src/test/java/xyz/chaonius/webmap/WebMapCommandCompatibilityTest.java

for spec in '26.3:0.166.2+26.3' '26.4.1:0.170.1+26.4.1'; do
    MC_VERSION="${spec%%:*}"
    FAPI_VERSION="${spec##*:}"
    RUNTIME_CP="$TEST_BIN:$ROOT_DIR/libs/server-${MC_VERSION}.jar:$ROOT_DIR/libs/fabric-loader-0.20.1.jar:$ROOT_DIR/libs/fabric-api-${FAPI_VERSION}.jar:$ROOT_DIR/libs/fabric-modules-${FAPI_VERSION}/*:$ROOT_DIR/libs/mc-libs-${MC_VERSION}/*"
    echo "Testing /webmap registration on Minecraft ${MC_VERSION} with Fabric API ${FAPI_VERSION}..."
    (cd "$TEST_BIN" && java -cp "$RUNTIME_CP" xyz.chaonius.webmap.WebMapCommandCompatibilityTest)
done
