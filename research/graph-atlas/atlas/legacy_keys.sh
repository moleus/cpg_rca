set -eu
root=$(cd "$1" && pwd)
d="$root/nineteenth"
reader="$root/reader19"
atlas=$(pwd)
out=$2
mkdir "$out"
mkdir "$out/results"
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
for f in nineteenth.json rca-*.zip; do
    ln -s "$atlas/$f" "$out/$f"
done
for f in results/kafka.csv results/flink.csv results/zookeeper.csv results/nineteenth-cohort.csv; do
    ln -s "$atlas/$f" "$out/$f"
done
later="eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth"
for wave in external reserve next fourth fifth sixth seventh $later; do
    ln -s "$atlas/results/$wave-pairs.csv" "$out/results/"
done
for wave in $later; do
    ln -s "$atlas/results/$wave-overlap.csv" "$out/results/"
done
perl atlas/renamed_projects.pl "$d" "$out/legacy-pairs.csv" > "$out/renamed.csv"
cmp "$out/renamed.csv" results/nineteenth-renamed.csv
cat results/nineteenth-pairs.csv > "$out/results/nineteenth-pairs.csv"
sed '1d' "$out/legacy-pairs.csv" >> "$out/results/nineteenth-pairs.csv"
awk -F, 'BEGIN {OFS=","}
    FNR==NR {if ($5==1) u++; if ($6==1) c++; if ($7==1) a++; next}
    $1=="CAUSEWAY" {if ($5!=0 || $6!=0 || $7!=0) exit 1; $5=u; $6=c; $7=a}
    {print}' results/nineteenth-renamed.csv results/nineteenth-link.csv > "$out/results/nineteenth-link.csv"
cd "$out"
perl -I"$atlas/atlas" "$reader/project_census.pl" "$d" 0.06 nineteenth > results/nineteenth-census.csv
perl -I"$atlas/atlas" "$reader/check_inputs.pl" --reuse "$root/nineteenth-history.csv" "$root" "$root/peer-hard-audit.csv" "$root/casebook-peer.txt" nineteenth > results/nineteenth-overlap.csv
perl -I"$atlas/atlas" "$reader/project_observations.pl" --nineteenth "$root" 90 > results/nineteenth-observations.csv
perl -I"$atlas/atlas" "$reader/project_observations.pl" --nineteenth "$root" 90 --opaque > results/nineteenth-opaque.csv
for t in pairs census overlap observations opaque; do
    file="results/nineteenth-$t.csv"
    grep -v '^CAUSEWAY-' "$file" > "original-$t.csv"
    cmp "original-$t.csv" "$atlas/$file"
    awk 'NR==1 || /^CAUSEWAY-/' "$file" > "additional-$t.csv"
    test "$(wc -l < "additional-$t.csv")" -eq 6
done
cmp additional-pairs.csv legacy-pairs.csv
