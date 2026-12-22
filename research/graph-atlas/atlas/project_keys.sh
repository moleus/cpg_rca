set -eu
d="$1/provenance"
mkdir -p "$d"
for p in $(jq -r 'keys[]' nineteenth.json); do
    f="$d/$p.json"
    if ! test -f "$f"; then
        curl -fsSL --max-time 35 --retry 3 "https://issues.apache.org/jira/rest/api/2/project/$p?expand=projectKeys" -o "$f.part"
        jq -e --arg p "$p" '.key == $p and (.projectKeys | index($p) != null)' "$f.part" > /dev/null
        mv "$f.part" "$f"
        sleep 1
    fi
    jq -er --arg p "$p" 'select(.key == $p and (.projectKeys | index($p) != null)) | [.key,.id,(.projectKeys | sort | join(" "))] | join(",")' "$f"
done
