import os
import unittest
from unittest.mock import patch

from whole.line_rules import compiler


class Shared(unittest.TestCase):
    def test_numeric(self):
        code=b"""class Toy {
          enum T { INT, SHORT, LONG, DOUBLE }
          Object a(T t,String s){if(t==T.SHORT||t==T.INT||t==T.LONG)return Long.parseLong(s);return null;}
          Object b(T t,String s){Object x=null; switch(t){case LONG:case INT:x=Integer.parseInt(s);break; default:break;}return x;}
          Object c(T t,String s){if(t==T.LONG||t==T.DOUBLE)return Long.parseLong(s);return null;}
          Object d(T t,String s){if(s!=null)if(T.INT.equals(t)||T.LONG.equals(t))return Long.parseLong(s);return null;}
          long e(T t,String s){if(t==T.INT||t==T.LONG)return Long.parseLong(s);return 0;}
          Object f(T t,T u,String s){if(t==T.INT||u==T.LONG)return Long.parseLong(s);return null;}
          Object g(T t,String s){if(t==T.INT)if(t==T.INT||t==T.LONG)return Long.parseLong(s);return null;}
          Object h(T t,String s){switch(t){case INT,LONG:return Long.parseLong(s);default:return null;}}
          Object i(T t,String s){if(t==T.INT||t==T.LONG||s==null)return Long.parseLong(s);return null;}
          Object j(T t,String s){if(t==T.SHORT||t==T.DOUBLE)return Double.parseDouble(s);return null;}
        }"""
        with patch.dict(os.environ,LINE_CLASSES=os.environ["SHARED_CLASSES"]):
            for pair,hits,reverse in [("Long:Integer",[3,6,10],[4]),("Integer:Long",[4],[3,6,10]),
                                      ("Double:Short",[12],[]),("Double:Byte",[],[])]:
                marks,stats,_=compiler(([],[pair]),{"Toy.java":code},lambda _:True)
                self.assertEqual(stats["syntax"]+stats["attribution"],0)
                for kind,expected in [("numeric",hits),("swapped",reverse)]:
                    self.assertEqual(sorted(m["line"] for m in marks if m["kind"]==kind),expected)
