"""Recompute the release checks outside the original working tree and compare tables."""

import argparse
import gzip
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def digest(path):
    f = gzip.open if path.suffix == ".gz" else open
    with f(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(full=False):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "whole"
        base.mkdir()
        for p in [*here.glob("*.py"), here / "report.html.in"]:
            shutil.copyfile(p, base / p.name)
        shutil.copytree(here / "results", base / "results")

        def command(*args):
            print("checking", *args, flush=True)
            subprocess.run([sys.executable, "-B", *args], cwd=base, check=True)

        command("audit_dump.py")
        for group in ("sqoop", "new", "past"):
            command("verify.py", group)
        command("verify_extra.py")
        command("verify_overlay.py")
        command("verify_placebo.py")
        command("verify_placebo.py", "--sample")
        command("pack.py", "--unpack", "../expanded")
        command("verify_extra.py", "--sample", "--methods", "../expanded")
        for group in ("new", "past"):
            command("inference.py", group)
        for job in (
            "ninth_replay",
            "alignment_stats",
            "line_audit",
            "observations",
            "sensitivity",
        ):
            command(job + ".py")
        command("prospective_stats.py")
        if (base / "results/ninth/budget-build.csv").exists():
            command("root_budget.py")
        later = (base / "results/tenth/tenth-gate.csv").exists()
        if later:
            for job in (
                "ninth_replay",
                "alignment_stats",
                "line_audit",
                "prospective_stats",
            ):
                command(job + ".py", "--tenth")
        if full:
            for job in ("calibrate_groups", "factor", "random_roots"):
                command(job + ".py")
        command("report.py", "../report.html", *(["--tenth"] if later else []))
        scanned = 0
        for p in (here / "results").rglob("*"):
            if not p.is_file():
                continue
            local = base / p.relative_to(here)
            if p.read_bytes() != local.read_bytes():
                assert digest(p) == digest(local), p
            scanned += 1
        print(
            "checked",
            scanned,
            "tables and artifacts, with NumPy"
            if full
            else "tables and artifacts, standard library",
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--full",
        action="store_true",
        help="include NumPy checks on all factor and observation simulations",
    )
    verify(p.parse_args().full)
