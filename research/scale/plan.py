"""Expand the RUN file into a job matrix. RUN lines: a set (dev, sealed, atlas), a project, or project:shard."""

import json
from pathlib import Path

HERE = Path(__file__).parent
SHARDS = {"hive": 3, "hadoop": 3, "flink": 3, "hbase": 2, "camel": 3, "ignite": 2, "geode": 2, "nifi": 2}


def main():
    parts = json.loads((HERE / "projects.json").read_text())
    wanted = [x.strip() for x in (HERE / "RUN").read_text().splitlines() if x.strip() and not x.startswith("#")]
    jobs = []
    for part, projects in parts.items():
        for name in projects:
            n = SHARDS.get(name, 1)
            jobs += [{"part": part, "name": name, "shard": i, "shards": n, "flags": " ".join("--" + x for x in ("graphs", "evolution") if x in wanted)} for i in range(n)
                     if part in wanted or name in wanted or f"{name}:{i}" in wanted]
    print("matrix=" + json.dumps(jobs))


if __name__ == "__main__":
    main()
