"""List every deployed workload and select its frontend from the source language."""
import json
from pathlib import Path
import sys

import yaml


def discover(root):
    configs = yaml.safe_load_all((root / "release/kubernetes-manifests.yaml").read_text())
    deployed = sorted({c["metadata"]["name"] for c in configs if c and c["kind"] == "Deployment"})
    languages = [("*.csproj", "CSHARPSRC"), ("build.gradle", "JAVASRC"), ("go.mod", "GOLANG"),
                 ("package.json", "JSSRC"), ("*.py", "PYTHONSRC")]
    jobs = []
    skipped = {}
    for service in deployed:
        source = root / "src" / service
        if not source.is_dir():
            skipped[service] = "deployment without a same-named source directory"
            continue
        lang = next((name for pattern, name in languages if next(source.rglob(pattern), None)), None)
        if lang:
            jobs.append({"service": service, "language": lang})
        else:
            skipped[service] = "no supported language marker"
    return {"deployed": deployed, "jobs": jobs, "skipped": skipped}


if __name__ == "__main__":
    report = discover(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2))
    print(json.dumps({"include": [*report["jobs"], {"service": "retryservice", "language": "PYTHONSRC"}]}))
