BEGIN { FS = OFS = "," }
function check(ok, msg) {
    if (!ok) {
        print FILENAME, FNR, key, msg > "/dev/stderr"
        bad = 1
        exit 1
    }
}
function v(name) {
    check(name in col, "missing " name)
    return $(col[name])
}
function hit(x) { return x > 0 && x <= 10 }
FNR == 1 {
    part++
    for (i in col) delete col[i]
    cols = NF
    for (i=1; i<=NF; i++) {
        check(!($i in col), "duplicate column")
        col[$i] = i
    }
    next
}
{
    check(cols == NF && !index($0, "\""), "invalid simple CSV")
    key = v("issue")
    project = v("repo")
}
part == 1 {
    check(!(key in repo), "duplicate census row")
    repo[key] = project
    wave[key] = v("dataset")
    parent[key] = v("parent")
    tree[key] = v("tree")
    sha[key] = v("java_manifest_sha256")
    selected[key] = v("selected")
    files[key] = v("regular_java")
    check(v("nonregular_java") == 0 && files[key] == v("omitted")+selected[key], "unaccounted file")
    order[++n] = key
    next
}
{
    check(key in repo && repo[key] == project, "unknown issue or wrong repository")
}
part < 4 {
    check(!seen[key]++ && selected[key] == v("selected"), "wrong historical file set")
    gold[key] = v("gold")
    frozen[key] = v("eligible")
    base[key] = v("initialized")
    next
}
{
    s = v("scope")
    check(s == "all" || s == "production" || s == "selected", "unknown scope")
    id = key SUBSEP s
}
part % 2 == 0 {
    check(!build[id]++, "duplicate build")
    check(parent[key] == v("parent") && tree[key] == v("tree"), "wrong revision")
    check(files[key] == v("java") && sha[key] == v("manifest"), "wrong Java blob manifest")
    check(v("parsed") == (s == "all" ? files[key] : s == "selected" ? selected[key] : v("production")), "wrong parsed count")
    check(v("sourceInvocations") == v("scannedSites")+v("unvisitedSites"), "missing sites")
    check(v("scannedSites") == v("siteSource")+v("siteOther")+v("siteUncertain"), "call partition")
    check(v("boundMethods") <= v("methods"), "too many bindings")
    sum = 0
    for (i in col) if (i ~ /^edge_/) sum += v(i)
    check(sum == v("edges"), "edge count")
    if (s == "all") {
        check(sha[key] == v("input_manifest"), "wrong compiler input")
        compiler[key] = v("parsed") OFS v("syntax") OFS v("diagnostics") OFS v("methods") OFS v("boundMethods") OFS v("decl_local") OFS v("decl_parameter") OFS v("decl_instance") OFS v("decl_static") OFS v("boundAccess") OFS v("unboundAccess") OFS v("sourceInvocations") OFS v("siteSource") OFS v("siteOther") OFS v("siteUncertain") OFS v("unvisitedSites") OFS v("anchors") OFS v("logMethods") OFS v("stack") OFS v("frameMethods")
    }
    next
}
{
    check(build[id] && !ranked[id]++, "missing build or duplicate score")
    check(v("gold") == gold[key] && v("eligible") == frozen[key] && base[key] == v("baseline"), "different labels or baseline")
    check(v("gold_mapped") <= v("gold_file") && v("gold_file") <= gold[key], "mapping")
    check(v("receiver_eligible") <= v("receiver_targets") && v("receiver_targets") <= v("gold_mapped"), "path")
    check(v("receiver_eligible") <= v("eligible_mapped") && v("eligible_mapped") <= frozen[key], "candidate mapping")
    check(v("mapped_pool") <= v("pool") && v("receiver_pool") <= v("mapped_pool"), "pool")
    check((v("receiver") > 0) == (frozen[key] > 0), "soft rank dropped a candidate")
    if (key in pool) check(pool[key] == v("pool"), "pool changed across scopes")
    pool[key] = v("pool")
    mapped[id] = v("gold_mapped")
    path[id] = v("receiver_targets")
    if (s == "all") {
        scores[key] = v("gold_file") OFS v("gold_mapped") OFS v("gold_expr") OFS v("values_targets") OFS v("receiver_targets") OFS v("exact_targets") OFS v("bothcall_targets") OFS v("pool") OFS v("mapped_pool") OFS v("eligible_mapped") OFS v("receiver_pool") OFS v("receiver_eligible") OFS v("receiver") OFS v("hard") OFS (hit(base[key]) && !v("receiver_eligible"))
    }
}
END {
    if (bad) exit 1
    check(part >= 5 && part % 2 == 1, "expected census, two baselines, build/rank pairs")
    print "issue,repo,dataset,java,selected,gold,eligible,initialized,verified,parsed,syntax,attribution,methods,bound_methods,local,parameter,instance,static,bound_access,unbound_access,sites,project_sites,other_sites,uncertain_sites,unvisited,anchors,log_mapped,frames,frame_mapped,selected_mapped,selected_path,production_mapped,production_path,gold_file,gold_mapped,gold_expr,values_path,receiver_path,exact_path,bothcall_path,pool,mapped_pool,eligible_mapped,receiver_pool,receiver_eligible,soft,hard,baseline_hit_no_path"
    for (i=1;i<=n;i++) {
        key = order[i]
        check(seen[key] == 1, "missing baseline")
        total = ranked[key,"all"] + ranked[key,"selected"] + ranked[key,"production"]
        check(total == 0 || total == 3, "partial scores")
        check(total == build[key,"all"] + build[key,"selected"] + build[key,"production"], "unscored build")
        printf "%s,%s,%s,%s,%s,%s,%s,%s,%d", key,repo[key],wave[key],files[key],selected[key],gold[key],frozen[key],base[key],(total == 3)
        if (total) print "",compiler[key],mapped[key,"selected"],path[key,"selected"],mapped[key,"production"],path[key,"production"],scores[key]
        else {for (j=10;j<=48;j++) printf ","; print ""}
    }
}
