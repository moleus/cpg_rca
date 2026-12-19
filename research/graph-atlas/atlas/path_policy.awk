BEGIN { FS = OFS = "," }
function check(ok, msg) {
    if (!ok) {
        print FILENAME, FNR, msg > "/dev/stderr"
        bad = 1
        exit 1
    }
}
function add(g) {
    if (!n[g]++) keys[++groups] = g
    pool[g] += ($6 > 0)
    files[g] += ($9 > 0)
    narrow[g] += ($11 > 0)
    wide[g] += ($12 > 0)
    base[g] += hit
    lost[g] += (hit && !$12)
    union_wide[g] += (hit || $12)
    union_files[g] += (hit || $25)
    if (cost[$1] != "") {
        pos = ++available[g]
        while (pos > 1 && ordered[g, pos - 1] > cost[$1] + 0) {
            ordered[g, pos] = ordered[g, pos - 1]
            --pos
        }
        ordered[g, pos] = cost[$1] + 0
        at120[g] += (cost[$1] + 0 <= 120)
    }
    changed[g] += (peer_rank[$1] != $14)
    peer_hits[g] += (peer_rank[$1] > 0 && peer_rank[$1] <= 10)
}
FNR == 1 {
    ++part
    if (part == 3 || part == 4) check($8 == "min_extra" && $26 == "initialized" && $42 == "peer_both", "bad file context columns")
    if (part > 4) check($6 == "eligible" && $9 == "eligible_in_files" && $11 == "narrow" && $12 == "wide" && $14 == "initialized" && $25 == "with_40", "bad budget columns")
    next
}
part == 1 { peer[$2] = 1; next }
part == 2 { repo[$1] = $2; mechanism[$1] = $5; next }
part == 3 || part == 4 {
    check($1 in repo && repo[$1] == $2 && !($1 in cost), "bad context join")
    cost[$1] = $8
    before[$1] = $26
    peer_rank[$1] = $42
    next
}
{
    check($1 in repo && repo[$1] == $2 && mechanism[$1] == $3 && !seen[$1]++, "bad join")
    check($1 in cost && before[$1] == $14 && (cost[$1] == "") == (!$6) && (cost[$1] == "0") == ($9 > 0), "invalid budget")
    check($11 <= $12 && $12 <= $9 && $9 <= $25 && $25 <= $6 && ($14 > 0) == ($6 > 0), "invalid stage counts")
    hit = ($14 > 0 && $14 <= 10)
    add("all")
    if ($2 in peer) { add("shared"); next }
    add("disjoint")
    add("disjoint/class/" $3)
    stage = (!$6 ? "pool" : !$9 ? "file" : !$12 ? "no_path" : !$11 ? "wide_only" : "receiver")
    add("disjoint/stage/" stage)
}
END {
    if (bad) exit 1
    check(n["all"] == 341 && n["disjoint"] == 135, "incomplete replay")
    print "group", "n", "in_pool", "in_files", "receiver", "widest", "initialized", "lost_if_required", "ceiling_widest", "ceiling_plus40", "required", "min_cap", "available_plus120", "peer_both", "changed"
    for (i = 1; i <= groups; ++i) {
        g = keys[i]
        need = int((4 * n[g] + 4) / 5)
        print g, n[g], pool[g], files[g], narrow[g], wide[g], base[g], lost[g], union_wide[g], union_files[g], need, ordered[g, need], at120[g] + 0, peer_hits[g], changed[g]
    }
}
