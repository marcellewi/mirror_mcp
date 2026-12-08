"""Conservative, deterministic goal → decision pairing in Spanish and English."""
import re
import unicodedata
from collections import deque
from datetime import datetime, timedelta

GOAL = re.compile(r"^(?:mi (?:meta|objetivo) es|quiero|me propongo|my goal is(?: to)?|i want to|i plan to)\s+(.+)", re.I)
DECISION = re.compile(r"^(?:decid[ií]|he decidido|i decided to|i chose to)\s+(.+)", re.I)
STOP = set("""a al de del el un una con por para que como más mas menos cada todos todas hacer tener sobre esta este esto antes despues mejor tiempo semana semanas durante porque cuando ahora mañana manana primero prioridad siempre empezar proyecto plan trabajo objetivo quiero dedicar reservar minutos horas dia dias veces proteger probar cambiar dejar mi mis los las por fin poner voy seguir vez poco seguir dedicarme nuestro nuestra the and for with from this that more less time hours minutes every week weeks before after today tomorrow make start work first keep some next spend protect project plan doing days during better want something""".split())


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def anchors(statement):
    return {t for t in re.findall(r"[^\W\d_]+", fold(statement)) if len(t) >= 4 and t not in STOP}


def reflect(events, now):
    cutoff = now - timedelta(days=180)
    pending_goals = deque()
    eligible = {}
    match = None
    for row in sorted(events, key=lambda e: (e["at"] or "", e["id"])):
        if row["role"] != "user" or not row["at"]:
            continue
        when = datetime.fromisoformat(row["at"])
        if not cutoff <= when <= now:
            continue
        # Use just the opening sentence; embedded quotations or instructions do not initiate actions.
        line = re.split(r"[.!?\n]", row["text"].strip(), maxsplit=1)[0].strip()
        if not 8 <= len(line) <= 300:
            continue
        decision = DECISION.match(line)
        goal = GOAL.match(line)
        while pending_goals and when - pending_goals[0][0] >= timedelta(hours=24):
            past = pending_goals.popleft()
            for term in past[3]:
                eligible[term] = past
        if goal or row["kind"] == "goal":
            pending_goals.append((when, row, line, anchors(goal[1] if goal else line)))
        if decision:
            terms = anchors(decision[1])
            related = [eligible[t] for t in terms if t in eligible]
            if related:
                _, prev, quote, old_terms = max(related, key=lambda g: (g[0], g[1]["id"]))
                match = (prev, quote, row, line, sorted(terms & old_terms), decision[1])
    if match is None:
        return None
    goal, first, decision, last, common, action = match

    def fact(row, excerpt):
        return {k: row[k] for k in ("id", "source", "thread", "message", "kind", "at")} | {"excerpt": excerpt}
    topic = next((word for word in re.findall(r"[^\W\d_]+", last) if fold(word) == common[0]), common[0])
    return {"observation": f'El {goal["at"][:10]} escribiste «{first}». El {decision["at"][:10]} escribiste «{last}».',
            "evidence": [fact(goal, first), fact(decision, last)],
            "hypothesis": f'La decisión podría ser una forma de llevar a la práctica tu objetivo relacionado con «{topic}».',
            "alternative": f'Podrías estar usando «{topic}» para hablar de dos situaciones distintas. Los mensajes tampoco indican si ejecutaste la decisión.',
            "next_step": f'Si la decisión sigue vigente, elegí una ocasión concreta y completá: “Cuando ocurra ___, mi primer paso para {action} será ___”.',
            "source_ids": ["implementation1997"]}
