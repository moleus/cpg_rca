"""AO reconstruction without historical outcomes or predictions."""
from functools import lru_cache, partial
from io import BytesIO
import json
from types import SimpleNamespace
from zipfile import ZipFile

from sources import read


def examples(cache):
    import align, blind, bridge, cases, inputs, labels, reference, retrieval

    @lru_cache(maxsize=None)
    def universe(jar):
        methods, _ = retrieval.corpus(blind.as_project(jar))
        return [m.identity() for m in methods]

    def evaluate(group, before, after, transition, pool, call, released=None):
        # Both invocations enter B.truth / J.map_old with the AO opt-in hook.
        states, _ = reference.compare(SimpleNamespace(
            before=before, after=after, transition=transition))
        base, d0, *checks = call(mapper=bridge.direct)
        alt, d1, *checks2 = call(mapper=bridge.subset)
        assert checks == checks2
        if checks:
            align.confirm(released, checks[0])
        mapping = bridge.verified(d0, before, after)
        assert mapping == bridge.verified(d1, before, after)
        expected = [set(cases.identities(pool, ids)) for ids in (base, alt)]
        return group, mapping, states, expected

    snapshots = json.loads(read("Q", "results/snapshots.json"))
    for name, patch in inputs.bpatches(cache, False).items():
        meta = snapshots[name]
        assert meta["patch_sha256"] == inputs.digest(patch.encode())
        old, new = (cases.excerpt(name, patch, meta, s) for s in (0, 1))
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            for path, data in old.items():
                archive.writestr("excerpt/" + path, data)
        pool = [m.identity() for m in retrieval.corpus(buf)[0]]
        yield evaluate("B", old, new, {}, pool, partial(labels.truth, buf, patch, pool))

    catalog, selected = inputs.panel()
    for row, left, right, _ in selected:
        early, late = (cases.checked_jar(cache, catalog[x]) for x in (left, right))
        patch = (cache / (row["id"] + ".diff")).read_bytes()
        old, new, transition = cases.sources(early, late, patch)
        pool = universe(early)
        yield evaluate("J", old, new, transition, pool, partial(align.map_old, early, patch, pool), late)
