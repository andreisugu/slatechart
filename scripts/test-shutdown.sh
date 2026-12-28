#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

./build.sh

if [ -f libs/active.env ]; then
    MC_VERSION=""
    LOADER_VER=""
    FAPI_VER=""
    # shellcheck source=/dev/null
    source libs/active.env
    SERVER_JAR="libs/server-${MC_VERSION}.jar"
    LOADER_JAR="libs/fabric-loader-${LOADER_VER}.jar"
    MC_LIBS_DIR="libs/mc-libs-${MC_VERSION}"
    FABRIC_MODULES_DIR="libs/fabric-modules-${FAPI_VER}"
else
    SERVER_JAR=$(find libs -maxdepth 1 -name 'server-*.jar' -print | LC_ALL=C sort | head -n 1)
    LOADER_JAR=$(find libs -maxdepth 1 -name 'fabric-loader-*.jar' -print | LC_ALL=C sort | head -n 1)
    MC_LIBS_DIR="libs/mc-libs"
    FABRIC_MODULES_DIR="libs/fabric-modules"
fi

TEST_PARENT="${TMPDIR:-/tmp}"
if [ -d /tmp/opencode ]; then
    TEST_PARENT=/tmp/opencode
fi
TEST_BIN=$(mktemp -d "$TEST_PARENT/slatechart-shutdown-test-classes.XXXXXX")
trap 'rm -rf "$TEST_BIN"' EXIT
CP="bin:${SERVER_JAR}:${LOADER_JAR}:${FABRIC_MODULES_DIR}/*:${MC_LIBS_DIR}/*"
javac --release 21 -cp "$CP" -d "$TEST_BIN" \
    src/test/java/xyz/chaonius/webmap/BinaryTileManagerShutdownTest.java
java -cp "$TEST_BIN:$CP" xyz.chaonius.webmap.BinaryTileManagerShutdownTest
