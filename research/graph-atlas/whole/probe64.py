"""Anonymous one-key-per-project feasibility audit. Store counts and private receipts only."""
import argparse
import csv
import hashlib
import http.client
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.request
import urllib.error
from urllib.parse import urlsplit, parse_qs

from whole.check_github59 import read

OUT=Path("results")
API="api.github.com"
WEB="github.com"
FIELDS=("title","body","node","is_pull","events_complete","closed","commit_present",
        "commit_matches","close_time_matches","renamed","reopened","node_on_page",
        "edit_present","edit_null","raw_title","raw_body","version","same_text")
PERL='my $d=decode_json(do { local $/; <STDIN> }); print check_issue(@$d);'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sample(path):
    rows=read(path)
    chosen={}
    families={r["repo"] for r in read(OUT/"twentythird-families64.csv") if r["sample"]=="1"}
    for r in read(OUT/"twentythird-screen-full.csv"):
        repo=r["repo"]
        data=[v for v in rows if v["repo"]==repo]
        buf="".join(",".join(v[k] for k in ("issue","repo","parent","fix","committed"))+"\n"
                    for v in data)
        assert len(data)==int(r["unique"]) and digest(buf.encode())==r["sha256"]
        if repo in families:
            assert r["eligible"]=="1" and re.fullmatch("[a-z0-9-]+",repo)
            chosen[repo]=min(data,key=lambda d:digest(d["issue"].encode()))
            assert re.fullmatch(r["prefix"]+r"-[1-9]\d*",chosen[repo]["issue"])
    assert chosen.keys()==families and len(chosen)==18
    return chosen


class Embedded(HTMLParser):
    def __init__(self,node):
        super().__init__()
        self.node=node
        self.active=False
        self.records=[]

    def handle_starttag(self,tag,attrs):
        self.active=tag=="script" and dict(attrs).get("type")=="application/json"

    def handle_endtag(self,tag):
        if tag=="script":
            self.active=False

    def handle_data(self,s):
        if not self.active:
            return
        try:
            stack=[json.loads(s)]
        except ValueError:
            return
        while stack:
            a=stack.pop()
            if isinstance(a,list):
                stack.extend(a)
            if isinstance(a,dict):
                if self.node and any(a.get(k)==self.node for k in ("id","__id","node_id")):
                    self.records.append(a)
                stack.extend(a.values())


def page(html,r,row):
    parser=Embedded(r["node_id"])
    parser.feed(html)
    parser.close()
    records=parser.records
    row["node_on_page"]=int(bool(records))
    if not records:
        return
    edited=[a for a in records if "lastEditedAt" in a]
    row["edit_present"]=int(bool(edited))
    if edited:
        row["edit_null"]=int(all(a["lastEditedAt"] is None for a in edited))
    for k in ("title","body"):
        row["raw_"+k]=int(any(isinstance(a.get(k),str) for a in records))
    # Do not stitch different records into a synthetic version.
    versions={(a["title"],a["body"],a["lastEditedAt"]) for a in edited
              if all(isinstance(a.get(k),str) for k in ("title","body"))
              and (a["lastEditedAt"] is None or isinstance(a["lastEditedAt"],str))}
    row["version"]=int(len(versions)==1)
    if row["version"]:
        title,body,at=versions.pop()
        row["same_text"]=int(r.get("title")==title and r.get("body")==body)
        return dict(id=r["node_id"],title=title,body=body,lastEditedAt=at)


def check(link,r,events=None,version=None,complete=False):
    data=json.dumps([link,r,events,version,complete]).encode()
    return subprocess.check_output(["perl","-Iatlas","-MJSON::PP","-MGithubEvidence=check_issue",
                                    "-e",PERL],input=data,stderr=subprocess.PIPE).decode()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Fetch:
    def __init__(self,directory):
        self.directory=directory
        self.blocked=set()
        self.requests=0
        self.receipts=directory/"requests.jsonl"
        if self.receipts.exists():
            for line in self.receipts.read_text().splitlines():
                x=json.loads(line)
                if x["stop"]:
                    self.blocked.add(x["host"])

    def get(self,host,path,repo,kind,row):
        if host in self.blocked:
            return None,{}
        for attempt in range(2):
            time.sleep(1 if not attempt else 8)
            headers={"Accept":"application/vnd.github.raw+json" if host==API else "text/html",
                     "User-Agent":"rca-data-quality-research/1.0"}
            if host==API:
                headers["X-GitHub-Api-Version"]="2022-11-28"
            response={}
            status="network"
            raw=b""
            try:
                opener=urllib.request.build_opener(NoRedirect)
                req=urllib.request.Request("https://"+host+path,headers=headers)
                try:
                    res=opener.open(req,timeout=22)
                except urllib.error.HTTPError as ex:
                    res=ex
                with res:
                    status=str(res.code)
                    response={k.lower():v for k,v in res.getheaders()}
                    raw=res.read()
            except (OSError,http.client.HTTPException):
                status="network"
            stop=(status in ("401","403","407","429","451") or
                  response.get("x-ratelimit-remaining")=="0" or "retry-after" in response)
            with self.receipts.open("a") as out:
                print(json.dumps(dict(repo=repo,kind=kind,host=host,t=int(time.time()),
                                      request=digest(path.encode()),status=status,
                                      sha256=digest(raw) if status!="network" else "",stop=stop)),file=out)
            self.requests+=1
            row[kind+"_http"]=(row[kind+"_http"]+" "+status).strip()
            if stop:
                self.blocked.add(host)
            if stop or (status!="network" and not status.startswith("5")):
                break
        if status!="200":
            return None,{}
        try:
            return (json.loads(raw) if host==API else raw.decode()),response
        except (ValueError,UnicodeError):
            return None,{}


def events_for(client,path,repo,row):
    seq=[]
    i=1
    while True:
        route=path+"/events?per_page=100"+("&page="+str(i) if i>1 else "")
        data,info=client.get(API,route,repo,"events",row)
        if not isinstance(data,list) or not all(isinstance(a,dict) and
                                                isinstance(a.get("event"),str) for a in data):
            return
        seq.extend({k:a.get(k) for k in ("event","created_at","commit_id")} for a in data)
        link=info.get("link","")
        if 'rel="next"' not in link:
            if link and not re.search(r'rel="(prev|first)"',link):
                return
            return seq
        nxt=re.findall(r'<([^>]+)>;\s*rel="next"',link)
        if len(nxt)!=1:
            return
        url=urlsplit(nxt[0])
        i+=1
        if url.netloc!=API or url.scheme!="https" or parse_qs(url.query).get("page")!=[str(i)]:
            return
        # Always reconstruct the same REST issue route, even for numeric repo links.


def measure(client,repo,link):
    row=dict(repo=repo,rest_http="",events_http="",web_http="",reason="unavailable")
    row.update(dict.fromkeys(FIELDS,""))
    path="/repos/apache/"+repo+"/issues/"+link["issue"].split("-")[-1]
    raw,_=client.get(API,path,repo,"rest",row)
    if not isinstance(raw,dict):
        return row
    r={k:raw[k] for k in ("number","url","title","body","node_id","state","state_reason","labels",
                          "type","created_at","closed_at","pull_request") if k in raw}
    preliminary=check(link,r)
    row["reason"]=preliminary
    if preliminary in ("identity","excluded","pull"):
        row["is_pull"]=int(preliminary=="pull") if preliminary!="identity" else ""
        return row
    for k in ("title","body","node_id"):
        row["node" if k=="node_id" else k]=int(isinstance(r.get(k),str))
    row["is_pull"]=0
    events=events_for(client,path,repo,row)
    if row["events_http"]:
        row["events_complete"]=int(events is not None)
    if events is not None:
        for name in ("closed","renamed","reopened"):
            row[name]=sum(a["event"]==name for a in events)
        if row["closed"]==1:
            e=next(a for a in events if a["event"]=="closed")
            row["commit_present"]=int(bool(e["commit_id"]))
            if e["commit_id"]:
                row["commit_matches"]=int(e["commit_id"]==link["fix"])
            if e["created_at"] and r.get("closed_at"):
                row["close_time_matches"]=int(e["created_at"]==r["closed_at"])
    version=None
    if row["node"] and r["node_id"]:
        html,_=client.get(WEB,path[6:],repo,"web",row)
        if html is not None:
            version=page(html,r,row)
    row["reason"]=check(link,r,events,version,events is not None)
    return row


def main():
    assert __debug__
    args=argparse.ArgumentParser()
    args.add_argument("links",type=Path)
    args.add_argument("private",type=Path)
    args.add_argument("output",type=Path)
    opt=args.parse_args()
    opt.private.mkdir(mode=0o700,parents=True,exist_ok=True)
    client=Fetch(opt.private)
    rows=[]
    for repo,link in sorted(sample(opt.links).items()):
        path=opt.private/(repo+".json")
        key=digest(json.dumps(link,sort_keys=True).encode())
        if path.exists():
            data=json.loads(path.read_text())
            assert data["key"]==key
            row=data["row"]
        else:
            row=measure(client,repo,link)
            temp=path.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(row=row,key=key)))
            temp.replace(path)
        rows.append(row)
        print(len(rows),row["rest_http"],row["events_http"],row["web_http"],row["reason"],flush=True)
    with opt.output.open("x",newline="") as out:
        w=csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("New requests",client.requests)


if __name__=="__main__":
    main()
