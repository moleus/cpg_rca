import unittest
from slice_java import *
from index_java import name


def case(body):
    tree = PARSER.parse(
        ("class C { void f(int seed){ " + body + " }}").encode()
    ).root_node
    assert not tree.has_error, tree
    m = Local(tree.named_children[0].child_by_field_name("body").named_children[0])
    site = next(c for c in m.calls if name(c) == "error")
    evidence = m.evidence(site)
    names = {c.start_byte: name(c) for c in m.calls}
    return {
        k: {names[n] for n in (v["calls"] if type(v) == dict else v)}
        for k, v in evidence.items()
        if k != "predicates"
    }, evidence


class Dependency(unittest.TestCase):
    def test_decoy(self):
        names, _ = case(
            'int x=product(); int y=currency(); int z=stock(); if(x < 0) log.error("failed");'
        )
        self.assertEqual(names["guard"], {"product"})
        self.assertEqual(names["value"], set())
        self.assertEqual(names["before"], {"product", "currency", "stock"})

    def test_reassignment_and_recursion(self):
        names, _ = case('int n=old(); n=read(); int v=wrap(n); log.error("{}",v);')
        self.assertEqual(names["value"], {"read", "wrap"})

    def test_conditional_redefinition(self):
        names, _ = case('int n=initial(); if(seed>0) n=other(); log.error("{}",n);')
        self.assertEqual(names["value"], {"initial", "other"})

    def test_opposite_arm(self):
        names, _ = case(
            'int n=initial(); if(seed>0){n=other();}else{log.error("{}",n);}'
        )
        self.assertEqual(names["value"], {"initial"})

    def test_scopes(self):
        names, _ = case('{int n=unused();} int n=initial(); log.error("{}",n);')
        self.assertEqual(names["value"], {"initial"})

    def test_params(self):
        names, e = case('int n=seed; int v=convert(n); log.error("{}",v);')
        self.assertEqual(e["value"]["parameters"], {0: 2})

    def test_catch(self):
        names, _ = case(
            'outside(); try { read(); save(); } catch(Exception e) { log.error("failed",e); }'
        )
        self.assertEqual(names["catch"], {"read", "save"})
        self.assertEqual(names["value"], set())

    def test_early(self):
        names, _ = case('if(healthy()) return; noise(); log.error("failed");')
        self.assertEqual(names["exit"], {"healthy"})
        self.assertEqual(names["guard"], set())

    def test_receiver(self):
        _, e = case('Foo x=load(); x.update(); log.error("failed {}",x.get());')
        self.assertEqual(len(e["value"]["state"]), 1)

    def test_const(self):
        n, _ = case('foo(); log.error("foo");')
        self.assertEqual(n["value"], set())


if __name__ == "__main__":
    unittest.main()
