"""Generate structured examples for the repository's real LogFlowExtractor.
An independent bounded interpreter supplies a *structural* language.
"""

from collections import defaultdict
import random, itertools
from common_a import write
from src.offline.flow import (
    SemanticUnit as Unit,
    SemanticUnitKind as K,
    SemanticFlowGraph,
    EntrypointFlowResult,
)
from src.offline.log import LogTemplateWithMethod
from src.offline.finite_state_machine import LogFlowExtractor


def seq(*xs):
    return ["s", *xs]


def either(a, b):
    return ["i", a, b]


def loop(a):
    return ["w", a]


def build(p):
    g = SemanticFlowGraph("0", "unit", "")
    templates = []

    def add(kind, s=""):
        key = str(len(g.nodes) + 1)
        g.nodes[key] = Unit(key, kind, s, key, call_node_ids=[key] if s else [])
        if s:
            templates.append(LogTemplateWithMethod(key, "unit", "0", s, [s], 1))
        return key

    end = add(K.RETURN)

    def emit(node, tail):
        if isinstance(node, str):
            first = add(K.LOG_CALL, node)
            g.add_edge(first, tail)
            return first
        op, *args = node
        if op == "r":
            return end
        if op == "s":
            for n in reversed(args):
                tail = emit(n, tail)
            return tail
        assert op in ["i", "w"]
        first = add(K.CONDITION if op == "i" else K.LOOP)
        g.add_edge(first, emit(args[0], tail if op == "i" else first), "yes")
        g.add_edge(first, emit(args[1], tail) if op == "i" else tail, "no")
        return first

    g.start_node_id = emit(p, end)
    flow = EntrypointFlowResult("0", "unit", "unit", semantic_graphs={"unit": g})
    return LogFlowExtractor(templates).extract(flow)


class Machine:
    def __init__(self, fsm):
        self.start = fsm.start_states
        self.end = fsm.terminals
        self.steps = defaultdict(set)
        self.edges = defaultdict(set)
        self.labels = set()
        for e in fsm.transitions:
            self.steps[e.source, e.template].add(e.target)
            self.edges[e.source].add(e.target)
            self.labels.add(e.template)
        self.live = self.close(self.start)
        self.accepting = self.end.copy()
        changed = True
        while changed:
            prev = len(self.accepting)
            self.accepting.update(
                s for s, t in self.edges.items() if t & self.accepting
            )
            changed = len(self.accepting) > prev

    def close(self, S):
        S = set(S)
        q = list(S)
        while q:
            for t in self.edges.get(q.pop(), ()):
                if t not in S:
                    S.add(t)
                    q.append(t)
        return S

    def advance(self, states, a):
        return {t for s in states for t in self.steps.get((s, a), ())}

    def accept(self, word, mode="full"):
        states = self.start if mode == "full" else self.live
        for a in word:
            states = self.advance(states, a)
            if not states:
                return False
            if mode == "partial":
                states = self.close(states)
        return bool(states & (self.end if mode == "full" else self.accepting))

    def language(self, limit):
        # Exhaustive observable words, grouping identical labels as set transitions.
        todo = [((), self.start)]
        out = set()
        while todo:
            u, states = todo.pop()
            if states & self.end:
                out.add(u)
            if len(out) > 4096:
                raise OverflowError()
            if len(u) < limit:
                for a in self.labels:
                    t = self.advance(states, a)
                    if t:
                        todo.append((u + (a,), t))
        return out


def reference(p, limit=6):
    # Enumerate (emitted word, already returned). Loops by least fixed point.
    empty = {((), False)}

    def append(a, b):
        out = set()
        for u, halt in a:
            if halt:
                out.add((u, True))
                continue
            for v, stop in b:
                if len(u) + len(v) <= limit:
                    out.add((u + v, stop))
            if len(out) > 4096:
                raise OverflowError()
        return out

    def walk(t):
        if isinstance(t, str):
            return {((t,), False)}
        op, *args = t
        if op == "r":
            return {((), True)}
        if op == "i":
            return walk(args[0]) | walk(args[1])
        u = empty.copy()
        if op == "s":
            for a in args:
                u = append(u, walk(a))
            return u
        assert op == "w"
        child = walk(args[0])
        while True:
            new = append(u, child) - u
            if not new:
                return u
            u.update(new)
            if len(u) > 4096:
                raise OverflowError()

    return {u for u, halt in walk(p)}


def mutate(word, alphabet):
    d = defaultdict(set)
    for i in range(len(word)):
        d["delete"].add(word[:i] + word[i + 1 :])
        if i + 1 < len(word):
            d["swap"].add(word[:i] + word[i : i + 2][::-1] + word[i + 2 :])
        for a in alphabet:
            d["replace"].add(word[:i] + (a,) + word[i + 1 :])
    for i in range(len(word) + 1):
        for a in alphabet:
            d["insert"].add(word[:i] + (a,) + word[i:])
    return {name: words - {word} for name, words in d.items()}


class Ngram:
    def __init__(self, train, n):
        self.n = n
        self.seen = {x for w in train for x in self.grams(w)}

    def grams(self, w):
        t = ("^",) * (self.n - 1) + w + ("$",)
        return (t[i : i + self.n] for i in range(len(t) - self.n + 1))

    def accept(self, w):
        return all(g in self.seen for g in self.grams(w))


def learners(train):
    mem = set(train)
    return dict(
        exact=mem.__contains__,
        bigram=Ngram(train, 2).accept,
        trigram=Ngram(train, 3).accept,
    )


def fixture():
    # The first and last branch test the same boolean. A counted loop emits exactly twice.
    # A second independent flag emits a shared symbol followed by D or E.
    # Four bits determine four independently optional locations.
    p = seq(
        "A",
        either("B", "C"),
        loop("T"),
        either(seq("X", "D"), seq("X", "E")),
        *(either(q, seq()) for q in "JKLM"),
        either("F", "G"),
        "Z",
    )

    def execute(flags):
        b, t, *extra = flags
        return tuple(
            "A"
            + ("B" if b else "C")
            + "T" * 2
            + "X"
            + ("D" if t else "E")
            + "".join(a for a, f in zip("JKLM", extra) if f)
            + ("F" if b else "G")
            + "Z"
        )

    truth = sorted({execute(x) for x in itertools.product([0, 1], repeat=6)})
    random.Random(199).shuffle(truth)
    fsm = build(p)
    m = Machine(fsm)

    def count(w):
        return m.accept(w) and w.count("T") == 2

    def branch(w):
        return m.accept(w) and (("B" in w) == ("F" in w))

    def two(w):
        return count(w) and branch(w)

    mutants = defaultdict(set)
    for w in truth:
        for tag, group in mutate(w, sorted(m.labels)).items():
            mutants[tag].update(group)
    neg = set.union(*mutants.values()) - set(truth)
    mutants["all"] = neg
    out = []
    for i in range(10):
        train = [w for j, w in enumerate(truth) if j % 10 != i]
        test = truth[i::10]
        methods = dict(
            **learners(train),
            fsm=m.accept,
            count=count,
            branch=branch,
            both=two,
            partial=lambda w: m.accept(w, "partial"),
        )
        # Identical invalid vocabulary in each fold. Never sum negatives as independent samples.
        for key, pred in methods.items():
            pos = sum(map(pred, test))
            accepted = {w for w in neg if pred(w)}
            out.append(
                dict(
                    fold=i,
                    model=key,
                    valid=len(test),
                    accepted=pos,
                    invalid=len(neg),
                    false_accept=len(accepted),
                    **{
                        op: len(group & accepted)
                        for op, group in mutants.items()
                        if op != "all"
                    },
                )
            )
    write("machine_folds.csv", out)
    write(
        "mutations.csv",
        [
            dict(
                op=k,
                generated=len(u),
                also_valid=len(set(truth) & u),
                invalid=len(u - set(truth)),
            )
            for k, u in mutants.items()
        ],
    )
    noisy = []
    for i, w in enumerate(truth):
        other = truth[(i + 1) % len(truth)]
        inter = tuple(a for pair in itertools.zip_longest(w, other) for a in pair if a)
        for tag, v in [
            ("full", w),
            ("missing_one_T", w[:2] + w[3:]),
            ("middle", w[2:-2]),
            ("noise", w[:3] + ("?",) + w[3:]),
            ("interleaved", inter),
            ("request_filtered", w),
        ]:
            # Naive single-state choice, same order for all requests.
            one = {min(m.start)}
            for a in v:
                t = m.advance(one, a)
                one = {min(t)} if t else set()
            noisy.append(
                dict(
                    case=i,
                    view=tag,
                    length=len(v),
                    full=int(m.accept(v)),
                    fragment=int(m.accept(v, "fragment")),
                    partial=int(m.accept(v, "partial")),
                    greedy=int(bool(one & m.end)),
                    guarded=int(two(v)),
                )
            )
    write("machine_noise.csv", noisy)
    print(len(truth), len(neg), len(fsm.states), len(fsm.transitions))


if __name__ == "__main__":
    fixture()
