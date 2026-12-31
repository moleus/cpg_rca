"""Cross detector and FLOW changes without modifying the live repository."""
import json
from pathlib import Path
import sys
import builder
from measure import graph_audit, pipeline


def main():
    directory, output = map(Path, sys.argv[1:])
    g = builder.load_cpg(directory / 'export.dot')
    graph_audit(g, directory / 'native.tsv')
    result = pipeline(g)
    result['roots'] = sorted(e.full_name for e in builder.EntrypointDetector(g).detect())
    output.write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')


if __name__ == '__main__':
    main()
