BEGIN {
    FS = OFS = ","
    count = split("all first later neither outside_sqoop", modes, " ")
}
function check(ok, message) {
    if (!ok) {
        print FILENAME, FNR, message > "/dev/stderr"
        bad = 1
        exit 1
    }
}
function record(group, project, hit, base, full, absent) {
    n[group]++
    wins[group] += hit
    upstream[group] += base
    complete[group] += full
    missing[group] += absent
    if (!seen[group, project]++) projects[group]++
}
FILENAME == ARGV[1] {
    if (FNR == 1) {
        check($0 == "issue,repo,parent_blob,fix_blob,file", "bad blob columns")
        next
    }
    check(NF == 5 && length($3) == 40 && length($4) == 40 && $3 != $4, "bad blob row")
    check(!(($1, $5) in parent), "duplicate path")
    check(!($1 in repo) || repo[$1] == $2, "project mismatch")
    repo[$1] = $2
    for (i = 1; i <= rows; ++i) {
        other = issues[i]
        if (repo[other] != $2 || paths[i] != $5) continue
        if ($3 == parent[other, $5]) common[$1, other, $5] = $3
        if ($3 == fixed[other, $5]) follows[other, $1, $5] = $3
        if ($4 == parent[other, $5]) follows[$1, other, $5] = $4
    }
    issues[++rows] = $1
    paths[rows] = $5
    parent[$1, $5] = $3
    fixed[$1, $5] = $4
    next
}
FILENAME == ARGV[2] {
    if (FNR == 1) {
        check($0 == "first,later,relation,blob,file", "bad relation columns")
        next
    }
    check(NF == 5 && !paired[$1] && !paired[$2] && $1 != $2, "expected disjoint pairs")
    if ($3 == "parent_parent") {
        if (($1, $2, $5) in common) {
            check(common[$1, $2, $5] == $4, "parent mismatch")
            delete common[$1, $2, $5]
        } else {
            check(($2, $1, $5) in common && common[$2, $1, $5] == $4, "parent mismatch")
            delete common[$2, $1, $5]
        }
    } else {
        check($3 == "fix_parent" && ($1, $2, $5) in follows && follows[$1, $2, $5] == $4, "chain mismatch")
        delete follows[$1, $2, $5]
    }
    paired[$1] = "first"
    paired[$2] = "later"
    next
}
FILENAME == ARGV[3] {
    if (FNR == 1) {
        for (i = 1; i <= NF; ++i) c[$i] = i
        split("issue repo clean rank initialized upstream complete missing", fields, " ")
        for (i in fields) check(fields[i] in c, "bad audit columns")
        next
    }
    if (!$(c["clean"])) next
    k = $(c["issue"])
    p = $(c["repo"])
    check(k in repo && repo[k] == p && !scored[k]++, "audit identity mismatch")
    r = $(c["rank"])
    check($(c["initialized"]) == (r > 0 && r <= 10) && $(c["missing"]) == (r == 0), "rank mismatch")
    for (i = 1; i <= count; ++i) {
        g = modes[i]
        if (g == "outside_sqoop" ? p == "sqoop" : (g != "all" && paired[k] && paired[k] != g)) continue
        record(g, p, $(c["initialized"]), $(c["upstream"]), $(c["complete"]), $(c["missing"]))
    }
}
END {
    if (bad) exit 1
    check(rows > 0 && n["all"] > 0, "missing data")
    for (k in repo) check(scored[k], "missing audit issue")
    for (k in common) check(0, "unlisted common parent")
    for (k in follows) check(0, "unlisted chain")
    print "selection", "n", "projects", "initialized", "upstream", "complete", "missing"
    for (i = 1; i <= count; ++i) {
        g = modes[i]
        print g, n[g], projects[g], wins[g], upstream[g], complete[g], missing[g]
    }
}
