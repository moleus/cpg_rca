"""Pair healthy restarts with a silent, real wrong-sort bug in an isolated CI node."""
import argparse
from datetime import datetime, timezone
import itertools
import json
from pathlib import Path
import random
import re
import subprocess
import time
from urllib.request import Request, urlopen


def stamp():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("port", type=int)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    def query(method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(base+path,data=data,method=method,headers={"Content-Type":"application/json"})
        with urlopen(req, timeout=30) as resp:
            return resp.status,json.load(resp)

    def wait_ready():
        for _ in range(75):
            try:
                status,body=query("GET","/_cluster/health?wait_for_status=yellow&timeout=2s")
                if status==200 and body["status"] in ("yellow","green"):
                    return
            except OSError:
                pass
            time.sleep(2)
        raise TimeoutError("OpenSearch did not become ready")
    wait_ready()
    build = query("GET","/")[1]["version"]
    if build["number"] != args.version:
        raise ValueError(f"Wrong version {build}")
    query("PUT","/rca-probe",{"settings":{"number_of_replicas":0},
                              "mappings":{"properties":{"amounts":{"type":"unsigned_long"}}}})
    cells=list(itertools.product((False,True),repeat=2))
    random.Random(261201).shuffle(cells)
    observed=[]
    for restart,zero in cells:
        # Keep ids and all but one value the same. Fixture size and sort request are fixed.
        docs={"a":[0 if zero else 1,5],"b":[2,3],"c":[4,7]}
        for doc,amounts in docs.items():
            query("PUT","/rca-probe/_doc/"+doc,{"amounts":amounts})
        query("POST","/rca-probe/_refresh")
        start=stamp()
        if restart:
            subprocess.run(["docker","restart","rca-os"],check=True,stdout=subprocess.DEVNULL)
            binding=subprocess.check_output(["docker","port","rca-os","9200/tcp"],text=True).strip()
            base="http://127.0.0.1:"+str(int(binding.rsplit(":",1)[1]))
            wait_ready()
        statuses=[]
        violated=[]
        shard_failures=0
        for _ in range(3):
            status,result=query("POST","/rca-probe/_search",
                                {"size":3,"sort":[{"amounts":{"mode":"min","order":"asc"}}]})
            statuses.append(status)
            hits=result["hits"]["hits"]
            source={h["_id"]:h["_source"]["amounts"] for h in hits}
            if source!=docs or result["timed_out"]:
                raise ValueError("Incomplete observation")
            shard_failures+=result["_shards"]["failed"]
            violated.append(any(h["sort"][0]!=min(h["_source"]["amounts"]) for h in hits))
        log=subprocess.run(["docker","logs","--since",start,"rca-os"],capture_output=True,text=True,check=True)
        lines=(log.stdout+"\n"+log.stderr).splitlines()
        observed.append({"version":args.version,"restart":restart,"zero":zero,
                         "statuses":statuses,"shard_failures":shard_failures,"violations":violated,
                         "server_log_lines":len(lines),"error_lines":sum(bool(re.search(r'\bERROR\b',s)) for s in lines),
                         "startup_lines":sum(bool(re.search(r'\b(?:starting|started)\b',s,re.I)) for s in lines)})
    args.out.write_text(json.dumps(observed,indent=2))
    print("RCA_RESTART_RESULT",json.dumps(observed))
    for cell in observed:
        assert cell["statuses"]==[200]*3 and not cell["shard_failures"]
        assert cell["violations"]==[args.version=="3.10.1" and cell["zero"]]*3


if __name__=="__main__":
    main()
