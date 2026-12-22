"""Path controls with known collisions and method visits."""
import unittest

from route_graph import Graph, chain
from route_repair import conflicts, flipped, routes


def toy(ops,edges):
    g = Graph.__new__(Graph)
    g.nodes = [None]+[(1,1,op,"warn" if op=="call" else "",0,1) for op in ops.split()]
    g.rev = {}
    for a,b,edge in edges:
        g.rev.setdefault(a,[]).append((b,edge))
    return g


class Paths(unittest.TestCase):
    def test_equal(self):
        g = toy("call guard call result op",[(1,2,"control"),(2,3,"condition"),(3,4,"return"),
                                               (1,5,"operand"),(5,3,"operand")])
        (kind,c,p), = routes(g,{1})
        self.assertEqual((kind,c),("predicate",1))
        _,via = g.walk({1})
        self.assertEqual(conflicts(p,via)[-1],"tie")
        self.assertEqual(chain(flipped(g,{1}),4),p)

    def test_shorter(self):
        g = toy("read static write call result call",
                [(1,2,"load"),(2,3,"store"),(3,4,"assign"),(4,5,"return"),(6,4,"receiver")])
        (a,_,path), = routes(g,{1,6})
        self.assertEqual(a,"field")
        self.assertEqual(conflicts(path,g.walk({1,6})[1])[-1],"shorter")
        self.assertEqual(conflicts(path,g.walk({1,4})[1])[-1],"root")
        self.assertEqual(conflicts(path,g.walk({1})[1])[-1],"kept")

    def test_forwarded_and_control(self):
        g = toy("throw call result call result",[(1,2,"operand"),(2,3,"return"),(3,4,"yield"),
                                                 (4,5,"return"),(5,2,"yield")])
        self.assertEqual([(a,n) for a,n,_ in routes(g,{1})],[("argument",1),("argument",2)])
        g.rev[3]=[(4,"argument")]
        self.assertEqual(len(list(routes(g,{1}))),1)

    def test_depth(self):
        for d in (24,25):
            g = toy("call "+"op "*(d-2)+"call result",[(1,2,"operand")]+
                    [(j,j+1,"use") for j in range(2,d)]+[(d,d+1,"return")])
            self.assertEqual(len(list(routes(g,{1}))),int(d==24))


if __name__=="__main__":
    unittest.main()
