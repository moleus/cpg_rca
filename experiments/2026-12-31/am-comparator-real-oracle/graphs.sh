#!/usr/bin/env bash
# One process per version. No shared Joern workspaces.
set -euo pipefail
export LC_ALL=C.UTF-8 JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=2"
w=$(realpath "$1")
ver=$2
cli="$w/$ver/joern-cli"
original="$w/old/research/flow/joern/graph.sc"
for r in 1 2; do
    out="$w/$ver/run$r"
    mkdir -p "$out/cpg"
    cd "$out"
    for src in "$w"/src/*; do
        n=$(basename "$src")
        echo "$ver/$r parsing $n"
        "$cli/joern-parse" -J-Xmx4g "$src" --language JAVASRC --output "$out/cpg/$n.cpg" > "$n.log" 2>&1
        test -s "$out/cpg/$n.cpg"
    done
    # Export an additional list of sites independent of whether the callee resolves.
    # Preserve the original TSV. Run the exact unmodified script as a check below.
    python3 - "$original" <<'PY'
from pathlib import Path
import sys
source = Path(sys.argv[1]).read_text()
marker = '    cpg.call.foreach { c =>'
assert source.count(marker) == 1
source = source.replace('val w = new PrintWriter(out)', 'val w = new PrintWriter(out)\n  val s = new PrintWriter(out + ".sites")')
source = source.replace(marker, marker + r"""
      val site = List(name, c.method.id, c.id, c.lineNumber.getOrElse(-1), c.name)
      s.println((site :+ "-").mkString("\t"))
      Iterator(c).callee(NoResolve).foreach { t => s.println((site :+ t.id.toString).mkString("\t")) }""")
Path('sites.sc').write_text(source.replace('  w.close()', '  s.close()\n  w.close()'))
PY
    "$cli/joern" -J-Xmx4g --script "$out/sites.sc" --param cpgs="$out/cpg" \
        --param out="$out/edges.tsv" > export.log 2>&1
    test -s edges.tsv.sites
    if [[ $r == 1 ]]; then
        "$cli/joern" -J-Xmx4g --script "$original" --param cpgs="$out/cpg" \
            --param out="$out/standard.tsv" > standard.log 2>&1
        diff -q <(sort standard.tsv) <(sort edges.tsv)
    fi
    sha256sum edges.tsv edges.tsv.sites
done
