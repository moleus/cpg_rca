#!/bin/sh
# build.sh OUT JUNIT.jar
set -e
src=$(cd "$(dirname "$0")" && pwd)
out=$1
asm=java.base/jdk.internal.org.objectweb.asm
mkdir -p "$out/boot" "$out/tool" "$out/driver"
javac -nowarn -d "$out/boot" "$src/rt/Rt.java" "$src/major/mutation/Config.java"
jar cf "$out/boot.jar" -C "$out/boot" .
javac -nowarn --add-exports $asm=ALL-UNNAMED --add-exports $asm.tree=ALL-UNNAMED --add-exports $asm.commons=ALL-UNNAMED -d "$out/tool" "$src/Instrument.java"
javac -nowarn -cp "$out/boot:$2" -d "$out/driver" "$src/Driver.java"
javac -nowarn -cp "$out/boot" -d "$out/driver" "$src/RunMain.java"
