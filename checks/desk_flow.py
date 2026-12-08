"""Real Lynx + local HTTP desk, installer, scheduler, disk and restart. Synthetic only."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import tempfile
import threading
import pexpect
import time
from urllib.parse import urlencode, urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[1]
GOAL = "Mi objetivo es aprender cerámica."
DECISION = "Decidí practicar cerámica el jueves en el taller."


def wait_for(get, predicate):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        value = get()
        if predicate(value):
            return value
        time.sleep(.2)
    raise AssertionError("No se alcanzó el estado esperado dentro del plazo.")


@contextmanager
def running_desk(env):
    proc = subprocess.Popen(["sh",str(ROOT/"start-mirror.command")], env=env,
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE, text=True, bufsize=1)
    try:
        deadline = time.monotonic()+150
        while time.monotonic() < deadline:
            with selectors.DefaultSelector() as poll:
                poll.register(proc.stdout,selectors.EVENT_READ)
                if not poll.select(timeout=max(.1,deadline-time.monotonic())): break
            line = proc.stdout.readline().strip()
            if line.startswith("http://127.0.0.1:"):
                yield line.removesuffix("home")
                return
            if proc.poll() is not None:
                break
        raise AssertionError("El instalador o el escritorio no llegó a iniciar.")
    finally:
        proc.terminate()
        proc.communicate(timeout=5)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--lynx",default="lynx")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        tmp=Path(temp)
        env={**os.environ,"MIRROR_DATA_DIR":str(tmp/"data"),"MIRROR_KEY_DIR":str(tmp/"keys"),
             "MIRROR_PROFILE":"browser-test","MIRROR_INTERVAL":"1",
             "MIRROR_VENV":os.environ.get("MIRROR_TEST_VENV",str(tmp/"runtime")),
             "PYTHONDONTWRITEBYTECODE":"1","NO_PROXY":"127.0.0.1,localhost","no_proxy":"127.0.0.1,localhost"}
        # The dedicated config keeps all browsing in the synthetic test environment.
        cfg=tmp/"lynx.cfg"
        cfg.write_text("CHARACTER_SET:utf-8\nACCEPT_ALL_COOKIES:FALSE\n")
        def browse(url,fields=None,source=False):
            assert urlsplit(url).scheme=="http" and urlsplit(url).hostname=="127.0.0.1"
            cmd=[args.lynx,"-cfg="+str(cfg),"-lss=/dev/null","-nolist","-width=200",
                 "-source" if source else "-dump"]
            if fields is not None: cmd.append("-post_data")
            r=subprocess.run(cmd+[url],input=urlencode(fields)+"\n" if fields is not None else None,
                             env=env,text=True,capture_output=True,timeout=15)
            if r.returncode and "Operación rechazada" not in r.stdout:
                raise AssertionError("Lynx no pudo abrir la página de prueba. "+r.stderr.strip().split("\n")[0][:130])
            return r.stdout
        def cli(*args,profile="browser-test"):
            r=subprocess.run([str(Path(env["MIRROR_VENV"])/"bin/python"),str(ROOT/"mirror.py"),
                              "--profile",profile,*args],env=env,check=True,text=True,capture_output=True)
            return json.loads(r.stdout)
        class Fixture(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                b=("<html><meta charset=utf-8><title>Conversación sintética</title><p>Mensaje de muestra.</p><p>"+DECISION+"</p></html>").encode()
                self.send_response(200)
                self.send_header("Content-Type","text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b)
        with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as fixture:
            thread=threading.Thread(target=fixture.serve_forever,daemon=True)
            thread.start()
            try:
                rendered=browse(f"http://127.0.0.1:{fixture.server_port}/synthetic")
                selected=next(line.strip() for line in rendered.splitlines() if DECISION in line)
                assert selected==DECISION
            finally:
                fixture.shutdown()
                thread.join()
        def post(url,page,action,**fields):
            rendered=browse(url+page,source=True)
            assert f'value="{action}"' in rendered
            csrf=re.search(r'name="csrf" value="([\w-]+)"',rendered).group(1)
            return browse(url+"apply",dict(fields,action=action,csrf=csrf))
        @contextmanager
        def interactive(uri):
            command=["-cfg="+str(cfg),"-lss=/dev/null","-display_charset=utf-8",uri]
            child=pexpect.spawn(args.lynx,command,env={**env,"TERM":"xterm"},
                                encoding="utf-8",dimensions=(55,160),timeout=8)
            child.delaybeforesend=.025
            try:
                child.expect("NORMAL LINK")
                yield child
            finally:
                child.close(force=True)

        def activate(uri,label,done):
            dump=subprocess.check_output([args.lynx,"-cfg="+str(cfg),"-lss=/dev/null","-number_fields",
                                          "-width=200","-nolist","-dump",uri],env=env,text=True)
            link=re.search(r"\(\[(\d+)\]BUTTON\) "+re.escape(label)+r"(?:\s*$)",dump,re.M)
            assert link, label
            with interactive(uri) as browser:
                for _ in range(int(link[1])-1):
                    browser.send("\t")
                browser.send("\r")
                wait_for(done,bool)

        now=datetime.now(timezone.utc)
        # First-run path. No export, folder or standing capture grant.
        fast = {**env,"MIRROR_PROFILE":"paste-test"}
        with running_desk(fast) as uri:
            assert "Pegar un fragmento" in browse(uri+"home")
            with interactive(uri+"home") as browser:
                for _ in range(4): browser.send("\t")
                browser.send(GOAL)
                browser.send("\t")  # source defaults to personal
                browser.send("\t")
                browser.send((now-timedelta(days=4)).isoformat())
                browser.send("\t")
                browser.expect("Checkbox Field")
                browser.send("\r")
                browser.send("\t")
                browser.send("\r")
                wait_for(lambda:cli("status",profile="paste-test")["count"],lambda n:n==1)
            fields={"source":"claude","text":selected,"at":(now-timedelta(days=1)).isoformat()}
            assert "Operación rechazada" in post(uri,"home","paste",**fields)
            post(uri,"home","paste",**fields,consent="yes")
            post(uri,"home","paste",**fields,consent="yes")
            meta=cli("status",profile="paste-test")
            assert meta["count"]==2 and not meta["grants"] and not meta["inboxes"]
            post(uri,"home","schedule",hours="24")
            wait_for(lambda:browse(uri+"home"),lambda s:"Hipótesis" in s)
            for f in cli("show",profile="paste-test")["insight"]["evidence"]:
                assert f["kind"]=="paste" and f["excerpt"] in browse(uri+"event?id="+f["id"])
            print("OK · desde la primera pantalla: dos textos confirmados, cero permisos permanentes, agenda y citas verificadas",flush=True)
        with running_desk(env) as uri:
            assert "Agenda pausada" in browse(uri+"home")
            assert cli("status")["inboxes"]==[]
            for kind in ("chatgpt","claude"):
                activate(uri+"intake","Habilitar bandeja "+kind,lambda:kind in cli("status")["inboxes"])
                target=tmp/"data"/("browser-test.inbox."+kind)
                data=json.loads((ROOT/"examples/synthetic"/(kind+".json")).read_bytes())
                if kind=="chatgpt":
                    msg=data[0]["mapping"]["goal"]["message"]
                    msg["content"]["parts"]=[GOAL]
                    msg["create_time"]=(now-timedelta(days=4)).timestamp()
                else:
                    data[0]["chat_messages"]=data[0]["chat_messages"][:1]
                with zipfile.ZipFile(target/"pack.part","w") as z:
                    z.writestr("conversations.json",json.dumps(data))
                (target/"pack.part").rename(target/"pack.zip")
            wait_for(lambda: cli("status"),lambda s:s["count"]==2)
            print("OK · dos bandejas opt-in, dos ZIP sintéticos incorporados por el worker",flush=True)
            fields={"source":"claude","thread":"fixture-thread","text":selected,"at":(now-timedelta(days=1)).isoformat(),"consent":"yes"}
            assert "Operación rechazada" in post(uri,"capture?source=claude","capture",**fields)
            post(uri,"intake","grant",source="claude")
            with interactive(uri+"capture?source=claude") as browser:
                for _ in range(4): browser.send("\t")
                for value in (fields["thread"],fields["at"],selected):
                    browser.send(value)
                    browser.send("\t")
                browser.expect("Checkbox Field")
                browser.send("\r")
                browser.send("\t")
                browser.send("\r")
                wait_for(lambda:cli("status")["count"],lambda n:n==3)
            post(uri,"capture?source=claude","capture",**fields)
            assert cli("status")["count"]==3
            post(uri,"intake","revoke",source="claude")
            assert "Operación rechazada" in post(uri,"capture?source=claude","capture",**fields)
            print("OK · selección visible, consentimiento, repetición y revocación por HTTP en Lynx",flush=True)
            activate(uri+"home","Programar y hacer la primera pasada",lambda:cli("status")["schedule"])
            screen=wait_for(lambda:browse(uri+"home"),lambda s:"Hipótesis" in s)
            for word in ("Observación","Otra explicación","Paso para probar","Origen","Reflexión generada"):
                assert word in screen, word
            facts=cli("show")["insight"]["evidence"]
            assert [f["kind"] for f in facts]==["history","selection"]
            original=browse(uri+"event?id="+facts[-1]["id"])
            assert "fixture-thread" in original and DECISION in original
            last=cli("status")["schedule"]["last"]
            assert cli("status")["last_run"]["at"] == last
            first=cli("show")
            print("OK · reflexión visible con dos hechos, incertidumbre, acción y procedencia",flush=True)
        with running_desk(env) as uri:
            assert "Hipótesis" in browse(uri+"home") and cli("show")==first
            assert cli("status")["schedule"]["last"]==last
            assert cli("scan").get("unchanged")==2
            cli("init",profile="other")
            assert cli("status",profile="other")["count"]==0
            post(uri,"intake","inbox-off",kind="chatgpt")
            post(uri,"goals","goal",text="Practicar un poco de dibujo.")
            saved=next(r for r in cli("list") if r["kind"]=="goal")
            post(uri,"goals","goal",id=saved["id"],revision="1",text="Practicar dibujo los viernes.")
            assert "Practicar dibujo los viernes" in browse(uri+"goals")
            detail="event?id="+saved["id"]
            assert "Revisión 1" in browse(uri+detail)
            post(uri,detail,"delete",id=saved["id"],consent="yes")
            assert len(cli("list"))==3
            post(uri,"event?id="+facts[-1]["id"],"delete",id=facts[-1]["id"],consent="yes")
            assert cli("show")["insight"] is None and cli("status")["count"]==2
            post(uri,"home","pause")
            assert "Última corrida" in browse(uri+"home") and cli("status")["last_run"]["at"]==last
            print("OK · reinicio, próxima corrida, aislamiento, edición trazable y borrado",flush=True)
        private_bytes=(tmp/"data"/"browser-test.vault").read_bytes()
        assert DECISION.encode() not in private_bytes
        assert "fixture-thread" not in json.dumps(cli("status"))
        print("OK · flujo local sin cuenta completado en navegador de texto Lynx",flush=True)

if __name__=="__main__":
    main()
