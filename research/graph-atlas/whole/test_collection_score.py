import unittest
from collection_seal import score

class Controls(unittest.TestCase):
    def test_limit_is_report_wide(self):
        rows = [["",str(i),"","1",""]+["0"]*11 for i in range(1,13)]
        evidence = [dict(kind="same",writer=i) for i in range(1,10)]
        evidence += [evidence[0],dict(kind="different",writer=10)]
        got = {r["arm"]:r for r in score(rows,evidence)}
        self.assertEqual(got["same"]["promoted"],9)
        self.assertEqual(got["name"]["status"],"overflow")
        self.assertEqual(got["name"]["scores"],got["base"]["scores"])
        self.assertEqual(got["different"]["promoted"],1)
        self.assertEqual(got["base"]["tied"],12)
        self.assertEqual(got["same"]["tied"],3)
        rows[1][15]="2"
        with self.assertRaises(AssertionError):
            list(score(rows,evidence))

if __name__=="__main__":
    unittest.main()
