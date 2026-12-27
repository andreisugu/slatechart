#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🔨 Building SlateChart..."

# Verify dependencies directory exists
if [ ! -d "libs" ]; then
    echo "❌ Error: libs/ directory not found. Please provide required Minecraft/Fabric dependencies in libs/."
    exit 1
fi

# Clean output directory
rm -rf bin
mkdir -p bin

if [ -f libs/active.env ]; then
    MC_VERSION=""
    LOADER_VER=""
    FAPI_VER=""
    # shellcheck source=/dev/null
    source libs/active.env
    if [ -z "$MC_VERSION" ] || [ -z "$LOADER_VER" ] || [ -z "$FAPI_VER" ]; then
        echo "❌ Error: libs/active.env is missing dependency pins."
        exit 1
    fi
    SERVER_JAR="libs/server-${MC_VERSION}.jar"
    LOADER_JAR="libs/fabric-loader-${LOADER_VER}.jar"
    MC_LIBS_DIR="libs/mc-libs-${MC_VERSION}"
    FABRIC_MODULES_DIR="libs/fabric-modules-${FAPI_VER}"
else
    # Fallback for pre-manifest dependency directories.
    SERVER_JAR=$(find libs -maxdepth 1 -name 'server-*.jar' -print | LC_ALL=C sort | head -n 1)
    LOADER_JAR=$(find libs -maxdepth 1 -name 'fabric-loader-*.jar' -print | LC_ALL=C sort | head -n 1)
    MC_LIBS_DIR="libs/mc-libs"
    FABRIC_MODULES_DIR="libs/fabric-modules"
fi

if [ -z "$SERVER_JAR" ] || [ -z "$LOADER_JAR" ]; then
    echo "❌ Error: Could not find the selected server or Fabric Loader jar in libs/."
    echo "💡 Run ./scripts/setup-deps.sh to download dependencies."
    exit 1
fi
if [ ! -d "$MC_LIBS_DIR" ] || [ ! -d "$FABRIC_MODULES_DIR" ]; then
    echo "❌ Error: Selected Minecraft/Fabric library directories are missing."
    echo "💡 Run ./scripts/setup-deps.sh to download dependencies."
    exit 1
fi

echo "📦 Compiling Java sources with ${SERVER_JAR}..."
# --release 21 pins the bytecode target to Java 21 (class major 65) regardless of
# the JDK used to build, so the jar runs on Java 21+ servers. Dependency jars on the
# classpath may be newer (MC 26.x is Java 25 bytecode); javac reads them fine.
javac --release 21 -cp "${SERVER_JAR}:${LOADER_JAR}:${FABRIC_MODULES_DIR}/*:${MC_LIBS_DIR}/*" \
      -d bin src/main/java/xyz/chaonius/webmap/*.java

# Copy mod metadata and assets
echo "📄 Packaging resources..."
cp -R -- src/main/resources/* bin/

# Extract version from fabric.mod.json
VERSION=$(grep '"version"' src/main/resources/fabric.mod.json | head -n 1 | sed -E 's/.*"version"[[:space:]]*:[[:space:]]*"([^"]+)".*/\1/')
JAR_NAME="slatechart-${VERSION}.jar"

# Package into mod jar
echo "📦 Creating ${JAR_NAME}..."
rm -f slatechart-*.jar
(cd bin && jar -cf "../${JAR_NAME}" ./*)

echo "✅ Build successful: ${JAR_NAME} ($(du -h "${JAR_NAME}" | cut -f1))"
