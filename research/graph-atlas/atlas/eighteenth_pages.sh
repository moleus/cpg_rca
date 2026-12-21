set -eu
D=$1
mkdir -p "$D/jira/EXEC"
offset=0
while :; do
    page=$(printf '%s/jira/EXEC/%05d.json' "$D" "$offset")
    if ! test -f "$page"; then
        curl -fsSL --max-time 90 --retry 4 --get \
            --data-urlencode 'jql=project = "EXEC" AND issuetype = Bug AND resolution = Fixed ORDER BY key DESC' \
            --data-urlencode 'maxResults=500' \
            --data-urlencode 'fields=summary,description,created,resolutiondate' \
            --data-urlencode "startAt=$offset" \
            'https://issues.apache.org/jira/rest/api/2/search' -o "$page.part"
        jq -e --argjson n "$offset" '.startAt==$n and .total>=($n+(.issues|length)) and all(.issues[];.key|startswith("EXEC-"))' "$page.part" >/dev/null
        mv "$page.part" "$page"
    fi
    total=$(jq -er '.total' "$page")
    count=$(jq -er '.issues|length' "$page")
    offset=$((offset+count))
    if test "$offset" -eq "$total"; then break; fi
    test "$count" -gt 0 && test "$offset" -lt "$total" || exit 1
done
keys=$(jq -er 'keys[]' eighteenth.json)
printf '%s\n' prefix,issues,pages,fields_sha256
perl atlas/intake_pages.pl "$D" $keys
