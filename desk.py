"""A loopback-only, server-rendered personal desk; no account, JS or external assets."""
import collections
import hmac
import html
import io
import secrets
import threading
from datetime import datetime, timezone
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from formats import ImportProblem, issue_code, MirrorError, PROVIDERS, digest, event, instant, require, selection
from goals import save_goal
from inbox import INPUT_ERRORS, KINDS, configure_inbox, folder, scan
from intake import apply_import, merge_rows, record

CSS = """html{font:17px/1.55 system-ui;color:#25352c;background:#fbfbf7}body{max-width:48rem;margin:2rem auto;padding:0 1rem}
nav{display:flex;gap:1.3rem;flex-wrap:wrap;border-bottom:1px solid #bbc9bd;padding-bottom:.7rem}
a{color:#145336}h1,h2{line-height:1.2}h2{margin-top:1.7rem}p,blockquote,code{overflow-wrap:anywhere}
form{margin:.8rem 0}label{display:block;margin:.4rem 0}textarea,input,select,button{font:inherit;max-width:100%;box-sizing:border-box}
textarea{width:100%}button{padding:.3rem .65rem;cursor:pointer}li{margin:.45rem 0}small{color:#44564a}blockquote{border-left:3px solid #839d87;padding-left:1rem;margin-left:0}"""
LABELS = {**ImportProblem.messages, "generated":"Reflexión generada", "abstained":"Sin evidencia suficiente", "unchanged":"Evidencia sin cambios",
          "imported":"Importado", "folder_unavailable":"Bandeja inaccesible",
          "check_format_permission_or_incomplete_copy":"Revisá formato, permisos o copia incompleta",
          "error":"Revisá el perfil y reintentá"}


def esc(x):
    return html.escape(str(x), quote=True)


def hidden(name, value):
    return f'<input type="hidden" name="{esc(name)}" value="{esc(value)}">'


def field(label, name, limit=512, value="", required=True):
    req = " required" if required else ""
    return f'<label>{esc(label)} <input name="{esc(name)}" maxlength="{limit}" value="{esc(value)}"{req}></label>'


def choose(name, choices):
    return f'<select name="{name}">' + "".join(f'<option>{esc(k)}</option>' for k in choices) + '</select>'


class View:
    def __init__(self, vault, csrf):
        self.vault = vault
        self.csrf = csrf

    def form(self, action, contents, label, multipart=False):
        enc = ' enctype="multipart/form-data"' if multipart else ''
        return ('<form method="post" action="apply"' + enc + '>' + hidden("csrf",self.csrf) +
                hidden("action",action) + contents + '<button type="submit">' + esc(label) + '</button></form>')

    def page(self, title, body):
        return ('<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                '<title>' + esc(title) + ' · Mirror</title><style>'+CSS+'</style><main><nav>'
                '<a href="home">Reflexión</a><a href="intake">Entrada</a><a href="goals">Objetivos</a>'
                '<a href="events">Evidencia</a></nav><h1>'+esc(title)+'</h1>'+body+'</main></html>')

    def paste_form(self):
        fields = ('<label>Mis palabras <textarea rows="1" name="text" maxlength="16000" required></textarea></label>'
                  '<label>Origen declarado '+choose("source",("personal",*PROVIDERS))+'</label>'+
                  field("Fecha original con zona (opcional)","at",64,required=False)+
                  '<label><input type="checkbox" name="consent" value="yes" required> Son mis palabras y autorizo guardar sólo este fragmento.</label>')
        return "<h2>Pegar un fragmento</h2>"+self.form("paste",fields,"Guardar sólo este fragmento")

    def home(self, state):
        out = ""
        result = state["insight"]
        if result:
            for key, title in [("observation","Observación"),("hypothesis","Hipótesis"),("alternative","Otra explicación"),("next_step","Paso para probar")]:
                out += f"<h2>{title}</h2><p>{esc(result[key])}</p>"
            out += "<h2>Origen</h2><ul>" + "".join(
                f'<li><a href="event?id={esc(f["id"])}">{esc(f["source"])} · {esc(f["message"])}</a> · {esc(f["at"][:10])}</li>'
                for f in result["evidence"])+"</ul>"
        else:
            out = "<p>Todavía no hay una reflexión vigente.</p>"
        cfg = state["schedule"]
        out += "<h2>Agenda</h2>"
        last = state.get("last_run") or ({"at": cfg["last"], "status": cfg["status"]} if cfg and cfg.get("last") else None)
        if last:
            out += f'<p>Última corrida: {esc(last["at"])} · {esc(LABELS.get(last["status"], ""))}</p>'
        if cfg:
            out += f'<p>Próxima corrida: {esc(cfg["next"])} · cada {cfg["hours"]} h.</p>'
            out += self.form("pause","","Pausar agenda")
        else:
            out += "<p>Agenda pausada.</p>"
        out += self.form("schedule",'<label>Intervalo en horas <input type="number" min="1" max="8760" name="hours" value="168" required></label>',
                         "Programar y hacer la primera pasada")
        return self.page("Mi reflexión", (out+self.paste_form()) if state["events"] else (self.paste_form()+out))

    def intake(self, state):
        active = state.get("inboxes", {})
        body = "<h2>Bandejas automáticas</h2><p>Al habilitar una bandeja, autorizás importar los archivos compatibles que ya contiene y los que dejes allí mientras Mirror esté abierto.</p>"
        for kind in KINDS:
            if kind in active:
                body += f'<p><strong>{kind}</strong> · <code>{esc(folder(self.vault,kind))}</code></p>'
                body += self.form("inbox-off",hidden("kind",kind),"Desactivar bandeja "+kind)
            else:
                body += self.form("inbox-on",hidden("kind",kind),"Habilitar bandeja "+kind)
        body += self.form("scan","","Revisar bandejas y reintentar errores")
        body += "<h2>Importar un archivo</h2>" + self.form("upload",'<label>Origen '+choose("kind",KINDS)+'</label>'
            '<label>Archivo <input type="file" name="file" required></label>'
            '<label><input type="checkbox" name="consent" value="yes" required> Autorizo importar este archivo en mi perfil.</label>',
            "Importar archivo",True)
        body += "<h2>Fragmento elegido</h2>"
        for source in PROVIDERS:
            enabled = source in state["grants"]
            body += self.form("revoke" if enabled else "grant",hidden("source",source),
                              ("Revocar captura de " if enabled else "Habilitar captura de ")+source)
            body += f'<a href="capture?source={source}">Preparar fragmento de {source}</a>'
        body += "<h2>Importaciones recientes</h2><ul>"
        for entry in reversed(state.get("recent_imports", [])):
            c = entry["counts"]
            body += (f'<li>{esc(entry["at"])} · {esc(entry["kind"])} · {esc(LABELS.get(entry["status"], entry["status"]))}'
                     + (f' · altas {c.get("added",0)}, cambios {c.get("updated",0)}, iguales {c.get("unchanged",0)}' if c else "")+"</li>")
            details = c.get("skipped",{})
            labels = {"hidden_or_directed":"mensajes ocultos o dirigidos a herramientas", "standalone_part":"partes sueltas (se conservaron los mensajes ausentes)", "attachment_entries":"referencias a adjuntos", "nontext_blocks":"bloques sin texto",
                      "archive_members_ignored":"archivos fuera del historial", "inactive_nodes":"nodos de otras ramas",
                      "other_messages":"otros mensajes", "previously_deleted":"registros ya borrados"}
            summary = [f"{labels[k]}: {details[k]}" for k in labels if details.get(k)]
            if summary:
                body += "<li>Detalle de importación · "+esc(", ".join(summary))+"</li>"
        return self.page("Entrada de contexto",body+"</ul>")

    def capture(self, state, source):
        require(source in PROVIDERS,"Origen desconocido.")
        body = f"<p>Origen elegido: {esc(source)}.</p>"
        if source not in state["grants"]:
            body += '<p>Antes de guardar, habilitá este origen en <a href="intake">Entrada</a>.</p>'
        body += self.form("capture",hidden("source",source)+field("Conversación","thread")+
            field("Fecha original con zona (opcional)","at",64,required=False)+
            '<label>Texto elegido <textarea name="text" maxlength="16000" required></textarea></label>'
            '<label><input type="checkbox" name="consent" value="yes" required> Son mis palabras y autorizo guardarlas.</label>',"Guardar fragmento")
        return self.page("Guardar un fragmento",body)

    def goals(self,state):
        out = self.form("goal",'<label>Nuevo objetivo <textarea name="text" minlength="8" maxlength="300" required></textarea></label>',"Guardar objetivo")
        for row in state["events"].values():
            if row["kind"] == "goal":
                out += f'<h2>Objetivo · revisión {row["revision"]}</h2><p>{esc(row["text"])}</p>'
                out += self.form("goal",hidden("id",row["id"])+hidden("revision",row["revision"])+
                    '<label>Editar objetivo <textarea name="text" maxlength="300" required>'+esc(row["text"])+'</textarea></label>',"Guardar revisión")
                out += f'<a href="event?id={row["id"]}">Ver origen, revisiones o borrar</a>'
        return self.page("Mis objetivos",out)

    def render(self, route, args):
        with self.vault.transaction() as state:
            if route == "home":
                return self.home(state)
            if route == "intake":
                return self.intake(state)
            if route == "capture":
                return self.capture(state,args.get("source",[""])[0])
            if route == "goals":
                return self.goals(state)
            if route == "events":
                page = max(0, int(args.get("page",["0"])[0]))
                rows = sorted(state["events"].values(), key=lambda r:(r["at"] or "",r["id"]), reverse=True)
                out = f"<p>{len(rows)} registros en este perfil.</p><ul>"
                for row in rows[page*25:page*25+25]:
                    out += f'<li><a href="event?id={row["id"]}">{esc(row["source"])} · {esc(row["message"])}</a> · {esc(row["kind"])}</li>'
                out += "</ul>"
                if page: out += f'<a href="events?page={page-1}">Anterior</a> '
                if len(rows) > (page+1)*25: out += f'<a href="events?page={page+1}">Siguiente</a>'
                return self.page("Evidencia guardada",out)
            require(route=="event","Página desconocida.")
            row = state["events"].get(args.get("id",[""])[0])
            require(row is not None,"Registro inexistente.")
            body = "".join(f"<p>{esc(k)} · {esc(row[k])}</p>" for k in ("source","kind","thread","message","at","id"))
            body += "<blockquote>"+esc(row["text"])+"</blockquote>"
            for rev in row.get("previous",[]):
                body += f'<p>Revisión {rev["revision"]} · {esc(rev["at"])} · {esc(rev["text"])}</p>'
            return self.page("Origen del registro",body + self.form("delete",hidden("id",row["id"])+
                '<label><input type="checkbox" name="consent" value="yes" required> Confirmo el borrado y el retiro de la reflexión.</label>',"Borrar registro"))


def apply(v, data, uploaded):
    action = data["action"]
    if action in ("inbox-on","inbox-off"):
        configure_inbox(v,data["kind"],action=="inbox-on")
    elif action == "scan":
        scan(v,retry=True)
    elif action == "upload":
        require(data.get("consent")=="yes" and uploaded and data["kind"] in KINDS,"Elegí y autorizá un archivo.")
        name, raw = uploaded
        with v.transaction(write=True) as state:
            apply_import(state,SimpleNamespace(cmd="import",kind=data["kind"],file=io.BytesIO(raw),filename=name))
    else:
        with v.transaction(write=True) as state:
            if action in ("grant","revoke"):
                source = data["source"]
                require(source in PROVIDERS,"Origen inválido.")
                grants = set(state["grants"])
                (grants.add if action=="grant" else grants.discard)(source)
                state["grants"] = sorted(grants)
            elif action == "paste":
                text = data.get("text","").strip()
                source = data.get("source")
                require(data.get("consent")=="yes" and source in ("personal",*PROVIDERS) and 0 < len(text) <= 16000,
                        "Revisá el texto, el origen y la autorización.")
                at = instant(data.get("at") or None)
                row = event(source,"paste","manual",digest([text,at]),"user",at,text)
                counts = merge_rows(state,[row],collections.Counter(),set())
                record(state,"paste","imported",counts)
                return "event?id="+row["id"] if row["id"] in state["events"] else "events"
            elif action == "capture":
                row = selection({"schema":"mirror.selection.v1","source":data["source"],"thread":data["thread"],
                                 "at":data.get("at") or None,"text":data["text"],"own_words":data.get("consent")=="yes"})
                counts = merge_rows(state,[row],collections.Counter(),set())
                record(state,"selection","imported",counts)
            elif action == "goal":
                save_goal(state,data["text"],data.get("id",""),int(data.get("revision",0)))
                return "goals"
            elif action == "delete":
                key = data["id"]
                require(data.get("consent") == "yes" and key in state["events"],"Confirmá el registro que querés borrar.")
                del state["events"][key]
                state.setdefault("deleted",[]).append(key)
                state["insight"] = None
                return "events"
            elif action == "schedule":
                hours = int(data["hours"])
                require(1 <= hours <= 8760,"Intervalo inválido.")
                state["schedule"]={"hours":hours,"next":datetime.now(timezone.utc).isoformat()}
                return "home"
            elif action == "pause":
                state["schedule"]=None
                return "home"
            else:
                raise MirrorError("Acción desconocida.")
    return "intake"


def parse_form(raw, content_type):
    if content_type.startswith("application/x-www-form-urlencoded"):
        data=parse_qs(raw.decode(),keep_blank_values=True,max_num_fields=15)
        require(all(len(v)==1 for v in data.values()),"Campos duplicados.")
        return {k:v[0] for k,v in data.items()},None
    require(content_type.startswith("multipart/form-data;"),"Tipo de formulario inválido.")
    message=BytesParser(policy=policy.default).parsebytes(("Content-Type: "+content_type+"\r\n\r\n").encode()+raw)
    data, upload = {}, None
    for part in message.iter_parts():
        name=part.get_param("name",header="content-disposition")
        body=part.get_payload(decode=True)
        require(isinstance(body,bytes) and name not in data,"Campo inválido.")
        if name=="file":
            require(upload is None and isinstance(part.get_filename(),str),"Archivo inválido.")
            upload=(part.get_filename(),body)
        else:
            require(name in ("csrf","action","consent","kind") and len(body)<=256,"Campo inválido.")
            data[name]=body.decode()
    return data,upload


def serve(vault, interval):
    from mirror import cycle
    csrf=secrets.token_urlsafe(32)
    prefix="/"+secrets.token_urlsafe(32)+"/"
    view=View(vault,csrf)
    vault_status = vault.file.exists() or vault.key.exists()
    if not vault_status: vault.init()
    with vault.transaction(): pass

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass

        def respond(self,code,body="",location=None):
            raw=body.encode()
            self.send_response(code)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","same-origin")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            if location: self.send_header("Location",location)
            self.end_headers()
            self.wfile.write(raw)

        def allowed(self):
            return self.headers.get("Host")==address and self.path.startswith(prefix)

        def do_GET(self):
            if not self.allowed(): return self.respond(403)
            route=urlsplit(self.path[len(prefix):])
            try:
                self.respond(200,view.render(route.path or "home",parse_qs(route.query)))
            except (ValueError, KeyError):
                self.respond(404,view.page("Registro no disponible","<p>Volvé a la evidencia del perfil.</p>"))

        def do_POST(self):
            if not self.allowed() or self.path!=prefix+"apply" or self.headers.get("Origin",origin)!=origin:
                return self.respond(403)
            try:
                size=int(self.headers.get("Content-Length","0"))
                require(0<size<=65*1024*1024 and not self.headers.get("Transfer-Encoding"),"Tamaño inválido.")
                self.connection.settimeout(20)
                data,upload=parse_form(self.rfile.read(size),self.headers.get("Content-Type",""))
                if not hmac.compare_digest(csrf,data.get("csrf","")): return self.respond(403)
                self.respond(303,location=prefix+apply(vault,data,upload))
            except INPUT_ERRORS as exc:
                if 'data' in locals() and data.get("action") in ("upload","capture") and data.get("csrf")==csrf:
                    with vault.transaction(write=True) as state:
                        record(state,"manual",issue_code(exc))
                self.respond(400,view.page("Operación rechazada","<p>"+esc(LABELS.get(issue_code(exc),"Revisá los permisos y la revisión vigente."))+"</p>"))

    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        address=f"127.0.0.1:{server.server_port}"
        origin="http://"+address
        stop=threading.Event()
        def worker():
            while not stop.is_set():
                try: cycle(vault)
                except (ValueError,OSError):
                    with vault.transaction(write=True) as state:
                        if state["schedule"]: state["schedule"]["status"]="error"
                stop.wait(interval)
        thread=threading.Thread(target=worker,daemon=True)
        thread.start()
        print(origin+prefix+"home",flush=True)
        try: server.serve_forever()
        finally:
            stop.set()
            thread.join()
