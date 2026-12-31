"""Fast checks on the saved real FSMs. Python standard library only."""
import json
from pathlib import Path
import unittest

from language import Machine, catalog, literal

ROOT = Path(__file__).resolve().parent / 'results'


def read(name):
    return json.loads((ROOT / name).read_text())


class SavedTests(unittest.TestCase):
    def test_exact_catalogs(self):
        for fixture, count in [('parcel', 14), ('relay', 5)]:
            machines = read(fixture + '-fsms.json')
            comparisons = read(fixture + '.json')['comparisons']
            self.assertEqual(len(machines['base']), count)
            for mode in ['ac', 't']:
                actual = catalog(machines['base'], machines[mode])
                self.assertEqual(actual, comparisons[mode])
                self.assertEqual(actual['equal'], mode == 'ac')

    def test_java_observations(self):
        for fixture, expected in [('parcel', ['accepted', 'rejected'] * 3),
                                  ('relay', ['accepted'] * 6 + ['no_root'] * 2)]:
            raw = (ROOT / (fixture + '.stderr')).read_text()
            records = [s.splitlines() for s in raw.split('@@')[1:]]
            for label, fsms in read(fixture + '-fsms.json').items():
                projected = {key.split(':')[0]: Machine(v, literal) for key, v in fsms.items()}
                statuses = ['no_root' if name not in projected else
                            'accepted' if projected[name].accepts(word) else 'rejected'
                            for name, *word in records]
                if label in ('base', 'ac'):
                    self.assertEqual(statuses, expected)
                if label == 't' and fixture == 'parcel':
                    self.assertEqual(statuses.count('accepted'), 1)

    def test_loop_and_invalid_words(self):
        for mode in ('base', 'ac'):
            relay = read('relay-fsms.json')[mode]
            run = Machine(next(v for k, v in relay.items() if k.startswith('relay.Relay.run:')), literal)
            self.assertTrue(run.accepts(['begin'] + ['tick'] * 100 + ['commit', 'end']))
            for bad in [['commit', 'begin', 'end'], ['begin', 'tick', 'retry'],
                        ['begin', 'commit', 'retry', 'end'], ['begin', 'sync', 'end']]:
                self.assertFalse(run.accepts(bad))
            disk = Machine(relay['relay.Disk.batch:int()'], literal)
            self.assertTrue(disk.accepts(['copy', 'copy', 'sync']))
            self.assertFalse(disk.accepts(['copy', 'sync']))

    def test_frozen_roots_and_native_choices(self):
        for f in ('parcel', 'relay'):
            variants = read(f + '.json')['variants']
            base, t, ac = [variants[k] for k in ('base', 't', 'ac')]
            for key in ['roots', 'alternate_roots', 'structural_edges']:
                self.assertEqual(base[key], ac[key])
            self.assertEqual(t['candidates'], ac['candidates'])
            self.assertNotEqual(base['candidates'], ac['candidates'])
            self.assertLessEqual(max(map(len, ac['candidates'].values())), 2)
        stored, = (values for site, values in ac['candidates'].items()
                   if site.startswith('relay.Relay.run:'))
        self.assertEqual(stored, ['relay.North.store:int(int)', 'relay.South.store:int(int)'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
