"""Read only pinned public measurement files. Never import or execute the studies."""
import hashlib
import subprocess
from pathlib import Path
from urllib.request import urlopen

# The source branches are research/rca-2026-12-31-<directory>.
PINS = {
    'a-data': '24508128c615da803a759eb9a8f3ab06d6307cc9',
    'b-recall': 'b5c2b1388d312e16b798d3a7bc7eb018d737c756',
    'd-null': '877aed980468367069ab1e627e43713f18fa8a1c',
    'j-recall-generalization': '917d77c4f2560f2e05ecb62642ae2f86cfce8710',
    'n-null-transfer': '0765ea569e57c85799311697af67cb9a792b2899',
    'q-ground-truth': '4397ad99e1c164728deb8ecfb196c275a5873293',
}
FILES = {
    'A': ('a-data/results.json', 'b9b01abf549144c4ceffb8212dd4361052e18d873b5ac5a858db7198ede4df49'),
    'B': ('b-recall/results/paired.csv', '5d73121d782059642897721e0d5ba13c96e7b145ff77f44287539ee479e3c823'),
    'B_rep': ('b-recall/results/replication/paired.csv', '1f77dee9485f9c9c85b26a09633f9f8aab8abc4c329cd49a72492cfe5e31e60a'),
    'D': ('d-null/results/summary.json', '25e64c8a46a258bff9a4c4f3387193ca67fa34743668a5fc6876bc90e29be0ff'),
    'D_doc': ('d-null/README.md', '7e1e1c180d19c3b9cb71fce6186b9d7b07d975aa8477eccc7729e5b4196324dc'),
    'J': ('j-recall-generalization/results/paired.csv', '5c0e8e99b03056cdb8e4637789f75bc8148fb91307b577dd7136e21f3b19acb7'),
    'N': ('n-null-transfer/results/real.json', 'b5bc98fb90248670457828d528681704dcf96a0561508a80134d24e521f83b61'),
    'N_swaps': ('n-null-transfer/results/persistence.json', '9ea1604a92a2bf6f8aead847bc320c17eaa3b88b48cf5a37ae99b9552c4e1b5c'),
    'Q_map': ('q-ground-truth/results/snapshots.json', 'f43cd3249df0fbb6ed72c87b99184b3d9ffc46bdb0b9d19b94428aabb3c83f74'),
    'Q_checks': ('q-ground-truth/results/extended.json', '22f11880fe6eaf0399c1dcc52decf97c6784001b73f4c65498d87e4d4ead579e'),
    'Q_B': ('q-ground-truth/results/conditional-B.json', 'fb59c626901f0d3a9acd97f45af7347b2a35776e04fb7572c2923f6d3851458a'),
    'Q_actual': ('q-ground-truth/results/published-actual.json', 'cd19de929797ae460dfb8b11f4e12b97a9723e3f7fc673205f5b73c17cc31397'),
}


def load(local_git=False):
    data = {}
    for key, (name, expected) in FILES.items():
        revision = PINS[name.split('/')[0]]
        path = 'experiments/2026-12-31/' + name
        if local_git:
            raw = subprocess.check_output(['git', 'cat-file', 'blob', revision + ':' + path],
                                          cwd=Path(__file__).parent)
        else:
            url = f'https://raw.githubusercontent.com/moleus/cpg_rca/{revision}/{path}'
            with urlopen(url, timeout=30) as reply:
                raw = reply.read()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f'Input checksum mismatch for {name}')
        data[key] = raw.decode('utf-8')
    return data
