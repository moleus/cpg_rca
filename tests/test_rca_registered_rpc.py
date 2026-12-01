import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from eval.rca_artifact_rank import diagnose
from eval.rca_flow_projection import project
from eval.rca_registered_rpc import registrations, resolve


def node(key, code, calls, kind="call"):
    return {"node_id":key,"line":"7","kind":kind,"code":code,"callee_full_names":calls,
            "call_node_ids":[key],"internal_callee_full_names":[]}


def service(root, name, method, nodes, external=(), log=None):
    folder=root/name
    folder.mkdir()
    flow={"entrypoint_node_id":method,"entrypoint_full_name":method,"external_calls":external,
          "methods":{method:{"nodes":nodes,"edges":[{"source_id":a["node_id"],"target_id":b["node_id"]}
                                                  for a,b in zip(nodes,nodes[1:])]}}}
    (folder/"handler.flow.json").write_text(json.dumps(flow))
    templates=[{"call_node_id":log,"method_node_id":method,"raw_template":"failed to read stock <*>"}] if log else []
    (folder/"trie.json").write_text(json.dumps({"templates":templates}))
    return folder


class RegisteredRPCTests(unittest.TestCase):
    def test_graph_and_ranking_follow_registrar_in_opaque_directory(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            rpc="example.wire.StockLedgerClient.Read"
            service(root,"pod-blue","worker",[
                node("register","pb.RegisterStockLedgerServer(srv, handler)",["pb.RegisterStockLedgerServer"])])
            caller=service(root,"pod-yellow","entry",[
                node("request","client.Read()",[rpc]),node("warn","log.warn()",["log.warn"])],
                [{"caller_full_name":"entry","callee_full_name":rpc,"line":"3"}],"warn")
            owners=registrations(root)
            graph=project(root,registry=owners)
            after=[("pod-yellow","failed to read stock 99",5)]
            report=diagnose(graph,[],after,3)
            target=next(c for c in report["candidates"] if c["service"]=="pod-blue")
            witness=target["rpc_witnesses"][0]
            self.assertEqual((witness["provider_registration"]["node_id"],witness["rpc"],witness["call_id"]),
                             ("register",rpc,"warn"))
            self.assertIsNone(witness["in_saved_fsm"])
            for entry_id, expected in [("another",0),("entry",1)]:
                (caller/"handler.fsm.json").write_text(json.dumps({"entrypoint_node_id":entry_id,
                    "transitions":[{"log_call_node_id":"warn"}]}))
                graph=project(root,registry=owners,require_fsm=True)
                self.assertEqual(diagnose(graph,[],after,3)["rpc_candidates"],expected)
            self.assertEqual(diagnose(graph,after,after,3)["rpc_candidates"],0)
            incident=root/"input.json"
            incident.write_text(json.dumps({"before":[],"after":after}))
            cli=subprocess.check_output([sys.executable,"-m","eval.rca_artifact_rank",str(root),
                                         str(incident),"--require-fsm"])
            packet=json.loads(cli)
            self.assertEqual(packet["graph"]["caller_provider_pairs"],1)
            check=next(c for c in packet["candidates"] if c["service"]=="pod-blue")
            self.assertIs(check["rpc_witnesses"][0]["in_saved_fsm"],True)
            service(root,"pod-red","another",[
                node("copy","pb.RegisterStockLedgerServer(srv, x)",["pb.RegisterStockLedgerServer"])])
            self.assertIsNone(resolve(rpc,registrations(root)))

    def test_text_statement_and_untyped_external_are_not_registrations(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            service(root,"opaque","entry",[node("1","server.addService(p.Inventory.service, {})",["custom:addService"]),
                    node("2","pb.RegisterStockLedgerServer(srv, x)",["pb.RegisterStockLedgerServer"],"declaration")])
            self.assertEqual(registrations(root),{})
            self.assertIsNone(resolve("p.InventoryClient.Read.<ReturnType>.Get",{"Inventory":{"opaque":{}}}))
