"""Run one version (original or mutant) of a subject on a fixed workload.

This file is executed in a separate process (``python -I runner.py ...``) and
uses the standard library only. It writes one JSON document:

    {"status": "ok" | "import_error",
     "records":  [{"rid", "level", "logger", "message"}, ...],   # observable logs
     "sites":    [source line of each record or null],          # hidden oracle (diagnostics, masks)
     "results":  {rid: repr(normalized return value)},          # hidden output
     "coverage": {rid: [executed line numbers of the subject]},  # hidden, for M4 only
     "aborted":  [rid, ...]}                                     # step budget hit

The request id is attached to each record by the driver (like a logging MDC);
the subject code does not see it. Line coverage is collected with
``sys.settrace``. A request that executes more than STEP_BUDGET lines is
stopped with an exception, which makes hangs deterministic.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import sys
import types

STEP_BUDGET = 5000


class StepBudgetExceeded(BaseException):
    """Raised by the tracer; BaseException so that `except Exception` does not catch it."""


class Capture(logging.Handler):
    def __init__(self, filename):
        super().__init__(level=logging.DEBUG)
        self.filename = filename
        self.rid = None
        self.records = []
        self.sites = []  # hidden oracle: source line of each record (None if not from the subject)

    def emit(self, record):
        self.records.append({
            "rid": self.rid,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        })
        self.sites.append(record.lineno if record.pathname == self.filename else None)


class Tracer:
    def __init__(self, filename, budget=STEP_BUDGET):
        self.filename = filename
        self.budget = budget
        self.lines = set()
        self.steps = 0

    def reset(self):
        self.lines = set()
        self.steps = 0

    def global_trace(self, frame, event, arg):
        if frame.f_code.co_filename != self.filename:
            return None
        return self.local_trace

    def local_trace(self, frame, event, arg):
        if event == "line":
            self.lines.add(frame.f_lineno)
            self.steps += 1
            if self.steps > self.budget:
                raise StepBudgetExceeded()
        return self.local_trace


# ── workloads (fixed, deterministic) ────────────────────────────────────────


def retry_requests():
    """RetryService.execute(failures_before_success, max_attempts)."""
    return [
        {"rid": f"f{failures}-m{attempts}", "failures": failures, "max_attempts": attempts}
        for failures in range(5)
        for attempts in range(1, 5)
    ]


def retry_call(module, state, req):
    if state.get("service") is None:
        state["service"] = module.RetryService()
    result = state["service"].execute(req["failures"], max_attempts=req["max_attempts"])
    if isinstance(result, dict):  # duration_ms is wall time: not part of the output
        result = {k: v for k, v in result.items() if k != "duration_ms"}
    return result


SKUS = ["apple", "bread", "cheese", "wine", "lamp", "phone"]


def shop_requests(seed=20261211, count=70):
    """A fixed mix of hand-written edge cases and seeded random requests."""
    rng = random.Random(seed)
    base_plan = {"primary_failures": 0, "backup_down": False, "carrier_down": False}

    def plan(**kw):
        value = dict(base_plan)
        value.update(kw)
        return value

    def order(rid, items, card="ok", coupon="", address="12 main street", **kw):
        return {"rid": rid, "kind": "order", "items": items, "card": card,
                "coupon": coupon, "address": address, "plan": plan(**kw)}

    fixed = [
        order("r000", [{"sku": "apple", "qty": 2}]),
        order("r001", [{"sku": "wine", "qty": 3}], coupon="SAVE10"),
        order("r002", [{"sku": "bread", "qty": 1}], coupon="SAVE10"),
        order("r003", [{"sku": "cheese", "qty": 1}], coupon="BOGUS"),
        order("r004", []),
        order("r005", [{"sku": "caviar", "qty": 1}]),
        order("r006", [{"sku": "apple", "qty": 0}]),
        order("r007", [{"sku": "apple", "qty": 6}]),
        order("r008", [{"sku": "apple", "qty": 1}], address="x"),
        order("r009", [{"sku": "lamp", "qty": 1}], address="remote hill 7"),
        order("r010", [{"sku": "bread", "qty": 2}], primary_failures=1),
        order("r011", [{"sku": "bread", "qty": 2}], primary_failures=2),
        order("r012", [{"sku": "bread", "qty": 2}], primary_failures=3),
        order("r013", [{"sku": "bread", "qty": 2}], primary_failures=4, backup_down=True),
        order("r014", [{"sku": "cheese", "qty": 2}], card="declined"),
        order("r015", [{"sku": "cheese", "qty": 2}], card="expired"),
        order("r016", [{"sku": "phone", "qty": 2}]),
        order("r017", [{"sku": "apple", "qty": 3}], carrier_down=True),
        order("r018", [{"sku": "lamp", "qty": 3}], carrier_down=True),
        order("r019", [{"sku": "lamp", "qty": 2}, {"sku": "phone", "qty": 2}]),
        {"rid": "r020", "kind": "refund", "order_rid": "r000", "plan": plan()},
        {"rid": "r021", "kind": "refund", "order_rid": "r000", "plan": plan()},
        {"rid": "r022", "kind": "refund", "order_rid": "nope", "plan": plan()},
        {"rid": "r023", "kind": "refund", "order_rid": "r001", "plan": plan(primary_failures=3)},
        {"rid": "r024", "kind": "refund", "order_rid": "r010", "plan": plan(primary_failures=2)},
        {"rid": "r025", "kind": "quote", "items": [{"sku": "wine", "qty": 2}], "coupon": "",
         "address": "remote lake 3", "plan": plan()},
        {"rid": "r026", "kind": "quote", "items": [], "coupon": "", "address": "12 main street",
         "plan": plan()},
        {"rid": "r027", "kind": "audit", "plan": plan()},
    ]
    requests = list(fixed)
    completed = [r["rid"] for r in fixed if r["kind"] == "order"]
    for index in range(len(fixed), count):
        rid = f"r{index:03d}"
        roll = rng.random()
        if roll < 0.15 and completed:
            requests.append({"rid": rid, "kind": "refund", "order_rid": rng.choice(completed),
                             "plan": plan(primary_failures=rng.choice([0, 0, 1, 3]))})
            continue
        items = [{"sku": rng.choice(SKUS), "qty": rng.choice([1, 1, 2, 3, 5, 6])}
                 for _ in range(rng.choice([1, 1, 2, 3]))]
        address = rng.choice(["12 main street", "remote farm 9", "7 oak lane", "ab"])
        coupon = rng.choice(["", "", "SAVE10", "OLD5"])
        req_plan = plan(primary_failures=rng.choice([0, 0, 0, 1, 2, 3]),
                        backup_down=rng.random() < 0.3, carrier_down=rng.random() < 0.2)
        if roll < 0.25:
            requests.append({"rid": rid, "kind": "quote", "items": items, "coupon": coupon,
                             "address": address, "plan": req_plan})
            continue
        card = rng.choice(["ok", "ok", "ok", "ok", "declined", "expired"])
        requests.append({"rid": rid, "kind": "order", "items": items, "card": card,
                         "coupon": coupon, "address": address, "plan": req_plan})
        completed.append(rid)
    return requests


def shop_call(module, state, req):
    if state.get("gateway") is None:
        state["gateway"] = module.Gateway()
    return state["gateway"].handle(req)


PIPE_SKUS = ["kettle", "mug", "tea", "lamp", "desk", "chair", "pen", "paper"]
PIPE_CUSTOMERS = [f"c{i:02d}" for i in range(1, 13)]
PIPE_REGIONS = ["north", "south", "east", "west"]


def pipe_requests(seed=20261212, count=160):
    """Order pipeline (round 2): hand-written edge cases, then a seeded mix.

    Every 6th request is a "dispatch" (it books queued shipments); requests 58,
    118 and the last one are "reconcile". req["t"] is the logical clock.
    """
    rng = random.Random(seed)

    def plan(capture_failures=0, carrier_down=False):
        return {"capture_failures": capture_failures, "carrier_down": carrier_down}

    def order(customer, lines, promo="", redeem=0, card="ok", express=False, **kw):
        return {"kind": "order", "customer": customer, "lines": lines, "promo": promo,
                "redeem": redeem, "card": card, "express": express, "plan": plan(**kw)}

    def line(sku, qty):
        return {"sku": sku, "qty": qty}

    fixed = [
        order("c01", [line("mug", 2)]),
        order("c02", [line("tea", 3), line("pen", 6)], promo="SPRING"),
        order("c03", [line("lamp", 1)], promo="SPRING"),
        order("c04", [line("kettle", 1)], promo="OLD"),
        order("c99", [line("mug", 1)]),
        order("c12", [line("mug", 1)]),
        order("c05", []),
        order("c06", [line("pen", 1)] * 6),
        order("c06", [line("mug", 9)]),
        order("c07", [line("sofa", 1)]),
        order("c08", [line("desk", 1)], express=True),
        order("c09", [line("chair", 2)], card="stolen"),
        order("c10", [line("tea", 2)], capture_failures=1),
        order("c11", [line("tea", 2)], capture_failures=3),
        order("c05", [line("desk", 2), line("chair", 2)]),
        order("c01", [line("mug", 1)], redeem=30),
        {"kind": "points", "customer": "c02"},
        {"kind": "points", "customer": "c77"},
        {"kind": "quote", "customer": "c03", "lines": [line("kettle", 2)], "promo": "", "redeem": 0},
        {"kind": "quote", "customer": "c03", "lines": [], "promo": "", "redeem": 0},
        {"kind": "reprice", "sku": "mug", "price": 700},
        {"kind": "reprice", "sku": "sofa", "price": 700},
        {"kind": "reprice", "sku": "tea", "price": 0},
        {"kind": "restock", "sku": "desk", "qty": 2},
        {"kind": "move", "customer": "c09", "region": "east"},
        {"kind": "move", "customer": "c04", "region": "moon"},
        order("c09", [line("kettle", 2)]),
        {"kind": "refund", "order": "p000"},
        {"kind": "refund", "order": "p000"},
        {"kind": "refund", "order": "p999"},
        {"kind": "audit"},
    ]
    requests = []
    issued = []
    fixed_iter = iter(fixed)
    for index in range(count):
        rid = f"p{index:03d}"
        if index % 6 == 5:
            req = {"kind": "dispatch", "plan": plan(carrier_down=rng.random() < 0.15)}
        elif index in (58, 118, count - 1):
            req = {"kind": "reconcile"}
        else:
            req = next(fixed_iter, None)
            if req is None:
                roll = rng.random()
                customer = rng.choice(PIPE_CUSTOMERS)
                if roll < 0.10 and issued:
                    req = {"kind": "refund", "order": rng.choice(issued)}
                elif roll < 0.13:
                    req = {"kind": "points", "customer": customer}
                elif roll < 0.17:
                    req = {"kind": "reprice", "sku": rng.choice(PIPE_SKUS),
                           "price": rng.choice([150, 600, 1300, 4100, 9900, 15900])}
                elif roll < 0.21:
                    req = {"kind": "restock", "sku": rng.choice(PIPE_SKUS), "qty": rng.choice([2, 5, 10])}
                elif roll < 0.24:
                    req = {"kind": "move", "customer": customer, "region": rng.choice(PIPE_REGIONS)}
                else:
                    lines = [line(rng.choice(PIPE_SKUS), rng.choice([1, 1, 2, 3, 5, 6]))
                             for _ in range(rng.choice([1, 1, 2, 3]))]
                    promo = rng.choice(["", "", "", "SPRING", "OLD"])
                    redeem = rng.choice([0, 0, 0, 20, 50, 200])
                    if roll < 0.32:
                        req = {"kind": "quote", "customer": customer, "lines": lines, "promo": promo,
                               "redeem": redeem}
                    else:
                        req = order(customer, lines, promo=promo, redeem=redeem,
                                    card=rng.choice(["ok"] * 9 + ["stolen"]),
                                    express=rng.random() < 0.25,
                                    capture_failures=rng.choice([0] * 6 + [1, 2, 3]))
        req = dict(req)
        req["rid"] = rid
        req["t"] = index
        if req["kind"] == "order":
            req["oid"] = rid
            issued.append(rid)
        requests.append(req)
    return requests


def pipe_call(module, state, req):
    if state.get("platform") is None:
        state["platform"] = module.Platform()
    return state["platform"].handle(req)


WORKLOADS = {
    "retry": (retry_requests, retry_call),
    "shop": (shop_requests, shop_call),
    "pipe": (pipe_requests, pipe_call),
}
# Longer requests (dispatch, reconciliation over all orders) need a larger budget.
STEP_BUDGETS = {"pipe": 40000}


# ── driver ──────────────────────────────────────────────────────────────────


def run(source: str, filename: str, workload: str) -> dict:
    capture = Capture(filename)
    root = logging.getLogger()
    root.handlers[:] = [capture]
    root.setLevel(logging.DEBUG)
    logging.lastResort = None

    module = types.ModuleType("subject_under_test")
    module.__file__ = filename
    sys.modules[module.__name__] = module
    try:
        exec(compile(source, filename, "exec"), module.__dict__)
    except BaseException as error:  # noqa: BLE001 - a mutant may break the import
        return {"status": "import_error", "error": f"{type(error).__name__}: {error}",
                "records": [], "sites": [], "results": {}, "coverage": {}, "aborted": []}
    # Keep module-level log setup of the subject (for example propagate=False) from hiding records.
    for name in list(logging.root.manager.loggerDict):
        candidate = logging.getLogger(name)
        candidate.propagate = True
        candidate.handlers[:] = []
        candidate.disabled = False

    make_requests, call = WORKLOADS[workload]
    tracer = Tracer(filename, STEP_BUDGETS.get(workload, STEP_BUDGET))
    state: dict = {}
    results, coverage, aborted = {}, {}, []
    for req in make_requests():
        rid = req["rid"]
        capture.rid = rid
        tracer.reset()
        sys.settrace(tracer.global_trace)
        try:
            value = repr(call(module, state, req))
        except StepBudgetExceeded:
            value = "<aborted: step budget>"
            aborted.append(rid)
        except BaseException as error:  # noqa: BLE001 - a framework would catch this
            value = f"<error {type(error).__name__}>"
        finally:
            sys.settrace(None)
        if value.startswith("<"):
            # What a web framework logs for an unhandled error (not a subject log site).
            capture.records.append({"rid": rid, "level": "ERROR", "logger": "framework",
                                    "message": f"request aborted {value.strip('<>')}"})
            capture.sites.append(None)
        results[rid] = value
        coverage[rid] = sorted(tracer.lines)
    return {"status": "ok", "records": capture.records, "sites": capture.sites,
            "results": results, "coverage": coverage, "aborted": aborted}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", required=True, help="file with the program text to run")
    parser.add_argument("--filename", required=True, help="original path (line numbers refer to it)")
    parser.add_argument("--workload", required=True, choices=sorted(WORKLOADS))
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    with open(args.source, encoding="utf-8") as handle:
        source = handle.read()
    payload = run(source, args.filename, args.workload)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle)
    return 0


if __name__ == "__main__":
    sys.exit(main())
