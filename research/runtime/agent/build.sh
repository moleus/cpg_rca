#!/bin/sh
set -e
src=$(cd "$(dirname "$0")" && pwd)
out=$1
mkdir -p "$out/rt" "$out/agent"
javac -nowarn -d "$out/rt" "$src/Rt.java"
jar cf "$out/rt.jar" -C "$out/rt" .
javac -nowarn --add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED \
  --add-exports java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED -d "$out/agent" "$src/Agent.java"
printf 'Premain-Class: Agent\nCan-Redefine-Classes: true\n' > "$out/manifest"
jar cfm "$out/agent.jar" "$out/manifest" -C "$out/agent" .
