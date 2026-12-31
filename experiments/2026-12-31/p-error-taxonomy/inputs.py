"""Read the public pinned reports only. Never import or execute the inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / 'sources.json').read_text(encoding='utf-8'))
BASE = 'https://raw.githubusercontent.com/moleus/cpg_rca'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read(cache, fetch=False):
    data = {}
    if HERE in [cache.resolve(), *cache.resolve().parents]:
        raise ValueError('Keep the cache outside this experiment')
    for study, spec in SOURCES.items():
        for name, digest in spec['sha256'].items():
            key = study + '/' + name
            path = cache / key
            if path.exists():
                raw = path.read_bytes()
            elif fetch:
                url = f"{BASE}/{spec['commit']}/{spec['path']}/{name}"
                with build_opener(NoRedirect).open(url, timeout=30) as response:
                    raw = response.read(100_000)
            else:
                raise FileNotFoundError(path)
            if sha256(raw).hexdigest() != digest:
                raise ValueError('SHA-256 mismatch: ' + key)
            if fetch and not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as f:
                    f.write(raw)
            data[key] = raw.decode('utf-8')
    return data


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--fetch', action='store_true', help='fetch missing inputs only')
    args = parser.parse_args()
    print('SHA-256 verified:', len(read(args.cache, args.fetch)))
