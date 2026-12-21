"""Standard library audit of the published carrier results. No lab cache required."""
import csv
import gzip
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "results"
OUT = ROOT / "oodt-flow"


def read(name, folder=OUT):
    with (folder / (name+".csv")).open() as f:
        return list(csv.DictReader(f))


def eight():
    cohort = {r["issue"] for r in read("transfer/cases",ROOT)}
    graphs = {r["issue"]:r for r in read("fifteenth/graphs",ROOT) if r["view"]=="all"}
    cases, sites, decisions, edits = (read(name) for name in ("eight","sites","decisions","edits"))
    assert {r["issue"] for r in cases} == cohort and len(cases)==8
    with gzip.open(ROOT/"fifteenth/targets.tsv.gz","rt") as f:
        gold = {(r["issue"],r["method"]) for r in csv.DictReader(f,delimiter="\t") if r["issue"] in cohort}
    assert len(gold)==len(edits)==20 and gold=={(r["issue"],r["method"]) for r in edits}
    assert len(decisions)==32 and len(sites)==31
    for case in cases:
        k = case["issue"]
        ref = graphs[k]
        for field in ("parent","manifest","digest","parsed","methods","nodes","edges","syntax","diagnostics"):
            assert case[field] == ref[field]
        s = {r["site"]:r for r in sites if r["issue"]==k}
        d = [r for r in decisions if r["issue"]==k]
        e = [r for r in edits if r["issue"]==k]
        assert int(case["candidates"]) == len(s) == int(ref["logs"])
        assert len(e)==int(case["edited"]) and len(d)==int(case["logs"])
        assert [int(r["observation"]) for r in d] == list(range(1,len(d)+1))
        choices = Counter()
        for row in d:
            hits = row["with_level"].split()
            assert set(hits) <= set(row["literal_candidates"].split()) <= s.keys()
            if len(hits)==1:
                assert row["outcome"]=="unique"
                choices[hits[0]] += 1
            elif hits:
                assert row["outcome"]=="ambiguous"
            else:
                assert row["outcome"] in ("missing_level","no_match")
        for cat in ("unique","ambiguous","missing_level","no_match"):
            assert int(case[cat]) == sum(r["outcome"]==cat for r in d)
        assert len(choices)==int(case["selected_sites"])
        assert all(int(s[v]["chosen"])==choices[v] for v in s)
        if k=="OODT-7":
            assert choices=={"82562":1} and s["82562"]["level"]=="WARNING" and s["82562"]["line"]=="106"
            assert s["82544"]["level"]=="INFO" and s["82544"]["line"]=="100"
            assert (e[0]["selected_base"],e[0]["selected_augmented"])==("-1","17")
        for roots in ("any","selected"):
            for mask in ("base","augmented"):
                col = roots+"_"+mask
                vals = [int(x[col]) for x in e]
                assert sum(v>0 for v in vals)==int(case[col])
                assert sum(0<v<=24 for v in vals)==int(case[col+"_24"])
                if not (choices if roots=="selected" else s):
                    assert all(v==-1 for v in vals)
    print("Eight verified", {k:sum(int(r[k]) for r in cases) for k in (
        "parsed","methods","logs","unique","ambiguous","no_match","selected_base","selected_augmented")})


def route():
    ablations, proofs = read("ablations"), read("witness")
    assert len(ablations)==32
    assert len([r for r in ablations if r["experiment"].startswith("original_") and r["steps"]=="-1"])==10
    for name,masks in (("carriers",{7}),("plain",{3,7})):
        selected = [r for r in ablations if r["experiment"]==name]
        assert sorted(int(r["mask"]) for r in selected)==list(range(8))
        assert {int(r["mask"]) for r in selected if int(r["steps"])>0}==masks
    for name,steps in (("from_write",23),("only_info_input",-1),("no_library_summary",-1),
                       ("allow_formatter_bypass",20),("allow_wrong_return",25),("info_counterfactual",26)):
        row, = [r for r in ablations if r["experiment"]==name]
        assert int(row["steps"])==steps
    for name,mask in {(r["experiment"],r["mask"]) for r in proofs}:
        path = [r for r in proofs if r["experiment"]==name and r["mask"]==mask]
        row, = [r for r in ablations if r["experiment"]==name and r["mask"]==mask]
        assert int(row["steps"])==len(path) and row["start"]==path[0]["src"] and row["sink"]==path[-1]["dst"]
        assert [int(r["step"]) for r in path]==list(range(1,len(path)+1))
        assert all(a["target"]==b["source"] for a,b in zip(path,path[1:]))
        assert all(r["source"].startswith(r["src"]+"@") and r["target"].startswith(r["dst"]+"@") for r in path)
    main = [r for r in proofs if r["experiment"]=="carriers"]
    assert len(main)==25 and main[0]["source"].endswith("ExternConfigReader.java:79/read/binPath")
    assert main[-1]["target"].endswith("ExternMetExtractor.java:106/call/log")
    assert main[-1]["dst"]=="82562" and main[-1]["edge"]=="logged_argument"
    assert not any(r["edge"] in ("operand","formatter_bypass") for r in main)
    assert sum(r["edge"]=="commons_replace_first" for r in main)==2
    for step,edge,pattern in (
        (2,"assign","79/write/binPath"), (4,"argument","82/parameter/extractorBinPath"),
        (7,"store","38/instance/extractorBinPath"), (8,"load","75/read/extractorBinPath"),
        (10,"return","81/call/getExtractorBinPath"), (16,"argument","45/parameter/args"),
        (18,"element","50/op/ARRAY_ACCESS"), (20,"yield","45/result/printCommandLine"),
        (21,"return","108/call/printCommandLine")):
        r = main[step-1]
        assert r["edge"]==edge and r["target"].endswith(pattern)
    assert main[3]["site"].endswith("81/call/setExtractorBinPath")
    assert main[15]["site"]==main[20]["site"]==main[20]["target"]
    for step,edge,decl,put,get in ((11,"list","commandLineList","81/call/add","91/call/get"),
                                   (15,"array","commandLineArgs","90/op/ARRAY_ACCESS","108/call/printCommandLine"),
                                   (19,"buffer","cmdLine","50/call/append","55/call/toString")):
        r = main[step-1]
        assert r["edge"]==edge and r["variable"].endswith("/local/"+decl)
        assert r["site"].endswith(put) and r["consumer"].endswith(get)
        assert int(r["write_end"])<=int(r["read_start"])
    wrong = [r["site"] for r in proofs if r["experiment"]=="allow_wrong_return" and
             r["edge"] in ("argument","return") and r["site"].endswith("/call/printCommandLine")]
    assert len(wrong)==2 and wrong[0]!=wrong[1]
    print("OODT-7 chain and controls verified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    eight()
    route()
