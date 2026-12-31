"""Replay in a NEW output directory. Inference finishes before the trace process."""
from pathlib import Path
import hashlib
import json
import platform
import shutil
import subprocess
import sys
import time
import yaml

ROOT = Path(__file__).resolve().parent


def hashes(root, names):
    files = []
    for name in names:
        p = root/name
        files.extend(sorted(f for f in p.rglob('*') if f.is_file()) if p.is_dir() else [p])
    return {f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in files}


def save(path, d):
    path.write_text(json.dumps(d, indent=2, sort_keys=True)+'\n')


def run(output):
    if output.exists():
        raise FileExistsError('Use a new directory, e.g. python3 run.py replay-02')
    start = time.perf_counter()
    subprocess.run([sys.executable,'-I',ROOT/'design/generate.py',output],check=True)
    inputs = hashes(output,['input','heldout'])
    sources = hashes(ROOT,['PROTOCOL.md','design','src','run.py'])
    worker = output/'worker'
    worker.mkdir()
    for f in ('predict.py','Inspect.java'):
        shutil.copyfile(ROOT/'src'/f, worker/f)
    save(output/'freeze.json',dict(inputs=inputs,sources=sources))
    subprocess.run([sys.executable,'-I','predict.py','../input','../predicted'],cwd=worker,check=True)
    scope = ['predicted/'+n+'.json' for n in ('predictions','edges','docs')]
    predictions = hashes(output,scope)
    save(output/'prediction-lock.json',predictions)
    frozen = time.perf_counter()
    subprocess.run([sys.executable,'-I',ROOT/'src/evaluate.py',output],check=True)
    done = time.perf_counter()
    assert hashes(output,scope)==predictions and hashes(output,['input','heldout'])==inputs
    stats = json.loads((output/'predicted/timing.json').read_text())
    save(output/'runtime.json',dict(java=subprocess.check_output(
        ['java','-version'],stderr=subprocess.STDOUT,text=True).splitlines()[0],
        python=platform.python_version(), yaml=yaml.__version__, os=platform.system(),
        arch=platform.machine(),seconds=dict(**stats,prepare_predict_lock=frozen-start,
        trace_and_evaluate=done-frozen,total=done-start)))


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
