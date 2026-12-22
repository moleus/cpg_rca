"""Cross-table controls requiring only public aggregates and ID-only witnesses."""
import unittest
from collections import Counter

from stored_graphs import read, RESULTS


def rows(folder,name):
    return read(RESULTS/folder/(name+".csv"))


class Public(unittest.TestCase):
    def test_denominators(self):
        main = {r["issue"] for r in rows("routes","inventory")}
        new = {r["issue"] for r in rows("route18","coverage")}
        dev = {r["issue"] for r in rows("route-repair","search")}
        self.assertEqual((len(main),len(new),len(dev)),(238,4,10))
        self.assertTrue(dev<main and main.isdisjoint(new))
        self.assertEqual(dev|new,{r["issue"] for r in rows("collection-origins","readers")})
        self.assertEqual(dev,{r["issue"] for r in rows("route-cuts","trials")})
        for d,n in (("routes",8092),("route-repair",1540),("route-cuts",2736),("collection-origins",56)):
            data = rows(d,"scores")
            self.assertEqual(len(data),n)
            for r in data:
                self.assertEqual(len(set(r["ids"].split())),int(r["promoted"]))
                self.assertLess(int(r["ahead"]),10)
                self.assertGreaterEqual(int(r["ahead"])+int(r["tied"]),10)

    def test_paired(self):
        cases = rows("routes","cases")
        for r in rows("routes","summary"):
            if r["unit"]!="reports":
                continue
            def includes(x):
                if x["model"]!=r["model"]:
                    return False
                if x["wave"]=="seventeenth":
                    return r["group"]==("behavior" if x["view"]=="behavior" else "development")
                return (r["group"] in ("transfer",x["wave"],"overlap" if x["overlap"]=="1" else "no_archive")
                        or (r["group"]=="shifted" and x["wave"]=="ninth" and int(x["shifts"])))
            pair = [(int(x["base"]),int(x[r["arm"]])) for x in cases if includes(x)]
            self.assertEqual(len(pair),int(r["n"]))
            self.assertEqual(sum(0<y<=10 for x,y in pair),int(r["top10"]))
            self.assertEqual(sum(0<y<=10<x for x,y in pair),int(r["wins"]))
            self.assertEqual(sum(0<x<=10<y for x,y in pair),int(r["losses"]))
            self.assertAlmostEqual(sum(1/y for _,y in pair if 0<y<=30)/len(pair),float(r["mrr30"]),places=8)
        for r in rows("routes","input-cuts"):
            self.assertEqual(int(r["after"])-int(r["before"]),int(r["gain"])-int(r["loss"]))

    def test_seeds(self):
        flags = rows("collection-origins","witnesses")
        target = [r for r in flags if r["issue"]=="TUSCANY-2229" and r["writer"]=="13945"]
        self.assertEqual(len(target),9)
        self.assertEqual(sorted(int(r["write_line"]) for r in target if r["kind"]=="same"),[171,196,222])
        self.assertEqual({r["read_line"] for r in target if r["kind"]=="same"},{"332"})
        self.assertEqual({r["read_line"] for r in target if r["kind"]=="different"},{"321","346"})
        self.assertEqual({r["status"] for r in rows("collection-origins","scores")
                          if r["issue"]=="TUSCANY-2229" and r["arm"]!="base"},{"overflow"})

    def test_last_argument(self):
        steps = [r for r in rows("route18","hops") if r["issue"]=="FOP-3129"]
        self.assertEqual([int(r["step"]) for r in steps],list(range(54)))
        self.assertFalse(any(r["change"] for r in steps))
        self.assertEqual(steps[-1]["line"],"704")
        last = [r for r in rows("route18","branches") if r["issue"]=="FOP-3129" and r["step"]=="53"]
        self.assertEqual({r["prev"] for r in last},{steps[-2]["node"]})
        self.assertEqual(sorted(int(r["line"]) for r in last),[557,567,606,704])
        self.assertTrue(any(r["node"]=="170885" and r["depth"]=="53" for r in rows("route18","contact")))

    def test_nested_paths(self):
        sets = {(r["issue"],r["model"],r["arm"],r["policy"]):set(r["ids"].split())
                for r in rows("route-repair","scores")}
        for (k,m,a,p),v in sets.items():
            if p in ("stored","reversed"):
                self.assertLessEqual(v,sets[k,m,a,"equal"])
                self.assertLessEqual(sets[k,m,a,"equal"],sets[k,m,a,"valid"])
            if p=="raw_tree":
                self.assertEqual(v,sets[k,m,a,"stored"])
            if p=="raw_valid":
                self.assertEqual(v,sets[k,m,a,"valid"])
        accepted = Counter((r["source"],r["stored"]) for r in rows("route-repair","paths"))
        self.assertEqual(accepted["exact","1"],22)
        self.assertEqual(accepted["exact","0"],56)


if __name__=="__main__":
    unittest.main()
