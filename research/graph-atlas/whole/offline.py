"""Recompute the release checks outside the original working tree and compare tables."""

import argparse
import gzip
import hashlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def digest(path):
    f = gzip.open if path.suffix == ".gz" else open
    with f(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(full=False, jobs=1):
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

        later = (base / "results/tenth/tenth-gate.csv").exists()

        def historical():
            command("audit_dump.py")
            for group in ("sqoop", "new", "past"):
                command("verify.py", group)
            for name in ("verify_extra.py", "verify_overlay.py", "verify_placebo.py"):
                command(name)
            command("verify_placebo.py", "--sample")
            command("pack.py", "--unpack", "../expanded")
            command("verify_extra.py", "--sample", "--methods", "../expanded")

        def prospect(*args):
            for job in (
                "ninth_replay",
                "alignment_stats",
                "line_audit",
                "prospective_stats",
            ):
                command(job + ".py", *args)

        def graph_controls():
            # chance.py independently checks the published factor-ranks table.
            if full:
                command("factor.py")
            command("chance.py")

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            tasks = [
                pool.submit(historical),
                pool.submit(prospect),
                pool.submit(graph_controls),
            ]
            if full:
                tasks.extend(
                    pool.submit(command, j)
                    for j in ("random_roots.py", "calibrate_groups.py")
                )
            if later:
                tasks.extend(
                    [
                        pool.submit(prospect, "--tenth"),
                        pool.submit(command, "chance.py", "--tenth"),
                    ]
                )
                if (base / "results/tenth/window-build.csv").exists():
                    tasks.append(pool.submit(command, "window_stats.py", "--tenth"))
            tasks.extend(
                pool.submit(command, "inference.py", g) for g in ("new", "past")
            )
            tasks.extend(
                pool.submit(command, job)
                for job in (
                    "observations.py",
                    "capture_stats.py",
                    "root_budget.py",
                    "window_stats.py",
                )
            )
            for task in tasks:
                task.result()
        # This reader needs complete factor-ranks and root-ranks streams.
        command("sensitivity.py")
        if later:
            command("inventory.py")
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
    p.add_argument(
        "--jobs",
        type=int,
        default=1,
        choices=range(1, 9),
        help="maximum concurrent numerical checks",
    )
    args = p.parse_args()
    verify(args.full, args.jobs)
