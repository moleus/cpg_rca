import unittest
import numpy as np

from whole.line_rules import HEADER, compiler, promote, rank, screen, tiers


def rec(text, frames=()):
    return dict(logs=[text], extra=[], headers=[], frames=list(frames))


class Checks(unittest.TestCase):
    def test_channels(self):
        for k in ("id", "summary", "description", "targets", "fix", "issue"):
            with self.assertRaises(ValueError):
                screen(dict(rec("NullPointerException"), **{k:"extra"}))
        for t in ("NullPointerException", "Long cannot be cast to Integer",
                  "ClassCastException: Long cannot be cast to Long",
                  "ClassCastException: org.demo.Long cannot be cast to Integer",
                  "ClassCastException: Foo cannot be cast to Integer"):
            self.assertFalse(any(screen(rec(t))))
        self.assertEqual(screen(rec("java.lang.ClassCastException: class java.lang.Long cannot be cast to class java.lang.Integer"))[1],
                         ["Long:Integer"])

    def test_ranking(self):
        rows = []
        for i in range(13):
            r = ["-1"] * len(HEADER)
            r[1], r[3] = str(i+1), str(int(i != 1))
            r[HEADER.index("all_raw_exact")] = "2" if i < 4 else "3"
            if i == 2: r[HEADER.index("all_raw_methods")] = "0"
            if i == 3: r[HEADER.index("all_deep_receiver")] = "1"
            rows.append(r)
        t = tiers(rows, [], np.full(13, 1))
        self.assertEqual(np.flatnonzero(t["line_two"]).tolist(), [0,2,3])
        self.assertEqual(np.flatnonzero(t["line_only"]).tolist(), [0])
        self.assertFalse(t["moved_two"].any())
        s = np.array([0.] + [2.]*9 + [1.]*2 + [0.])
        self.assertEqual(rank(s, [10]), 11)
        self.assertEqual(rank(s, []), 0)
        self.assertIs(promote(s, t["combined"]), s)
        self.assertEqual(rank(promote(s, t["line_only"]), [0]), 1)
        self.assertEqual(rank(promote(s, t["line_only"]), [10]), 12)

    def test_loops(self):
        files, frames = {}, []
        for i, (init, body, expr) in enumerate([
            ("=new int[0]", "this.a=x;", "a"), ("=new int[0]", "if(x!=null)this.a=x;", "a"),
            ("=new int[0]", "if(x==null)return; this.a=x;", "a"),
            ("=new int[0]", "this.a=x;", "other"), ("", "this.a=x;", "a"),
            ("=new int[0]", "this.a=x;", "a"), ("=new int[0]", "this.a=x;", "this.a"),
            ("=new int[0]", "java.util.Objects.requireNonNull(x); this.a=x;", "a")
        ]):
            c = "Probe" + str(i)
            files[c+".java"] = (f"class {c} {{ int[] a{init}; {c}(int[] x){{{body}}}\n"
                              f"void read(int[] other){{\n for(int y:{expr}){{}}\n}}}}").encode()
            frames.append(f"{c}.read({c}.java:{2 if i==5 else 3})")
        marks, stats, counts = compiler(screen(rec("NullPointerException", frames)), files, lambda _: True)
        self.assertEqual([stats[k] for k in ("paths","visited","syntax","attribution")],[8,16,0,0])
        self.assertEqual(sorted(m["id"] for m in marks), [1,13])
        self.assertEqual(counts["guarded"], 3)
        self.assertTrue(all(m["source_line"] == 3 for m in marks))

    def test_casts(self):
        code = b"""class Probe {
          enum T { INT, LONG }
          Object a(T t,String s){if(t==T.INT)return Long.parseLong(s);return null;}
          Object b(T t,String s){Object x=null; switch(t){case LONG:x=Integer.parseInt(s);break; default:break;}return x;}
          Object c(T t,String s){if(t==T.LONG)return Long.parseLong(s);return null;}
          Object d(T t,String s){if(t==T.INT)if(s!=null)return Long.parseLong(s);return null;}
          long e(T t,String s){if(t==T.INT)return Long.parseLong(s);return 0;}
          Object f(T t,String s){if(t!=T.INT)return Long.parseLong(s);return null;}
          Object g(T t,String s){if(t.equals(T.INT))return (Object)Long.parseLong(s);return null;}
        }
        class Wrong {
          static class Long {static long parseLong(String s){return 1;}}
          Object f(String t,String s){if(t.equals("INT"))return Long.parseLong(s);return null;}
        }"""
        marks, stats, counts = compiler(screen(rec("ClassCastException: Long cannot be cast to Integer")),
                                        {"Probe.java":code},lambda _:True)
        self.assertEqual(stats["syntax"] + stats["attribution"], 0)
        self.assertEqual(sorted((m["kind"],m["line"]) for m in marks), [("numeric",3),("numeric",9),("swapped",4)])
        self.assertGreaterEqual(counts["ambiguousBranch"], 1)


if __name__ == "__main__":
    unittest.main()
