"""Probe the layout of the public tarball: stream it, list members, show small files and parquet schemas."""
import io, json, sys, tarfile, time, collections, urllib.request

URL = "https://zenodo.org/api/records/17105974/files/rcabench-absolute_anomaly.tar.gz/content"
limit = int(sys.argv[1])          # number of members to inspect (0 = all, names and sizes only)
dump = len(sys.argv) > 2 and sys.argv[2] == "dump"
t0 = time.time()
req = urllib.request.Request(URL, headers={"User-Agent": "research-probe"})
resp = urllib.request.urlopen(req)
tar = tarfile.open(fileobj=resp, mode="r|gz")
n = 0
top = collections.Counter()
kinds = collections.Counter()
sizes = collections.defaultdict(int)
shown = 0
for m in tar:
    n += 1
    parts = m.name.split("/")
    if m.isfile():
        base = parts[-1]
        kinds[base] += 1
        sizes[base] += m.size
    top[parts[0] if len(parts) > 1 else "."] += 1
    if limit and n <= limit and (n <= 60 or n % 100 == 0):
        print(f"{n} {m.type!r} {m.size} {m.name}", flush=True)
    if dump and m.isfile() and shown < 40 and (m.name.endswith(".json") or m.name.endswith(".csv")) and m.size < 20000:
        data = tar.extractfile(m).read()
        print("=== FILE", m.name, m.size)
        print(data[:3000].decode("utf8", "replace"), flush=True)
        shown += 1
    if dump and m.isfile() and m.name.endswith(".parquet") and shown < 40 and m.size < 80_000_000 and "abnormal" in m.name or (dump and m.isfile() and m.name.endswith(".parquet") and "normal" in m.name and m.size < 80_000_000 and shown < 40):
        import pyarrow.parquet as pq
        data = tar.extractfile(m).read()
        f = pq.ParquetFile(io.BytesIO(data))
        print("=== PARQUET", m.name, m.size, "rows", f.metadata.num_rows)
        print(f.schema_arrow)
        print(f.read_row_group(0).slice(0, 3).to_pandas().to_string()[:1500], flush=True)
        shown += 1
    if limit and n >= limit:
        break
print("members", n, "seconds", round(time.time() - t0, 1), "bytes_read", resp.fp.tell() if hasattr(resp.fp, "tell") else "?")
print("top-level entries:", len(top), list(top.items())[:15])
print("file kinds:", kinds.most_common(40))
print("size by kind (MB):", {k: round(v / 1e6, 1) for k, v in sizes.items()})
