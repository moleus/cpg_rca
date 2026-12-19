import gzip, json, zipfile, unittest
import numpy as np
from .report import by_key, read, hit
from .slice_inputs import select
from .scenario_rank import options


def record(z, name):
    return json.loads(gzip.decompress(z.read(name)))


class Scenarios(unittest.TestCase):
    def test_population(self):
        new = by_key("seventh-pairs")
        self.assertEqual(len(new), 246)
        past = read("through-six")
        self.assertFalse({r["repo"] for r in past} & {r["repo"] for r in new.values()})
        repeats = {
            r["issue"]
            for r in read("seventh-overlap")
            if r["issue"] in new and any(r[c] for c in ("raw", "words", "source"))
        }
        self.assertEqual(repeats, {"MNG-4035"})

    def test_select_without_answers(self):
        def vector(index):
            a = [0] * 40
            a[index] = 1
            a[16] = 0.1
            return a

        x = {"A.java:1 a": vector(3), "B.java:2 b": vector(4), "C.java:3 c": vector(31)}
        self.assertEqual(select([], [], x), [])
        self.assertEqual(
            select(["L.java:2 msg"], ["L.java:3 load", "F.java:1 run"], x),
            ["L.java", "F.java", "C.java"],
        )

    def test_direction(self):
        with zipfile.ZipFile("slices-training.zip") as z:
            r = record(z, "slices/flink/FLINK-10482.gz")
            effects = {k.split()[-1]: v[6:8] for k, v in r["values"].items() if v[5]}
            self.assertEqual(
                effects,
                {
                    "incrementInProgressCheckpoints": [0, 1],
                    "incrementCompletedCheckpoints": [1, 0],
                    "incrementFailedCheckpoints": [1, 0],
                },
            )

    def test_mask(self):
        with (
            zipfile.ZipFile("scenarios-training.zip") as tests,
            zipfile.ZipFile("slices-training.zip") as slices,
            zipfile.ZipFile("carriers-training.zip") as older,
            zipfile.ZipFile("carriers-test.zip") as newer,
        ):
            self.assertEqual(len(set(tests.namelist())), 329)
            self.assertEqual(len(set(slices.namelist())), 329)
            for filename in tests.namelist():
                key = filename.split("/", 1)[1]
                name = "carriers/" + key
                mask = set(
                    record(older if name in older.namelist() else newer, name)["frames"]
                )
                s = record(tests, filename)
                g = record(slices, "slices/" + key)
                self.assertEqual(g["issue"], s["issue"])
                self.assertFalse(
                    mask & (s["values"].keys() | g["values"].keys() | set(s["added"]))
                )
                self.assertLessEqual(len(s["added"]), 240)
                for item in (s, g):
                    self.assertFalse(
                        {"summary", "gold", "fix", "title", "patch"} & item.keys()
                    )

    def test_control(self):
        v = np.zeros((4, 10))
        f = np.zeros((4, 9))
        f[1, 6], f[2, 7], f[3, 4] = 1, 1, 1
        z = np.zeros(4)
        scores = options(z, z, v, f)
        np.testing.assert_allclose(scores["upstream"], [0, 0, 0, 0.075 * 0.45])
        self.assertEqual(scores["decreasing"].argmax(), 1)
        self.assertEqual(scores["inverted"].argmax(), 2)
        old = [
            r
            for p in ("early", "late", "fourth", "fifth", "sixth")
            for r in read("scenarios-" + p)
        ]
        self.assertEqual({r["issue"] for r in old}, by_key("through-six").keys())
        self.assertEqual(
            [
                sum(hit(r, m) for r in old)
                for m in ("light", "direct", "upstream", "ordered", "reverse")
            ],
            [66, 67, 69, 65, 65],
        )
