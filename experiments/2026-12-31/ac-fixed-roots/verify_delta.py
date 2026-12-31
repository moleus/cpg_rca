"""Check the incremental patch and join every marked Parcel choice to T's pinned witnesses."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from reproduce import HERE, SAVED, snapshots


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repo', type=Path, default=HERE / '../../..')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        base, coupled, fixed, t = snapshots(args.repo.resolve(), Path(name))
        patch = HERE / 'from-t.patch'
        for flags in (['--check'], []):
            subprocess.run(['git', 'apply', '--no-index', *flags, patch], cwd=coupled, check=True)
        def files(d):
            return {p.relative_to(d): p.read_bytes() for p in d.rglob('*') if p.is_file()}
        assert files(coupled) == files(fixed)
        print('Incremental patch yields the same complete snapshot as fixed.patch')
        parcel = json.loads((SAVED / 'parcel.json').read_text())['variants']
        original = json.loads((t / 'results/parcel.json').read_text())['sites']
        nodes = (t / 'results/export.dot').read_text().splitlines()
        for variant, values in parcel.items():
            hit = count = total = 0
            for case in original.values():
                matches = [line for line in nodes if '[label="CALL"' in line
                           and f' LINE_NUMBER="{case["line"]}"' in line and ' NAME="<' not in line]
                line, = matches
                cid = re.match(r'\s*"(\d+)"', line)[1]
                selected = values['candidates'].get(case['caller'] + '#' + cid, [])
                assert selected == case['baseline' if variant == 'base' else 'selected']
                hit += len(set(selected) & set(case['observed']))
                count += len(selected)
                total += len(case['observed'])
            print(variant, 'matched', hit, 'observed', total, 'returned', count, 'sites', len(original))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    main()
