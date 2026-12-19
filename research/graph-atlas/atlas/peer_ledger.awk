BEGIN {
    FS = OFS = ","
    count = split("external reserve next fourth fifth sixth seventh eighth", batches, " ")
    check(ARGC == count + 4, "expected catalogue, casebook, eight batches and ledger")
}
function check(ok, why) {
    if (!ok) {
        print FILENAME, FNR, why > "/dev/stderr"
        bad = 1
        exit 1
    }
}
function add(group) {
    if (!n[group]++) order[++groups] = group
    if (!seen[group, $2]++) projects[group]++
    hard[group] += ($1 in catalog)
    imported[group] += (section[$1] == "atlas")
    indexed[group] += ($1 in advisor)
    if (ledger) {
        absent[group] += !$7
        below[group] += ($7 && !$9)
        all_targets[group] += $8
        hit[group] += $9
        substantive[group] += $10
    }
}
FNR == 1 {
    ++part
    ledger = (part == count + 3)
    check($1 == "issue" && $2 == "repo", "bad identity columns")
    cols = NF
    if (part == 1) check($0 == "issue,repo,section,parent,fix,fields_sha256", "bad catalogue columns")
    else if (part == 2) check(NF == 2, "bad casebook columns")
    else if (ledger) check($0 == "issue,repo,dataset,model,hypothesis,outside,retrieved,complete,hit,substantive", "bad ledger columns")
    else {
        wave = batches[part - 2]
        check($3 == "fields_sha256" && $7 == "parent" && $8 == "fix", "bad pair columns")
        check(index(FILENAME, "/" wave "-pairs.csv"), "wrong wave order")
    }
    next
}
{
    check(NF == cols && !index($0, "\"") && $1 && $2, "expected a simple CSV row")
}
part == 1 {
    check(!($1 in catalog) && length($4) == 40 && length($5) == 40 && length($6) == 64, "invalid catalogue row")
    catalog[$1] = $2 FS $4 FS $5 FS $6
    section[$1] = $3
    known_project[$2] = known_rev[$4] = known_rev[$5] = known_digest[$6] = 1
    next
}
part == 2 {
    check(!($1 in advisor) && $1 in catalog && index(catalog[$1], $2 FS) == 1, "casebook mismatch")
    advisor[$1] = advisor_project[$2] = 1
    next
}
!ledger {
    check(!($1 in dataset) && !($3 in prior_digest), "duplicate report")
    prior_digest[$3] = 1
    dataset[$1] = wave
    project[$1] = $2
    if ($1 in catalog) {
        check(catalog[$1] == ($2 FS $7 FS $8 FS $3), "revision or digest mismatch")
    } else {
        check(!($2 in known_project) && !($3 in known_digest) && !($7 in known_rev) && !($8 in known_rev), "partial overlap")
    }
    check(($1 in advisor) == ($2 in advisor_project), "partial casebook overlap")
    add("input/" wave)
    add("input/all")
    next
}
{
    check(($1 in dataset) && project[$1] == $2 && dataset[$1] == $3 && !scored[$1]++, "ledger identity mismatch")
    check($10 <= $9 && $9 <= $7 && $8 <= $7, "contradictory outcome")
    add("test/" $3)
    add("test/all")
    if ($2 in known_project) add("test/shared")
    else {
        add("test/disjoint")
        if ($6) add("test/disjoint_outside")
        add("disjoint_class/" $5)
    }
}
END {
    if (bad) exit 1
    check(ledger && n["test/all"] == 341 && n["input/all"] == 2682, "incomplete inputs")
    check(length(catalog) == 9066 && length(advisor) == 3356, "incomplete peer inputs")
    for (k in section) if (section[k] == "atlas") check(k in dataset, "missing Atlas source")
    print "group", "reports", "projects", "catalogue", "section_atlas", "casebook", "missing", "rank_miss", "complete", "hit", "substantive", "required"
    for (i = 1; i <= groups; ++i) {
        g = order[i]
        required = (g ~ /^input\// ? "" : int((4 * n[g] + 4) / 5))
        print g, n[g], projects[g], hard[g], imported[g], indexed[g], absent[g], below[g], all_targets[g], hit[g], substantive[g], required
    }
}
