"""Optional real unpacked Chromium extension → download → CLI, isolated and offline."""
import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import shutil
import threading
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "extension"
SAMPLE = "Decidí probar cerámica el jueves en el taller."

@contextmanager
def fixture():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            body = ("<!doctype html><meta charset=utf-8><title>Conversación sintética</title>"
                    "<p>Mensaje ajeno al fragmento.</p><textarea rows=3 readonly>"+SAMPLE+"</textarea>").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try: yield f"http://127.0.0.1:{server.server_port}"
        finally: server.shutdown(); thread.join()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native-menu",action="store_true",help="Prueba visible con un clic humano en el menú de Chrome.")
    parser.add_argument("--automated-native-menu",action="store_true", help="Activa el menú nativo en un display Linux aislado.")
    args = parser.parse_args()
    native = args.native_menu or args.automated_native_menu
    if args.automated_native_menu and os.environ.get("MIRROR_ISOLATED_DISPLAY") != "1":
        parser.error("Usá checks/run_native_linux.sh en un runner dedicado.")
    with tempfile.TemporaryDirectory() as folder, fixture() as site, sync_playwright() as p:
        tmp = Path(folder)
        extension = EXT
        if native:
            extension = tmp / "test-extension"
            shutil.copytree(EXT,extension)
            rules = [{"source":"claude","origin":site,"prefix":"/chat/","pattern":"http://127.0.0.1/chat/*"}]
            (extension/"sites.js").write_text("const mirrorSites = "+json.dumps(rules)+";")
        context = p.chromium.launch_persistent_context(str(tmp/"chrome"), headless=not native,
                    chromium_sandbox=True, ignore_default_args=["--disable-extensions"],
                    executable_path=os.environ.get("MIRROR_TEST_CHROME", p.chromium.executable_path),
                    args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}", "--disable-background-networking", "--force-renderer-accessibility"])
        try:
            worker = context.service_workers[0] if context.service_workers else context.wait_for_event("serviceworker")
            origin = worker.url.removesuffix("menu.js")
            transcript = context.new_page()
            transcript.goto(site+"/chat/demo-ocre")
            context.set_offline(True)
            transcript.locator("textarea").focus()
            transcript.keyboard.press("ControlOrMeta+a")
            if native:
                transcript.bring_to_front()
                with context.expect_page(timeout=120000) as opened:
                    if args.automated_native_menu:
                        subprocess.run(["/usr/bin/python3",str(ROOT/"checks/activate_native_menu.py")],check=True,timeout=25)
                    else:
                        print("Hacé clic derecho en el texto seleccionado y elegí Revisar selección en Mirror.",flush=True)
                page = opened.value
                page.wait_for_url(origin+"review.html*")
                page.wait_for_function("document.getElementById('body')?.value.length > 0")
            else:
                transcript.keyboard.press("ControlOrMeta+c")
                page = context.new_page()
                page.goto(origin+"review.html")
                page.select_option("#source","claude")
                page.fill("#thread","demo-ocre")
                page.locator("#body").focus()
                page.keyboard.press("ControlOrMeta+v")
            assert page.locator("#body").input_value() == SAMPLE
            page.fill("#when", "2026-05-04T12:00:00Z")
            assert not page.locator("form").evaluate("(f) => f.checkValidity()")
            page.check("#mine")
            page.fill("#when", "sin fecha")
            page.get_by_text("Guardar archivo local").click()
            assert "fecha" in page.locator("#status").inner_text()
            page.fill("#when", "2026-05-04T12:00:00Z")
            with page.expect_download() as pending:
                page.get_by_text("Guardar archivo local").click()
            selection = tmp / "fragment.json"
            pending.value.save_as(selection)
            item = json.loads(selection.read_bytes())
            assert item["source"] == "claude" and item["text"] == SAMPLE and item["own_words"]
        finally:
            context.close()
        env = {"MIRROR_DATA_DIR": str(tmp/"data"), "MIRROR_KEY_DIR": str(tmp/"keys"),
               "PYTHONDONTWRITEBYTECODE":"1"}
        def cli(*args, fail=False):
            proc = subprocess.run([sys.executable, str(ROOT/"mirror.py"), *map(str,args)], env=env,
                                  text=True, capture_output=True, timeout=20)
            if fail:
                assert proc.returncode != 0
                return
            assert proc.returncode == 0, proc.stderr
            return json.loads(proc.stdout)
        cli("init")
        cli("import","chatgpt",ROOT/"examples/synthetic/chatgpt.json","--consent")
        cli("import","selection",selection,"--consent",fail=True)
        cli("grant","claude")
        assert cli("import","selection",selection,"--consent")["added"] == 1
        assert cli("import","selection",selection,"--consent")["unchanged"] == 1
        cli("revoke","claude")
        cli("import","selection",selection,"--consent",fail=True)
        at = "2026-05-08T12:00:00Z"
        cli("schedule","--hours","24","--start",at)
        assert cli("tick","--at",at)["status"] == "generated"
        facts = cli("show")["insight"]["evidence"]
        assert [e["kind"] for e in facts] == ["history","selection"]
        print("OK · extensión cargada offline → JSON → permiso → importación → reflexión con dos evidencias → revocación verificada")

if __name__ == "__main__":
    main()
