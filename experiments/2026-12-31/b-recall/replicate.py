"""Run a second cohort using the identical code in an isolated output directory."""
import argparse
import acquire


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=('fetch','predict','score'))
    args = parser.parse_args()
    acquire.PROJECTS = ('Cli', 'Csv', 'JxPath')
    acquire.PRIVATE = acquire.PRIVATE / 'replication'
    # Reuse the pinned benchmark archive, without sharing any issue cache.
    if not acquire.BUNDLE.is_file():
        parser.error('run acquire.py for the main study first')
    if args.stage == 'fetch':
        acquire.acquire()
    elif args.stage == 'predict':
        import predict
        predict.run()
    else:
        import score
        score.OUT = score.OUT/'replication'
        score.evaluate()


if __name__ == '__main__':
    main()
