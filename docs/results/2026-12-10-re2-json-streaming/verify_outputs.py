"""Check saved ABBA outputs. This command does not run ranking or read labels."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from eval.ranking.compare_runs import logical_payload
from eval.ranking.run_blind import write_json_atomic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('outputs', type=Path)
    args = parser.parse_args()
    reference = None
    hashes = {}
    for label in ('a1', 'b1', 'b2', 'a2'):
        path = args.outputs / f'predictions-{label}.json'
        payload = json.loads(path.read_bytes())
        assert payload['status'] == 'completed', label
        assert len(payload['predictions']) == payload['evaluation_completion']['completed_cases'] == 180
        assert payload['calibration']['completed_cases'] == payload['calibration']['expected_cases'] == 90
        assert payload['calibration']['failed_cases'] == payload['calibration']['pending_cases'] == 0
        assert all(len(case['methods']) == 8 for case in payload['predictions'].values())
        logical = logical_payload(payload)
        if reference is None:
            reference = logical
        else:
            assert logical == reference, label
        encoded = json.dumps(logical, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':'), allow_nan=False).encode('utf-8')
        hashes[label] = hashlib.sha256(encoded).hexdigest()
    source = (args.outputs / 'predictions-a1.json').read_bytes()
    payload = json.loads(source)
    previous = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    with tempfile.TemporaryDirectory(prefix='writer-byte-parity-') as scratch:
        path = Path(scratch) / 'streamed.json'
        write_json_atomic(path, payload)
        assert path.read_bytes() == previous == source
    print(json.dumps({'all_logical_outputs_equal': True, 'logical_sha256': hashes,
                      'same_payload_exact_bytes_equal': True, 'same_payload_bytes': len(source),
                      'same_payload_sha256': hashlib.sha256(source).hexdigest()}, indent=2))


if __name__ == '__main__':
    main()
