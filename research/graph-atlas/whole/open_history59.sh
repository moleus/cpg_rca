#!/bin/bash
# Local verification using only public history ledgers through intake 21.
# W, U must be absolute. ARCHIVES contains the three verified historical ZIPs.
set -euo pipefail
umask 077
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
export GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0
export GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false
export GIT_CONFIG_KEY_2=pack.threads GIT_CONFIG_VALUE_2=1
R=$PWD
D="$W/twentythird"
test -d "$D" && test -f "$U/membership.pl" && test -f "$U/pins.pl" || exit 1
test "$(realpath "$W")" = "$W"
test "$(realpath "$U")" = "$U"
test "$(realpath "$ARCHIVES")" = "$ARCHIVES"
echo "0407f792f40ff4c13d1e96c02d65a9be08f9b84c70178791919137e7775b5bd9  $W/peer-hard-audit.csv" | sha256sum --quiet -c -
stage="$U/open59"
mkdir "$stage"
mkdir "$stage/atlas"
for f in rca-1482-lab.zip rca-graph-atlas-lab.zip rca-log-order-lab.zip;do
 ln -s "$ARCHIVES/$f" "$stage/$f"
 echo "$(awk -v k="$f" '$2==k{print $1}' SHA256SUMS)  $stage/$f" |sha256sum --quiet -c -
done
ln -s "$R/results" "$stage/results"
ln -s "$R/twentythird.json" "$stage/twentythird.json"
for f in atlas/{LegacyArchive,AtlasTables,ApacheFields}.pm atlas/{pin_trees,metadata59}.pl atlas/legacy-production.txt;do
 ln -s "$R/$f" "$stage/$f"
done
# Refuse to treat the partial reference as a complete prior registry.
test "$(sha256sum "$U/membership.pl" |cut -d' ' -f1)" = 6158285a0a4ad40e8eb5c9c5ddddb2a42f4c20d6246207a4d6b544791f1a96f4
sed -e '/twentysecond-pairs/d' -e '/intake 22/d' "$U/membership.pl" >"$stage/atlas/members21.pl"
for f in atlas/github_screen59.{pl,t};do
 sed 's/twentysecond-roots/twentyfirst-roots/g' "$f" >"$stage/$f"
done
if grep -q twentysecond "$stage"/atlas/{members21.pl,github_screen59.pl,github_screen59.t};then exit 1;fi
prove atlas/github_links59.t >"$stage/links.test" 2>&1
(cd "$stage"; prove atlas/github_screen59.t >screen.test 2>&1)
for pass in first second;do
 out="$stage/$pass"
 mkdir "$out"
 perl atlas/history_roots.pl "$W" twentythird >"$out/roots.csv"
 perl atlas/github_links59.pl "$D" >"$out/links.csv" 2>"$out/counts.csv"
 (
  cd "$stage"
  perl -Iatlas atlas/members21.pl "$W" "$W/peer-hard-audit.csv" twentythird >"$out/members21.csv"
  perl atlas/github_screen59.pl "$out/roots.csv" "$out/members21.csv" "$out/counts.csv" "$out/links.csv" >"$out/screen21.csv" 2>"$out/screen.err"
 )
 python3 -Bm whole.check_github59 --folder "$out/results" --limited "$out" --private "$out/links.csv" "$D"
done
for f in roots.csv links.csv counts.csv members21.csv screen21.csv results/twentythird-{counts,roots,membership,screen}.csv;do
 cmp "$stage/first/$f" "$stage/second/$f"
done
echo "Matched both passes against intakes through 21. Eligibility pending."
