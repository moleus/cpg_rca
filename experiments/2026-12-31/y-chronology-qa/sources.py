"""Small public reads only. Keep issue contents and code outside the results."""
from datetime import timedelta
from email.utils import parsedate_to_datetime
from io import BytesIO
import json
import re
from time import sleep
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
from zipfile import ZipFile

from audit import check, digest, dt, join_release

JIRA = "https://issues.apache.org/jira"
MAVEN = "https://repo.maven.apache.org/maven2/"
ALLOWED = {"issues.apache.org", "repo.maven.apache.org", "api.github.com",
           "raw.githubusercontent.com", "play.clickhouse.com"}


def read(url, limit=3_000_000):
    check(urlsplit(url).netloc in ALLOWED and url.startswith("https://"), "unexpected URL")
    sleep(.30)
    with urlopen(url, timeout=60) as response:
        check(response.geturl() == url and response.status == 200, "redirect or missing source")
        raw = response.read(limit+1)
        check(len(raw) <= limit, "response too large")
        return raw, response.headers.get("Last-Modified")


def github(repo, path):
    return json.loads(read(f"https://api.github.com/repos/{repo}/{path}")[0])


def source(repo, sha, path):
    check(re.fullmatch(r"[a-f0-9]{40}", sha) and re.fullmatch(r"[\w./-]+\.java", path)
          and ".." not in path, "unexpected file")
    return read(f"https://raw.githubusercontent.com/{repo}/{sha}/{path}")[0]


def events(sql):
    query = urlencode(dict(user="play", database="datasets", query=sql + " FORMAT JSONEachRow"))
    return [json.loads(x) for x in read("https://play.clickhouse.com/?" + query)[0].splitlines()]


def normalize(s):
    return s.strip().replace("\r\n", "\n").replace("\r", "\n")


def rewind(issue):
    fields, history = issue["fields"], issue["changelog"]
    changes = history["histories"]
    check(history["startAt"] == 0 and len(changes) == len({c["id"] for c in changes})
          == history["total"], "incomplete Jira history")
    values = {k: fields[k] or "" for k in ("summary", "description")}
    now = normalize("\n".join(values.values()))
    edits = 0
    for change in sorted(changes, key=lambda x: (dt(x["created"]), int(x["id"])), reverse=True):
        for edit in reversed(change["items"]):
            key = edit["field"].lower()
            if key in values:
                check(dt(change["created"]) >= dt(fields["created"])
                      and (edit["toString"] or "") == values[key], "broken edit chain")
                values[key] = edit["fromString"] or ""
                edits += 1
    original = normalize("\n".join(values.values()))
    check(bool(original), "missing opening")
    return original, now, edits


def jira(rows, catalog):
    """Match public Jira by minute, verify exact timestamp and published alias."""
    result = {}
    for start in range(0, len(rows), 7):
        group = rows[start:start+7]
        parts = []
        for r in group:
            opened = join_release(r, catalog)[2]
            end = opened + timedelta(minutes=1)
            parts.append(f'(project={r["project"]} AND created>="{opened:%Y-%m-%d %H:%M}" '
                         f'AND created<"{end:%Y-%m-%d %H:%M}")')
        params = dict(jql=" OR ".join(parts), expand="changelog",
                      fields="created,summary,description,resolutiondate,attachment,fixVersions",
                      maxResults=25)
        page = json.loads(read(JIRA + "/rest/api/2/search?" + urlencode(params))[0])
        check(page["total"] == len(page["issues"]), "partial Jira search")
        for issue in page["issues"]:
            alias = digest(("rcaj1|" + issue["key"]).encode())[:16]
            if alias in {r["id"] for r in group}:
                check(alias not in result, "duplicate Jira join")
                result[alias] = issue
    check(len(result) == len(rows), "Jira membership unresolved")
    return result


def chronology(row, issue, catalog):
    before, after, opened = join_release(row, catalog)
    fields = issue["fields"]
    check(issue["key"].split("-")[0] == row["project"] and dt(fields["created"]) == opened,
          "wrong issue timestamp")
    resolved = dt(fields["resolutiondate"])
    eligible = [a for a in fields["attachment"] if opened < dt(a["created"]) <= resolved
                and a["filename"].lower().endswith((".patch", ".diff"))]
    att = max(eligible, key=lambda a: (dt(a["created"]), int(a["id"])))
    attached = dt(att["created"])
    check(attached - opened == timedelta(milliseconds=int(row["open_attach_ms"]))
          and resolved - attached == timedelta(milliseconds=int(row["attach_resolve_ms"]))
          and after.split("/")[-2] in {v["name"] for v in fields["fixVersions"]},
          "attachment or resolution drift")
    return before, after, opened, resolved, att


def jar(url, catalog):
    check(url.startswith(MAVEN), "wrong artifact host")
    raw, stamp = read(url)
    check(digest(raw) == catalog[url]["sha256"] and
          parsedate_to_datetime(stamp) == dt(catalog[url]["published"]), "artifact drift")
    with ZipFile(BytesIO(raw)) as z:
        check(sum(m.file_size for m in z.infolist()) < 50_000_000
              and len(z.namelist()) == len(set(z.namelist())), "unsafe jar")
        return {p: z.read(p) for p in z.namelist() if p.endswith(".java")}


def patch(att):
    target = att["content"]
    check(target.startswith(JIRA + "/secure/attachment/" + att["id"] + "/")
          and 0 < att["size"] <= 500000, "unexpected attachment")
    raw, _ = read(target, att["size"])
    check(len(raw) == att["size"], "truncated patch")
    return raw.decode("utf8").replace("\r\n", "\n")


def check_artifact_date(url, catalog):
    from urllib.request import Request
    check(url.startswith(MAVEN), "wrong artifact host")
    sleep(.30)
    with urlopen(Request(url, method="HEAD"), timeout=30) as resp:
        check(resp.status == 200 and resp.geturl() == url and
              parsedate_to_datetime(resp.headers["Last-Modified"]) == dt(catalog[url]["published"]),
              "maven publication date drift")
