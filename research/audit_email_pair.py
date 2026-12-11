"""Read-only signal coverage audit. No ranking or parameter fitting.

Case IDs contain label strings. The audit does not parse or use these labels.
Requires pyarrow 21.0.0.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request

import pyarrow.parquet as pq
import pyarrow.compute as pc

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cache', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--workers', type=int, default=8)
parser.add_argument('--offline', action='store_true', help='Use only cached files.')
args = parser.parse_args()
CACHE = args.cache
REVISION = '8b6c06a7a15bcecdbf70b611a13b789c5925dc17'
BASE = f'https://huggingface.co/datasets/phamquiluan/RCAEval/resolve/{REVISION}/'
MANIFEST_SHA256 = 'ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271'
WINDOWS = {'donor': (-600, -300), 'healthy': (-300, 0), 'post180': (0, 180), 'post300': (0, 300)}
PREFIX = {'success': 'order confirmation email sent to', 'failure': 'failed to send order confirmation to'}
SOURCE_SHA = 'cd7185dbb0818991ba8ec452d1770a85e8ad4c9b'


def get_file(relative):
    dest = CACHE / relative
    if not dest.exists():
        if args.offline:
            raise FileNotFoundError(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(BASE + relative, headers={'User-Agent': 'read-only-signal-coverage/1'})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read()
        dest.write_bytes(data)
    return dest


def audit(row):
    path = get_file(row['case'] + '/logs.parquet')
    parquet = pq.ParquetFile(path)
    counts = {key: Counter() for key in WINDOWS}
    samples = {}
    for batch in parquet.iter_batches(columns=['timestamp', 'container_name', 'message'], batch_size=65536):
        for key, (start, end) in WINDOWS.items():
            window_mask = pc.and_(pc.greater_equal(batch['timestamp'], row['inject_time'] + start),
                                  pc.less(batch['timestamp'], row['inject_time'] + end))
            counts[key]['all_service_records'] += pc.sum(pc.cast(window_mask, 'int64')).as_py()
            checkout_mask = pc.and_(window_mask, pc.equal(batch['container_name'], 'checkoutservice'))
            own = batch.filter(checkout_mask)
            counts[key]['checkout_records'] += own.num_rows
            lower = pc.utf8_lower(own['message'])
            for name, prefix in PREFIX.items():
                hits = pc.match_substring(lower, prefix)
                counts[key][name] += pc.sum(pc.cast(hits, 'int64')).as_py() or 0
                starts = pc.starts_with(lower, prefix)
                counts[key][name + '_at_start'] += pc.sum(pc.cast(starts, 'int64')).as_py() or 0
                if name not in samples and pc.any(hits).as_py():
                    message = own.filter(hits)['message'][0].as_py()
                    samples[name] = re.sub(r'[\w.+-]+@[\w.-]+', '<email>', message)[:350]
    return {'case': row['case'], 'dataset': row['dataset'], 'inject_time': row['inject_time'],
            'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'file_total_log_records': parquet.metadata.num_rows,
            'schema': str(parquet.schema_arrow),
            'sample_messages': samples,
            'windows': {key: dict(value) for key, value in counts.items()}}


manifest = get_file('cases.parquet')
if hashlib.sha256(manifest.read_bytes()).hexdigest() != MANIFEST_SHA256:
    raise SystemExit('Manifest checksum differs from the pinned audit corpus.')

rows = [row for row in pq.read_table(manifest, columns=['case', 'dataset', 'inject_time', 'has_logs']).to_pylist()
        if row['dataset'] in ('RE2-OB', 'RE3-OB') and row['has_logs']]
results, errors = [], []
with ThreadPoolExecutor(max_workers=args.workers) as pool:
    futures = {pool.submit(audit, row): row['case'] for row in rows}
    for future in as_completed(futures):
        try:
            results.append(future.result())
        except Exception as error:
            errors.append({'case': futures[future], 'error': str(error)})
        if (len(results) + len(errors)) % 20 == 0:
            print('audited', len(results), 'errors', len(errors), flush=True)
summary = {}
for dataset in ('RE2-OB', 'RE3-OB'):
    selected = [row for row in results if row['dataset'] == dataset]
    summary[dataset] = {'cases': len(selected),
                        'file_total_log_records': sum(row['file_total_log_records'] for row in selected),
                        'windows': {}}
    for window in WINDOWS:
        counts = [row['windows'][window] for row in selected]
        summary[dataset]['windows'][window] = {
            'all_service_records': sum(c.get('all_service_records', 0) for c in counts),
            'checkout_records': sum(c.get('checkout_records', 0) for c in counts),
            'success_records': sum(c.get('success', 0) for c in counts),
            'failure_records': sum(c.get('failure', 0) for c in counts),
            'success_at_start': sum(c.get('success_at_start', 0) for c in counts),
            'failure_at_start': sum(c.get('failure_at_start', 0) for c in counts),
            'cases_success': sum(c.get('success', 0) > 0 for c in counts),
            'cases_failure': sum(c.get('failure', 0) > 0 for c in counts),
            'cases_both_outcomes': sum(c.get('success', 0) > 0 and c.get('failure', 0) > 0 for c in counts),
            'cases_exposure': sum(c.get('success', 0) + c.get('failure', 0) > 0 for c in counts),
            'fraction_cases_exposure': sum(c.get('success', 0) + c.get('failure', 0) > 0 for c in counts) / len(counts) if counts else None,
        }
report = {'type': 'signal availability audit; no ground-truth columns read; no ranking or fitting', 'revision': REVISION,
          'manifest_sha256': hashlib.sha256((CACHE / 'cases.parquet').read_bytes()).hexdigest(),
          'manifest_columns_read': ['case', 'dataset', 'inject_time', 'has_logs'],
          'label_scope': 'Case IDs contain labels. These strings are retained for input identity, not parsed or used for scoring or selection.',
          'source_sha': SOURCE_SHA,
          'source_url': f'https://github.com/GoogleCloudPlatform/microservices-demo/blob/{SOURCE_SHA}/src/checkoutservice/main.go',
          'source_blob': '7f97142be887d2f44c42e01d8a51f3011da9ca9d',
          'source_deployment_match': 'Not established. Current upstream source matches saved FLOW anchor strings.',
          'levels': {'success': 'INFO', 'failure': 'WARN', 'default_global_logger': 'DEBUG'},
          'interpretation': 'Failure divided by success plus failure estimates observed error share among completed logical calls. Hanging or aborted calls can produce neither event.',
          'delivery_limit': 'WARN and INFO can have different delivery probabilities. The log schema does not retain severity as a separate field. Completeness is not verified.',
          'prefixes': PREFIX, 'windows': WINDOWS, 'errors': errors, 'summary': summary,
          'cases': sorted(results, key=lambda x: x['case'])}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'summary': summary, 'errors': errors}, indent=2))
if errors:
    raise SystemExit(1)
