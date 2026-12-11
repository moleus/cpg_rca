"""Describe the content of the first cases of the tarball (value counts, services, metrics, windows)."""
import io, sys, tarfile, urllib.request, tempfile, pathlib, json
import pandas as pd
import pyarrow.parquet as pq

URL = "https://zenodo.org/api/records/17105974/files/rcabench-absolute_anomaly.tar.gz/content"
want = int(sys.argv[1])
resp = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "research-probe"}))
tar = tarfile.open(fileobj=resp, mode="r|gz")
root = pathlib.Path(tempfile.mkdtemp())
cases = []
for m in tar:
    if len(cases) >= want and m.name.split("/")[0] not in cases:
        break
    top = m.name.split("/")[0]
    if top not in cases:
        cases.append(top)
    if m.isfile():
        dest = root / m.name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(tar.extractfile(m).read())
pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 80)
for c in cases[:want]:
    d = root / c
    print("######", c)
    print(json.loads((d / "injection.json").read_text())["ground_truth"], json.loads((d / "injection.json").read_text())["fault_type"])
    print((d / "env.json").read_text().replace("\n", " "))
    for pre in ("normal", "abnormal"):
        tr = pd.read_parquet(d / f"{pre}_traces.parquet")
        print(pre, "traces rows", len(tr), "t", tr.time.min(), tr.time.max(), "services", tr.service_name.nunique())
        print(tr["attr.span_kind"].value_counts().to_dict(), tr["attr.status_code"].value_counts().to_dict())
        print("root spans", (tr.parent_span_id == "").sum(), "root services", tr[tr.parent_span_id == ""].service_name.value_counts().head(5).to_dict())
        print("traces", tr.trace_id.nunique(), "http status", tr["attr.http.response.status_code"].value_counts(dropna=False).head(8).to_dict())
        print("spans per service", tr.service_name.value_counts().to_dict())
        lg = pd.read_parquet(d / f"{pre}_logs.parquet", columns=["time", "service_name", "level", "attr.template_id", "attr.log_template"])
        print(pre, "logs rows", len(lg), "services", lg.service_name.nunique(), "levels", lg.level.value_counts().to_dict(), "templates", lg["attr.template_id"].nunique())
        print(lg.groupby("attr.log_template").size().sort_values(ascending=False).head(5).to_dict())
        for k in ("metrics", "metrics_sum", "metrics_histogram"):
            mt = pd.read_parquet(d / f"{pre}_{k}.parquet")
            print(pre, k, len(mt), "svc null", mt.service_name.isna().sum(), "services", mt.service_name.nunique(), "names", mt.metric.nunique(), "t", mt.time.min(), mt.time.max())
            if pre == "normal" and c == cases[0]:
                print(sorted(mt.metric.unique()))
                ts = mt[mt.service_name == mt.service_name.dropna().iloc[0]].sort_values("time").time.drop_duplicates().head(6).tolist()
                print("sample times", ts)
    cc = pd.read_parquet(d / "conclusion.parquet")
    print(cc.head(5).to_string()[:1200])
    print("files in dir", sorted(p.name for p in d.iterdir()))
