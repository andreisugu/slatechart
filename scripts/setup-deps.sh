#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$SCRIPT_DIR"

MC_VERSION="${1:-26.4.1}"

echo "📥 Setting up SlateChart dependencies for Minecraft ${MC_VERSION}..."
mkdir -p libs

if [ "$MC_VERSION" = "26.4.1" ]; then
    SERVER_URL="https://piston-data.mojang.com/v1/objects/20079a472e74225dc17f924ae69eb7710b372f58/server.jar"
    LOADER_VER="0.20.1"
    FAPI_VER="0.170.1+26.4.1"
elif [ "$MC_VERSION" = "26.3" ]; then
    SERVER_URL="https://piston-data.mojang.com/v1/objects/33680f5f2ac32864d6d7cf5e56a705fdb3e05f4c/server.jar"
    LOADER_VER="0.20.1"
    FAPI_VER="0.170.0+26.3"
elif [ "$MC_VERSION" = "26.2" ]; then
    SERVER_URL="https://piston-data.mojang.com/v1/objects/823e2250d24b3ddac457a60c92a6a941943fcd6a/server.jar"
    LOADER_VER="0.20.1"
    FAPI_VER="0.161.2+26.2"
else
    echo "❌ Unsupported version preset: $MC_VERSION (Supported: 26.2, 26.3, 26.4.1)"
    exit 1
fi

SERVER_LIBS_DIR="libs/mc-libs-${MC_VERSION}"
FABRIC_MODULES_DIR="libs/fabric-modules-${FAPI_VER}"

# 1. Download the official Mojang server jar and its libraries for this MC line.
if [ ! -f "libs/server-${MC_VERSION}.jar" ] || [ ! -d "$SERVER_LIBS_DIR" ]; then
    echo "⬇️ Downloading Mojang server jar for ${MC_VERSION}..."
    rm -rf "$SERVER_LIBS_DIR" libs/META-INF
    curl -fSL "$SERVER_URL" -o libs/minecraft-server.jar
    echo "📦 Extracting Mojang server libraries..."
    (cd libs && jar -xf minecraft-server.jar "META-INF/versions/${MC_VERSION}/server-${MC_VERSION}.jar" META-INF/libraries)
    mv "libs/META-INF/versions/${MC_VERSION}/server-${MC_VERSION}.jar" "libs/server-${MC_VERSION}.jar"
    mkdir -p "$SERVER_LIBS_DIR"
    find libs/META-INF/libraries -name '*.jar' -exec mv {} "$SERVER_LIBS_DIR/" \;
    rm -rf libs/META-INF
fi

# 2. Download the selected Fabric Loader.
LOADER_JAR="libs/fabric-loader-${LOADER_VER}.jar"
if [ ! -f "$LOADER_JAR" ]; then
    echo "⬇️ Downloading Fabric Loader ${LOADER_VER}..."
    curl -fSL "https://maven.fabricmc.net/net/fabricmc/fabric-loader/${LOADER_VER}/fabric-loader-${LOADER_VER}.jar" -o "$LOADER_JAR"
fi

# 3. Download the selected Fabric API and keep its modules separate by version.
FAPI_JAR="libs/fabric-api-${FAPI_VER}.jar"
if [ ! -f "$FAPI_JAR" ] || [ ! -d "$FABRIC_MODULES_DIR" ]; then
    echo "⬇️ Downloading Fabric API ${FAPI_VER}..."
    rm -rf "$FABRIC_MODULES_DIR" libs/META-INF
    curl -fSL "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/${FAPI_VER}/fabric-api-${FAPI_VER}.jar" -o "$FAPI_JAR"
    (cd libs && jar -xf "${FAPI_JAR##*/}" META-INF/jars)
    mkdir -p "$FABRIC_MODULES_DIR"
    find libs/META-INF/jars -name '*.jar' -exec mv {} "$FABRIC_MODULES_DIR/" \;
    rm -rf libs/META-INF
fi

# build.sh reads this manifest so it always uses the selected dependency set.
printf 'MC_VERSION="%s"\nLOADER_VER="%s"\nFAPI_VER="%s"\n' \
    "$MC_VERSION" "$LOADER_VER" "$FAPI_VER" > libs/active.env.tmp
mv libs/active.env.tmp libs/active.env

echo "✅ Dependencies setup complete in libs/ for Minecraft ${MC_VERSION}."
