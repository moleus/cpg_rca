"""The questions of reading.py for an open model that runs on this machine, so that everybody can repeat the experiment without an account.

reading_open.py INPUTS OUT.jsonl MODEL SHARD SHARDS [LIMIT]     llama-server must listen on port 8080; the answers have the form of reading.py ask
ONLY=FILE: only the bugs named in the file
MASK=1: neutral names, as in reading.py
THINK=low, medium or high: for a model that writes its thoughts before the answer
"""

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]

import reading

FORM = {"type": "object", "properties": {"ids": {"type": "array", "items": {"type": "integer", "minimum": 1, "maximum": reading.SIZE}, "minItems": 5, "maxItems": 5}}, "required": ["ids"]}


THINK = os.environ.get("THINK")


def call(text):
    body = {"messages": [{"role": "system", "content": reading.SYSTEM}, {"role": "user", "content": text}], "temperature": 0, "seed": 1, "max_tokens": 3000 if THINK else 80,
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "schema": FORM, "strict": True}}}
    if THINK:
        body["chat_template_kwargs"] = {"reasoning_effort": THINK}
    r = urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=7200) as h:
        return json.load(h)


def answer(r, k, library):
    asked = reading.question(r, k)
    d = call(reading.masked(asked, r, library) if library else asked)
    text = d["choices"][0]["message"]["content"] or ""
    found = re.search(r'"ids"\s*:\s*\[([\d,\s]*)\]', text)
    return [int(i) for i in re.findall(r"\d+", found[1])] if found else [], text, d


def main():
    inputs, out, model, shard, shards, *limit = sys.argv[1:]
    only = set(Path(os.environ["ONLY"]).read_text().split()) if os.environ.get("ONLY") else None
    rows = [r for r in reading.rows_of(inputs) if only is None or r["case"] in only]
    jobs = [(r, k) for r in sorted(rows, key=lambda r: r["case"]) for k in reading.LISTS if set(r["truth"]) & set(r["lists"][k])]
    jobs = jobs[int(shard)::int(shards)][:int(limit[0]) if limit else None]
    library = reading.library_names() if os.environ.get("MASK") else None
    with Path(out).open("a") as h:
        for r, k in jobs:
            t0 = time.time()
            ids, text, d = answer(r, k, library)
            h.write(json.dumps({"case": r["case"], "list": k, "ids": ids, "text": "" if ids else text[:300], "models": [model], "tokens": d["usage"]["prompt_tokens"], "written": d["usage"]["completion_tokens"], "seconds": round(time.time() - t0, 1)}) + "\n")
            h.flush()
            print(r["case"], k, d["usage"]["prompt_tokens"], "tokens,", d["usage"]["completion_tokens"], "written,", len(ids), "numbers,", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
