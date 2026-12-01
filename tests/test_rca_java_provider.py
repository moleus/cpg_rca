import json
from shutil import which
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from eval.rca_registered_rpc import registrations


@unittest.skipUnless(which("gvpr"), "Graphviz is optional; the Java provider CI job installs it")
class JavaProviderTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.flow=self.root/"flow"/"opaque-004"
        self.cpg=self.root/"dot"/"opaque-004"
        self.flow.mkdir(parents=True)
        self.cpg.mkdir(parents=True)
        flow={"methods":{"sample.Boot.start:void()":{"nodes":[{
            "node_id":"1","kind":"assignment","code":"factory().addService(new Endpoint())",
            "call_node_ids":["2"],"callee_full_names":["<unresolvedNamespace>.addService:x"],
            "line":"10"}]}}}
        (self.flow/"start.flow.json").write_text(json.dumps(flow))
        self.dot = '''digraph {
          "0" [label="METHOD", FULL_NAME="sample.Boot.start:void()"];
          "1" [label="CALL", LINE_NUMBER="10"];
          "2" [label="CALL", NAME="addService", LINE_NUMBER="11"];
          "3" [label="CALL", METHOD_FULL_NAME="io.grpc.ServerBuilder.forPort:x"];
          "4" [label="BLOCK", TYPE_FULL_NAME="sample.Endpoint", ARGUMENT_INDEX="1"];
          "5" [label="TYPE_DECL", FULL_NAME="sample.Endpoint", IS_EXTERNAL="false",
               GENERIC_SIGNATURE="Lsample/StockGrpc$StockImplBase;"];
          "0" -> "1" [label="AST"];
          "1" -> "2" [label="AST"];
          "2" -> "3" [label="RECEIVER"];
          "2" -> "4" [label="ARGUMENT"];
        }'''

    def owners(self,code):
        (self.cpg/"export.dot").write_text(code)
        return registrations(self.root/"flow",self.root/"dot")

    def test_registered_contract_is_independent_of_directory_and_class_name(self):
        registration=self.owners(self.dot)["Stock"]["opaque-004"]
        self.assertEqual((registration["node_id"],registration["type_node_id"]),("2","5"))
        self.assertEqual(registrations(self.root/"flow"),{})
        self.flow.rename(self.flow.with_name("worker-z"))
        self.cpg.rename(self.cpg.with_name("worker-z"))
        renamed=registrations(self.root/"flow",self.root/"dot")
        self.assertEqual(renamed,{"Stock":{"worker-z":registration}})

    def test_abstain_without_independent_type_receiver_or_matching_method(self):
        for old,new in [("StockImplBase","WrongImplBase"),("io.grpc.ServerBuilder","example.Builder"),
                        ('ARGUMENT_INDEX="1"','ARGUMENT_INDEX="0"'),("sample.Boot.start","other.Boot.start"),
                        ("Lsample/StockGrpc$StockImplBase;","LWrapper<Lsample/StockGrpc$StockImplBase;>;")]:
            with self.subTest(change=new):
                self.assertEqual(self.owners(self.dot.replace(old,new)),{})
