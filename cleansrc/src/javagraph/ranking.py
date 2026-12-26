"""Orders the methods by how much they look like the cause: numbers that describe every method, and a model that learned from bugs with a known cause."""

import math
import re
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from .dependence import EXCEPTION, RESULT
from .syntax import token, words
from .walk import LIMIT

MAX_CALLS_TO_LOG = 8
FAR_FROM_LOG = 9
NOT_OBSERVED = 99           # position in the list of observed places
SEEDS = (1, 2, 3)
ROUNDS = 200
TRAINED = Path(__file__).with_name("model.txt")     # written by benchmarks/defects4j
MODEL = dict(objective="lambdarank", learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.6, bagging_fraction=0.8, bagging_freq=1,
             lambda_l2=5.0, lambdarank_truncation_level=20, label_gain=[0, 1], verbose=-1, deterministic=True, force_row_wise=True)


class Candidates:
    """The methods to choose from, and tables with one row per method."""

    def __init__(self, graph, methods):
        self.graph, self.project, self.methods = graph, graph.project, sorted(methods)
        self.row = {m: i for i, m in enumerate(self.methods)}
        self._words = {m: set(self.project.methods[m].words) for m in self.methods}
        self._frequency = Counter(w for own in self._words.values() for w in own)

    def _weight(self, found):
        """Rare words weigh more."""
        n = len(self.methods)
        return sum(math.log(1 + n / (1 + self._frequency[w])) for w in found)

    def _class_name(self, m):
        return self.project.types[self.project.method_type[m]].name

    # ---------- text ----------
    def text(self, message, starts):
        """Words in common with the failure message and with the names of the calls on the observed lines: in the body, in the name, in the class name."""
        values = self.project.values
        said = {token(w) for w in words(message) if len(w) > 1}
        called = {token(w) for s in starts[:3] for call in values[s.method].calls.values() if not s.line or call.line == s.line
                  for w in words(call.name) if len(w) > 1}
        rows = []
        for m in self.methods:
            parts = (self._words[m], {token(w) for w in words(self.project.methods[m].name)}, {token(w) for w in words(self._class_name(m))})
            row = []
            for wanted in (said, called):
                whole = self._weight(wanted) or 1.0
                for part in parts:
                    row += [self._weight(part & wanted) / whole, self._weight(part & wanted) / math.sqrt(1 + len(part))]
            rows.append(row)
        return np.array(rows, np.float32)

    def named_in_failing_method(self, failing, source):
        """What an engineer sees in the text of the method that reported the failure: which methods and classes it names. source: bytes of its file."""
        decl = self.project.methods[failing]
        shown = set(re.findall(rb"\w+", b"\n".join(source.split(b"\n")[decl.start - 1:decl.end])))
        own_words = set(decl.words)
        whole = self._weight(own_words) or 1.0
        same_name = Counter(self.project.methods[m].name for m in self.methods)
        rows = []
        for m in self.methods:
            name, home = self.project.methods[m].name, self._class_name(m).split("$")[-1]
            is_called, is_class_named = (home if name[0] == "<" else name).encode() in shown, home.encode() in shown
            common = self._weight(self._words[m] & own_words)
            rows.append([is_called, is_class_named, is_called and is_class_named, math.log2(same_name[name]), common / whole,
                         common / math.sqrt(1 + len(self._words[m]))])
        return np.array(rows, np.float32)

    def form(self, starts, failing_methods):
        """Size and kind of the method, and whether it stands near the observed places."""
        project, position = self.project, {}
        for k, s in enumerate(starts):
            position.setdefault(s.method, k)
        classes, files = {project.method_type[m] for m in failing_methods}, {project.method_file[m] for m in failing_methods}
        rows = []
        for m in self.methods:
            d = project.methods[m]
            rows.append([d.end - d.start + 1, len(d.params), len(d.calls), len(d.reads), len(d.writes), d.throws, len(d.logs), d.is_constructor, d.is_static,
                         d.is_public, d.returns_null, position.get(m, NOT_OBSERVED), project.method_type[m] in classes, project.method_file[m] in files])
        return np.array(rows, np.float32)

    # ---------- log lines ----------
    def near_logs(self, present):
        """Did the method, its class or its file write a log line in this run?"""
        project = self.project
        classes, files = {project.method_type[m] for m in present}, {project.method_file[m] for m in present}
        return np.array([[m in present, project.method_type[m] in classes, project.method_file[m] in files] for m in self.methods], np.float32)

    def calls_to_logs(self, pruning, kept, present):
        """Number of calls between the method and the nearest log line of the run: from the line down, from the line up. Only through methods that stay."""
        down, up, groups, bundles = defaultdict(set), defaultdict(set), self.graph.groups, set()

        def link(node, below):
            down[node].update(below)
            for x in below:
                up[x].add(node)
        for m in kept:
            direct, own_bundles = pruning.callees(m)
            bundles |= own_bundles
            link(m, [*(direct & kept), *(("bundle", b) for b in own_bundles)])
        for b in bundles:
            link(("bundle", b), [("group", g) for g in groups.of_bundle[b]])
        for g in {g for b in bundles for g in groups.of_bundle[b]}:
            link(("group", g), kept.intersection(groups.methods[g]))
        below, above = (steps_from(present, links) for links in (down, up))
        return np.array([[below.get(m, FAR_FROM_LOG), above.get(m, FAR_FROM_LOG)] for m in self.methods], np.float32)

    # ---------- the graph ----------
    def distances(self, walk):
        """Distance from the failure: of the method, as forgotten code, by its result, by its exception; and the share of methods that are nearer."""
        out = np.full((len(self.methods), 5), LIMIT)
        for column, costs in enumerate((walk.cost, walk.forgotten)):
            for m, c in costs.items():
                if m in self.row:
                    out[self.row[m], column] = c
        for node, c in walk.reached():
            if node[0] in (RESULT, EXCEPTION) and node[1] in self.row:
                at = self.row[node[1]], 2 if node[0] == RESULT else 3
                out[at] = min(out[at], c)
        nearest = out[:, :2].min(1)
        out[:, 4] = np.searchsorted(np.sort(nearest), nearest) / len(self.methods) * 100
        return out.astype(np.float32)


    def table(self, message, starts, failing, source, present, pruning, kept, walk):
        """All features in the order that the trained model expects."""
        return np.hstack([self.text(message, starts), self.form(starts, failing), self.named_in_failing_method(starts[0].method, source),
                          self.near_logs(present), self.distances(walk), self.calls_to_logs(pruning, kept, present)])


def steps_from(starts, links):
    """{node: number of calls}; a group or a bundle of them is not a step of its own."""
    found, front = dict.fromkeys(starts, 0), list(starts)
    for step in range(1, MAX_CALLS_TO_LOG + 1):
        later = []
        while front:
            for node in links.get(front.pop(), ()):
                if node not in found:
                    found[node] = step
                    (front if isinstance(node, tuple) else later).append(node)
        front = later
    return found


# ---------- the model ----------
def training_rows(name, is_cause, text, distance=None):
    """The causes and wrong methods that look right: by the text, by the distance, and some at random. Nothing for a bug without a cause among the methods."""
    if not is_cause.any():
        return []
    nearest = lambda key: np.argsort(key, kind="stable")[:100].tolist()
    at_random = np.random.default_rng(zlib.crc32(name.encode())).permutation(len(is_cause))[:200]
    chosen = {*np.flatnonzero(is_cause).tolist(), *nearest(-text.sum(1)), *at_random.tolist()}
    if distance is not None:
        chosen.update(nearest(distance[:, :2].min(1)))
    return sorted(chosen)


def train(bugs, seeds=SEEDS):
    """bugs: [(features, is_cause)], one table per bug. Models with different seeds, their scores are added."""
    import lightgbm
    features, labels, sizes = np.vstack([x for x, _ in bugs]), np.concatenate([y for _, y in bugs]).astype(int), [len(y) for _, y in bugs]
    return [lightgbm.train(dict(MODEL, seed=seed), lightgbm.Dataset(features, labels, group=sizes), ROUNDS) for seed in seeds]


def load_models():
    """The model that was trained on all bugs of the experiment. One, because three find the cause as often as one."""
    import lightgbm
    return [lightgbm.Booster(model_file=TRAINED)]


def scores(models, features):
    return sum(model.predict(features, raw_score=True) for model in models)
