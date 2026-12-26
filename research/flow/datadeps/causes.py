"""Lost pairs and mutants by cause. Every rule was written by hand after reading the loss. python causes.py RESULT.json ..."""

import collections
import json
import re
import sys

# cause: (program here, hole of SOUNDNESS.md, what the graph does)
CAUSES = {
    "left side of a store": ("D02", "S2", "a statement that fails while it stores (a[i] = x, o.f = x) does not lead to the array, the index and the object on its left side"),
    "object filled through the method it is passed to": ("D01", "S18", "a parameter is kept in a field and the field is an argument of the filling call; `kept` wants a change through the field itself"),
    "object wrapped before it is kept": ("D13", "S18", "`kept` wants the parameter itself, not new Filter(p)"),
    "own method returns its parameter": ("D16", "S18", "`getter` keeps only fields, so f(p) that returns p is another object"),
    "later calls of a chain": ("D15", "S17", "`holders`: append is not in KEEP, so in p.append(a).append(b) only a gets into p"),
    "library runs the comparator while it changes its argument": ("D14", "S14", "the change of a sorted array has the arguments of the call, not the call"),
    "field declared in a library parent": ("D08", "S25", "`find_place` drops a field that no source declares; its value is read by the class or by a library getter (JsonParser._currToken)"),
    "content behind super(...) of a library parent": ("", "S16", "what the parent keeps is not followed for super(out), super.mark()"),
    "callback fills the object the library gives": ("D10", "", "the result of a void callback is what it writes into its parameter; `go_R` follows only returned values"),
    "exception of the language": ("D03 D05", "S2", "null, index and division throw without a throw statement"),
    "receiver decides which override runs": ("D09", "S5", "the reason why a method runs has no object of the call"),
    "Long.TYPE is typed as long": ("D11", "S26", "no method takes the argument, the call has no target"),
    "library parent of a library type": ("D12", "S25", "the class extends one library type and goes to the library under the name of another one above it"),
    "library method changes its argument, name not in the list": ("", "S15", "AccessibleObject.setAccessible(fields, true)"),
    "field written by reflection": ("", "S45", "Field.set in the deserializer"),
    "through a file": ("", "S53", "one class writes the file, another reads it"),
    "generated proxy": ("", "limit", "cglib classes of mocks have no source"),
    "lock": ("", "limit", "synchronized (field): the lock object, no value depends on it"),
    "error of the recorder": ("", "-", "a static block ran between a made accessor and its caller"),
}
PAIRS = [
    (r"store into an element", "", "left side of a store"),
    (r"", r"^result\[0\] = callable", "left side of a store"),
    (r"", r"synchronized", "lock"),
    (r"", r"accum\.toString", "object filled through the method it is passed to"),
    (r"", r"Constants\.wwd", "error of the recorder"),
]
MUTANTS = [
    (r"Compress-1 Cpio", "object wrapped before it is kept"),
    (r"Gson-1 JsonWriter", "own method returns its parameter"),
    (r"Jsoup-8 Entities", "later calls of a chain"),
    (r"Compress-32 |Csv-\d+ ExtendedBufferedReader", "content behind super(...) of a library parent"),
    (r"Compress-36 ", "through a file"),
    (r"Jsoup-(16|33) ", "object filled through the method it is passed to"),
    (r"\$1\.compare", "library runs the comparator while it changes its argument"),
    (r"JacksonXml-\d+ (ToXmlGenerator|FromXmlParser|XmlReadContext)", "field declared in a library parent"),
    (r"JacksonCore-24 ", "Long.TYPE is typed as long"),
    (r"JacksonDatabind-30 TokenBuffer.* 800[23]$|Mockito-1 (Default|FieldSetter)", "field written by reflection"),
    (r"JacksonDatabind-30 TokenBuffer", "field declared in a library parent"),
    (r"Csv-3 ", "library parent of a library type"),
    (r"Chart-6 ", "callback fills the object the library gives"),
    (r"Chart-25 |Time-1 ", "exception of the language"),
    (r"Jsoup-26 HtmlTreeBuilder", "receiver decides which override runs"),
    (r"Gson-1 ObjectNavigator", "library method changes its argument, name not in the list"),
    (r"Mockito-", "generated proxy"),
    (r"Gson-\d+ (JsonReader|JsonWriter|JsonTreeReader)|CharTypes|Entities\.load|Lang-6 |MultiStartUnivariateRealOptimizer\.opt|MersenneTwister|XPathParser\.<init>|EigenDecomp|BasicGJ|Node\.ensureProperty|FunctionType|JSTypeRegistry\.(<init>|initializeBuiltInTypes)",
     "left side of a store"),
]


def main():
    pairs, mutants, unknown = collections.defaultdict(set), collections.defaultdict(list), []
    where = collections.defaultdict(set)
    bare = collections.Counter()
    for f in sys.argv[1:]:
        for r in json.load(open(f)):
            for x in r["data"]["lost"] if r["status"] == "ok" else ():
                if x["inner"] == "between":
                    cause = next((c for a, b, c in PAIRS if re.search(a, x["why"]) and re.search(b, x["read"])), None)
                    key = x["what"], x["field"], x["reader"].split(":")[0], x["writer"].split(":")[0], r["name"].rsplit("-", 1)[0]
                    pairs[cause].add(key) if cause else unknown.append(x)
                    where[cause].add(r["name"])
            for m in r.get("mutants", ()):
                if m["verdict"] == "not placed" and m["outcome"] == "FAIL":
                    bare[r["name"].rsplit("-", 1)[0]] += 1
                if m.get("kind") == "fail" and (m["verdict"] != "found" or m["statement"] is not True):
                    text = f"{r['name']} {m['method']} {m['id']}"
                    cause = next((c for p, c in MUTANTS if re.search(p, text)), None)
                    mutants[cause].append((r["name"], m["method"], m["verdict"] != "found"))
                    where[cause].add(r["name"])
                    if not cause:
                        unknown.append({k: m.get(k) for k in ("id", "method", "line", "change", "verdict", "statement", "text")} | {"bug": r["name"]})
    print(f"{'cause':58s} {'program':8s} {'hole':6s} pairs  mutants (method lost)  methods  bugs  projects")
    for c in sorted(CAUSES, key=lambda c: (-len({x[:2] for x in mutants[c]}), -len(pairs[c]))):
        ms = mutants[c]
        print(f"{c:58s} {CAUSES[c][0]:8s} {CAUSES[c][1]:6s} {len(pairs[c]):5d} {len(ms):8d} ({sum(x[2] for x in ms):d}) {len({(x[0].rsplit('-', 1)[0], x[1]) for x in ms}):15d} {len(where[c]):8d} {len({x.rsplit('-', 1)[0] for x in where[c]}):6d}")
    print("failed mutants in an initializer with a bare literal, no node in the graph:", sum(bare.values()), dict(bare))
    print("not explained:", len(unknown))
    for x in unknown:
        print("   ", x)


if __name__ == "__main__":
    main()
