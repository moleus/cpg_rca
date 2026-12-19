#!/bin/sh
set -eu
cd "$(dirname "$0")"
: "${RUN:?set RUN to a new scratch directory}"
echo 'e14f372c7313e45c96aa2534c7edeeb75bef5597f98b6b6e6d186761eaa60594  Whole.java' | sha256sum -c -
sh build.sh
sed '/if(extra!=null)extra.run();/a\        new RootBudget(this).run();' Whole.java > "$RUN/classes/Whole.java"
grep -q 'new RootBudget(this)' "$RUN/classes/Whole.java"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -cp "$RUN/classes" -d "$RUN/classes" "$RUN/classes/Whole.java" RootBudget.java
