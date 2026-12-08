"""New v0.4 regressions. All HTTP endpoints in tests are loopback fixtures."""
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit
import zipfile

from formats import MirrorError
from goals import save_goal
from inbox import configure_inbox, scan
from provider_contract import ENDPOINT, authorize, reflection_question
from vault import Vault

ROOT=Path(__file__).resolve().parent
FIX=ROOT/"examples/synthetic"


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,{"MIRROR_DATA_DIR":str(self.root/"data"),"MIRROR_KEY_DIR":str(self.root/"keys")})
        env.start()
        self.addCleanup(env.stop)
        self.v=Vault("demo")
        self.v.init()

    def test_inbox_replacement_revoke_and_isolation(self):
        path=Path(configure_inbox(self.v,"chatgpt",True)["directory"])
        (path/"conversation.json").write_bytes((FIX/"chatgpt.json").read_bytes())
        other=Vault("other")
        other.init()
        self.assertEqual(scan(other),{})
        self.assertEqual(scan(self.v),{"imported":1})
        self.assertEqual(scan(self.v),{"unchanged":1})
        path.rename(self.root/"original")
        path.mkdir(mode=0o700)
        (path/"copy.json").write_bytes((FIX/"chatgpt.json").read_bytes())
        self.assertEqual(scan(self.v),{"folder_unavailable":1})
        configure_inbox(self.v,"chatgpt",False)
        self.assertEqual(scan(self.v),{})
        with other.transaction() as state:
            self.assertEqual(state["events"],{})

    def test_partial_malformed_recovery_and_no_content_in_status(self):
        path=Path(configure_inbox(self.v,"claude",True)["directory"])
        (path/"ignore.part").write_text("unconfirmed")
        original=self.root/"outside.json"
        original.write_bytes((FIX/"claude.json").read_bytes())
        (path/"link.json").symlink_to(original)
        os.link(original,path/"hard.json")
        bad=path/"private-title.json"
        conversation=json.loads(original.read_text())[0]
        bad.write_text(json.dumps([conversation,{"private":"PRIVATE_CONTEXT_VALUE"}]))
        self.assertEqual(scan(self.v),{"rejected":1})
        self.assertEqual(scan(self.v),{"unchanged":1})
        with self.v.transaction() as state:
            self.assertEqual(state["events"],{})
            self.assertNotIn("PRIVATE_CONTEXT",json.dumps(state))
            self.assertNotIn("private-title",json.dumps(state))
            self.assertIn(state["recent_imports"][-1]["status"],("schema_unknown","check_format_permission_or_incomplete_copy"))
        bad.write_bytes(original.read_bytes())
        self.assertEqual(scan(self.v),{"imported":1})
        with self.v.transaction() as state:
            self.assertEqual(len(state["events"]),2)

    def test_new_context_keeps_usable_insight_until_evidence_changes(self):
        from types import SimpleNamespace
        from datetime import datetime, timezone
        from intake import ingest
        from mirror import tick
        for kind in ("chatgpt","claude"):
            ingest(self.v,SimpleNamespace(cmd="import",kind=kind,file=FIX/(kind+".json")))
        now=datetime(2026,5,8,tzinfo=timezone.utc)
        with self.v.transaction(write=True) as state:
            state["schedule"]={"hours":24,"next":now.isoformat()}
        self.assertEqual(tick(self.v,now)["status"],"generated")
        ingest(self.v,SimpleNamespace(cmd="import",kind="claude-memory",file=FIX/"claude-memory.txt"))
        with self.v.transaction() as state:
            self.assertIsNotNone(state["insight"])
        data=json.loads((FIX/"chatgpt.json").read_bytes())
        data[0]["mapping"]["goal"]["message"]["content"]["parts"]=["Quiero practicar dibujo."]
        changed=self.root/"changed.json"
        changed.write_text(json.dumps(data))
        ingest(self.v,SimpleNamespace(cmd="import",kind="chatgpt",file=changed))
        with self.v.transaction() as state:
            self.assertIsNone(state["insight"])

    def test_goal_revisions_and_stale_edit(self):
        with self.v.transaction(write=True) as state:
            key=save_goal(state,"Aprender un poco de dibujo.")
            save_goal(state,"Reservar tiempo para dibujo.",key,1)
        with self.assertRaises(MirrorError),self.v.transaction(write=True) as state:
            save_goal(state,"Versión atrasada del dibujo.",key,1)
        with self.v.transaction() as state:
            row=state["events"][key]
            self.assertEqual(row["revision"],2)
            self.assertEqual(row["previous"][0]["text"],"Aprender un poco de dibujo.")
            self.assertEqual(row["source"],"mirror")

    def test_upload_through_loopback_and_scope_guards(self):
        p=subprocess.Popen([sys.executable,str(ROOT/"mirror.py"),"--profile","demo","desk"],
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        self.addCleanup(lambda:(p.terminate(),p.communicate(timeout=5)))
        url=urlsplit(p.stdout.readline().strip())
        prefix=url.path.removesuffix("home")
        def request(method,path,body=None,headers=None):
            conn=http.client.HTTPConnection("127.0.0.1",url.port,timeout=5)
            try:
                conn.request(method,path,body,headers or {})
                response=conn.getresponse()
                return response.status,response.read().decode()
            finally: conn.close()
        self.assertEqual(request("GET","/home")[0],403)
        self.assertEqual(request("GET",prefix+"home",headers={"Host":"invalid.example"})[0],403)
        _,page=request("GET",prefix+"intake")
        csrf=re.search('name="csrf" value="([\\w-]+)"',page)[1]
        for token,origin in [("bad",None),(csrf,"https://example.invalid")]:
            params=urlencode({"csrf":token,"action":"grant","source":"claude"})
            headers={"Content-Type":"application/x-www-form-urlencoded"}
            if origin: headers["Origin"]=origin
            self.assertEqual(request("POST",prefix+"apply",params,headers)[0],403)
        with self.v.transaction() as state:
            self.assertEqual(state["grants"],[])
        def upload(kind,data,name):
            pieces=[]
            for field,value in dict(csrf=csrf,action="upload",consent="yes",kind=kind).items():
                pieces.append(f'--test\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}\r\n'.encode())
            pieces.extend([f'--test\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(),data,b"\r\n--test--\r\n"])
            return request("POST",prefix+"apply",b"".join(pieces),{"Content-Type":"multipart/form-data; boundary=test"})[0]
        for kind in ("chatgpt","claude"):
            with io.BytesIO() as file:
                with zipfile.ZipFile(file,"w") as archive: archive.writestr("conversations.json",(FIX/(kind+".json")).read_bytes())
                self.assertEqual(upload(kind,file.getvalue(),"fixture.zip"),303)
        self.assertEqual(upload("claude-memory","Resumen sintético.".encode(),"memory.txt"),303)
        self.assertEqual(upload("chatgpt",b"{private contents","private name.json"),400)
        with self.v.transaction() as state:
            self.assertEqual(len(state["events"]),4)
            self.assertNotIn("private",json.dumps(state["recent_imports"]))

    def test_provider_contract_over_test_http(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from intake import ingest
        from mirror import tick
        for kind in ("chatgpt","claude"):
            ingest(self.v,SimpleNamespace(cmd="import",kind=kind,file=FIX/(kind+".json")))
        now=datetime(2026,5,8,tzinfo=timezone.utc)
        with self.v.transaction(write=True) as state:
            state["schedule"]={"hours":24,"next":now.isoformat()}
        tick(self.v,now)
        with self.v.transaction() as state:
            facts=state["insight"]["evidence"]
            ids=[f["id"] for f in facts]
        requests=[]
        mutations=[]
        class Double(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                citations=json.loads(requests[-1]["messages"][1]["content"])
                item={"key":"connection","citations":citations}
                if mutations: mutations.pop()(item)
                reply={"choices":[{"finish_reason":"stop","message":{"content":json.dumps(item)}}]}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())
            def log_message(self,*args): pass
        with HTTPServer(("127.0.0.1",0),Double) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            def transport(destination,body,timeout):
                self.assertEqual(destination,ENDPOINT)
                conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=timeout)
                try:
                    conn.request("POST","/v1/chat/completions",json.dumps(body),{"Content-Type":"application/json"})
                    return json.loads(conn.getresponse().read())
                finally: conn.close()
            def permit():
                return authorize(self.v,ids,consent=True)
            def ask(token,send=transport):
                return reflection_question(self.v,token,model="synthetic-model",transport=send)
            try:
                with self.assertRaises(MirrorError): authorize(self.v,ids,consent=False)
                with self.assertRaises(MirrorError): authorize(self.v,ids[::-1],consent=True)
                cancelled=permit()
                cancelled.revoke()
                with self.assertRaises(MirrorError): ask(cancelled)
                self.assertEqual(requests,[])
                active=permit()
                self.assertEqual(ask(active)["evidence_ids"],ids)
                with self.assertRaises(MirrorError): ask(active)
                self.assertFalse(requests[0]["store"])
                for f in facts:
                    self.assertNotIn(f["id"],json.dumps(requests))
                    self.assertNotIn(f["thread"],json.dumps(requests))
                self.assertEqual(json.loads(requests[0]["messages"][1]["content"]),
                                 [{"ref":"E"+str(i),"quote":f["excerpt"]} for i,f in enumerate(facts,1)])
                for bad in (lambda r:r["citations"].pop(),lambda r:r["citations"].reverse(),
                            lambda r:r["citations"][0].update(ref="E9"),
                            lambda r:r["citations"][1].update(quote="Cita inventada"),
                            lambda r:r.update(question="Hecho inventado")):
                    mutations.append(bad)
                    self.assertIsNone(ask(permit()))
                for malformed in (None, {}, {"choices":[None]}, {"choices":[{"finish_reason":"stop","message":None}]},
                                  {"choices":[{"finish_reason":"length","message":{"content":"{}"}}]}):
                    self.assertIsNone(ask(permit(),lambda *a,**kw:malformed))
                def offline(*a,**kw): raise TimeoutError()
                self.assertIsNone(ask(permit(),offline))
                pending=permit()
                def revoke_in_flight(*a,**kw):
                    pending.revoke()
                    return transport(*a,**kw)
                self.assertIsNone(ask(pending,revoke_in_flight))
                pending=permit()
                before=len(requests)
                with self.v.transaction(write=True) as state:
                    self.assertEqual(state["insight"]["evidence"],facts)
                    self.assertNotIn("citations",json.dumps(state))
                    state["events"][ids[0]]["text"]="Texto cambiado."
                with self.assertRaises(MirrorError): ask(pending)
                self.assertEqual(len(requests),before)
            finally: server.shutdown();t.join()

if __name__=="__main__":
    unittest.main()
