#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
work=${1:?Usage: bash run.sh NEW_WORK_DIRECTORY [Maven options]}
shift
mkdir -p "$work"
work=$(cd "$work" && pwd)
base=https://repo.maven.apache.org/maven2
fetch(){
  if [[ ! -f $work/$1 ]]; then
    curl -fsSL "$base/$2" -o "$work/$1.part"
    mv "$work/$1.part" "$work/$1"
  fi
  printf '%s  %s\n' "$3" "$work/$1" | sha256sum --check
}
fetch maven.tgz org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.tar.gz 7a9cdf674fc1703d6382f5f330b3d110ea1b512b51f1652846d9e4e8a588d766
fetch csv.jar org/apache/commons/commons-csv/1.10.0/commons-csv-1.10.0-sources.jar 94fa4e32ed1c1aeba053dfac8b69fb7f0d267a70c633ce85ed2a5fa9659be00f
tar -xzf "$work/maven.tgz" -C "$work"
"$work/apache-maven-3.9.9/bin/mvn" -B -ntp -Dmaven.repo.local="$work/m2" "$@" \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath \
  -Dmdep.outputFile="$work/classpath"
python3 build.py "$work"
python3 report.py "$work"
python3 -m unittest -v
