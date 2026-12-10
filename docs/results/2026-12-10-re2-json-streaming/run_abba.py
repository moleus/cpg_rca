"""Measure four full RE2 commands in the fixed order A, B, B, A."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess


ROOT = Path('/workspace/scratch/8b6a281c6c00')
OUTPUT = ROOT / 're2-json-abba'
PYTHON = ROOT / 'venv/bin/python'
SOURCES = {'A': ROOT / 'ranking-json-baseline', 'B': ROOT / 'review-fix-work'}
ORDER = [('a1', 'A'), ('b1', 'B'), ('b2', 'B'), ('a2', 'A')]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(value):
    (OUTPUT / 'execution.json').write_text(json.dumps(value, indent=2) + '\n')


metadata = {
    'order': [label for label, _ in ORDER],
    'scope': 'Fresh full RE2 ranking processes, including imports and final JSON output; sampled process-tree RSS.',
    'python': platform.python_version(), 'platform': platform.platform(),
    'environment': {'PYTHONHASHSEED': '0'},
    'cache_policy': 'No cache flush. Each command uses a fresh process. File system page cache is shared.',
    'timeout_seconds': 240, 'rss_limit_mib': 512,
    'evaluation_manifest_sha256': sha(ROOT / 'data/rcaeval-re2/blind/manifest.json'),
    'calibration_manifest_sha256': sha(ROOT / 'data/rcaeval-re2/calibration/manifest.json'),
    'sources': {}, 'runs': [],
}
for variant, source in SOURCES.items():
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=source, text=True).strip()
    metadata['sources'][variant] = {
        'directory': str(source),
        'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip(),
        'runner_sha256': sha(source / 'eval/ranking/run_blind.py'),
        'measure_command_sha256': sha(source / 'eval/measure_command.py'),
        'algorithm_sha256': sha(source / 'src/online/service_ranking.py'),
        'matcher_sha256': sha(source / 'src/online/trie_matcher.py'),
    }
save(metadata)
environment = {**os.environ, 'PYTHONHASHSEED': '0'}
for label, variant in ORDER:
    raw = OUTPUT / f'resources-{label}.json'
    predictions = OUTPUT / f'predictions-{label}.json'
    command = [str(PYTHON), '-m', 'eval.measure_command', '--output', str(raw),
               '--timeout-sec', '240', '--max-rss-mib', '512', '--',
               str(PYTHON), '-m', 'eval.ranking.run_blind',
               '--inputs', str(ROOT / 'data/rcaeval-re2/blind'),
               '--calibration', str(ROOT / 'data/rcaeval-re2/calibration'),
               '--artifacts', str(ROOT / 'artifacts/current'), '--output', str(predictions)]
    entry = {'run': label, 'variant': variant, 'start_utc': utc(), 'command': command}
    print(f'Start {label} at {entry["start_utc"]}', flush=True)
    result = subprocess.run(command, cwd=SOURCES[variant], env=environment)
    entry.update({'end_utc': utc(), 'returncode': result.returncode,
                  'resources': str(raw), 'predictions': str(predictions)})
    metadata['runs'].append(entry)
    save(metadata)
    if result.returncode:
        raise SystemExit(result.returncode)
    print(f'Finished {label} at {entry["end_utc"]}', flush=True)
