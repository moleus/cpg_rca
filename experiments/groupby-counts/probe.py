"""Measure job-level witnesses for pandas GH36327 and GH48645 across releases."""
import itertools
import json
from pathlib import Path
import random

import pandas as pd


def observe(keys, categorical, keep_empty, keep_missing, domain):
    key = pd.Categorical(keys, categories=domain) if categorical else keys
    grouped = pd.DataFrame({"region": key, "count": 1}).groupby(
        "region", observed=not keep_empty, dropna=not keep_missing).size()
    expected_keys = set(k for k in keys if k is not None)
    if keep_missing and None in keys:
        expected_keys.add(None)
    if categorical and keep_empty:
        expected_keys.update(domain)
    expected_rows = sum(1 for k in keys if k is not None or keep_missing)
    actual_keys = {None if pd.isna(k) else k for k in grouped.index}
    return {"job_status":"success", "source_rows":len(keys), "source_null_keys":keys.count(None),
            "expected_total":expected_rows, "counted_rows":int(grouped.sum()),
            "domain_complete":expected_keys==actual_keys,
            "expected_groups":len(expected_keys), "observed_groups":len(actual_keys),
            "null_group_present":None in actual_keys, "rows_conserved":expected_rows==grouped.sum()}


def main():
    rows = []
    rng = random.Random(261201)
    for trial in range(12):
        # C is intentionally unused. Vary order, multiplicities and null prevalence.
        vals = ["A"]*rng.randint(1,8) + ["B"]*rng.randint(1,8)
        for missing, categorical, keep_empty, keep_missing in itertools.product((False,True),repeat=4):
            keys = vals.copy() + ([None]*rng.randint(1,5) if missing else [])
            rng.shuffle(keys)
            obs = observe(keys,categorical,keep_empty,keep_missing,["A","B","C"])
            obs["rows_conserved"] = bool(obs["rows_conserved"])
            rows.append(dict(trial=trial,missing=missing,categorical=categorical,
                             keep_empty=keep_empty,keep_missing=keep_missing,**obs))
    summary = {"release":pd.__version__, "calls":len(rows),
               "row_loss":sum(not r["rows_conserved"] for r in rows),
               "incorrect_domain":sum(not r["domain_complete"] for r in rows),
               "domain_only":sum(r["rows_conserved"] and not r["domain_complete"] for r in rows),
               "wrong_with_success":sum(not (r["rows_conserved"] and r["domain_complete"]) for r in rows)}
    print("RCA_GROUP_RESULT",json.dumps(summary))
    Path("groupby-evidence.json").write_text(json.dumps({"summary":summary,"rows":rows},indent=2))


if __name__ == "__main__":
    main()
