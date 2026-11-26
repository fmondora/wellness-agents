#!/usr/bin/env python3.12
"""Server MCP del canale di Hṛdaya — stdio, JSON-RPC 2.0, senza dipendenze.

Il protocollo è scritto a mano (initialize, tools/list, tools/call, ping): così gira con
qualunque python3.12 senza SDK. Messaggi uno per riga su stdin/stdout; i log su stderr.
Repo dati: cwd della sessione o WELLNESS_DATA. Bot e tool condividono trasporto
(`tg_transport`), coda (`telegram_queue`) e cancello (`push_gate`).

Regola del cancello: **risposta = subito, iniziativa = cancello.** Un invio con
`in_reply_to` (id di un messaggio della inbox) è una risposta e parte subito; senza,
è un'iniziativa e passa dalla finestra di silenzio notturno.

Test: HRIDAYA_TRANSPORT_LOG=<file> sostituisce la rete con un trasporto finto che
scrive le chiamate su quel file (nessuna chiamata a Telegram).
"""
from __future__ import annotations

import json
import os
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import channel_config as cc  # noqa: E402
import push_gate  # noqa: E402
import session_state  # noqa: E402
import telegram_queue as tq  # noqa: E402
import tg_transport as tt  # noqa: E402

SERVER = {"name": "hridaya-telegram", "version": "0.4.0"}
PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
HEARTBEAT_S = 30


# --- trasporto (vero o finto) ------------------------------------------------------

def _fake_log(kind: str, token: str, method: str, payload: dict) -> dict:
    with open(os.environ["HRIDAYA_TRANSPORT_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "method": method, "params": payload}, ensure_ascii=False,
                           default=str) + "\n")
    return {"ok": True, "result": {"message_id": 1}}


def transport_call(token: str, method: str, **params: Any) -> dict:
    if os.environ.get("HRIDAYA_TRANSPORT_LOG"):
        params.pop("_timeout", None)
        return _fake_log("call", token, method, params)
    return tt.call(token, method, **params)


def transport_multipart(token: str, method: str, fields: dict, files: dict) -> dict:
    if os.environ.get("HRIDAYA_TRANSPORT_LOG"):
        return _fake_log("multipart", token, method, {**fields, "_files": {k: str(v) for k, v in files.items()}})
    return tt.multipart(token, method, fields, files)


def _sender() -> push_gate.TelegramSender:
    return push_gate.TelegramSender(call=transport_call, multipart=transport_multipart)


# --- servizio (battito) ----------------------------------------------------------------

class Service:
    def __init__(self):
        self.on = False
        self.listening: list[str] = []
        self.yield_to_dedicated = True
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self, listening: list[str], yield_to_dedicated: bool = True) -> None:
        self.listening = listening
        self.yield_to_dedicated = yield_to_dedicated
        session_state.beat(listening)
        if self._thread and self._thread.is_alive():
            return
        self.on = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(HEARTBEAT_S):
            try:
                if self.yield_to_dedicated and session_state.dedicated_elsewhere():
                    print("battito: è subentrata la sessione dedicata, smetto", file=sys.stderr)
                    self.on = False
                    return
                session_state.beat(self.listening)
            except OSError as e:
                print(f"battito: {e}", file=sys.stderr)

    def stop(self) -> None:
        self._stop.set()
        if self.on:
            session_state.off()
        self.on = False


SERVICE = Service()


import plugin_version  # noqa: E402

STARTED_VERSION = plugin_version.running()


def outdated() -> str | None:
    """È installata una versione più nuova di quella con cui è partito questo server: il codice in
    memoria è vecchio (cache: cartella sorella più alta; checkout: plugin.json cambiato sul posto)."""
    now = plugin_version.latest()
    if now and STARTED_VERSION and now != STARTED_VERSION:
        return (f"questo server MCP è partito con hridaya {STARTED_VERSION}, ora c'è la {now}: tool e regole "
                "possono essere vecchi. Riavvia la sessione Claude (la dedicata si riavvia da sola quando è libera).")
    return None


# --- tool ---------------------------------------------------------------------------

def _schema(props: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


KIND = {"type": "string", "enum": ["message", "push", "review", "detector", "evening", "wake"],
        "description": "evening/wake: i due messaggi programmati (uno al giorno, idempotenti)"}
BUTTONS = {"type": "object", "additionalProperties": False, "required": ["options"],
           "description": "Bottoni di risposta sotto il messaggio. options: etichette (max 12, ≤40 caratteri) "
                          "o righe di etichette; multi=true: si accendono più opzioni e si conferma. "
                          "Il tocco torna nella inbox come messaggio della persona con il campo `choice`.",
           "properties": {"options": {"type": "array"}, "multi": {"type": "boolean"}}}
# reazioni ammesse ai bot (sottoinsieme di quelle standard di Telegram), scelte per un feedback caldo
# (niente 👊 né 💪: Telegram non li ammette come reazione; vanno nel testo)
REACTIONS = ["👍", "❤", "❤‍🔥", "🥰", "😍", "💘", "😘", "💋", "🔥", "⚡", "🏆", "💯", "👏", "🎉", "🤩", "😎",
             "🙏", "👌", "🤝", "🫡", "🤗", "✍", "🤔", "👀", "😴", "😢", "🕊", "😇"]
VOICE_PROFILE = {"type": "string", "description": "quale voce, se ce n'è più d'una (hridaya_service status le "
                                                "elenca): la sceglie la persona o la suggerisce il Kaula; "
                                                "vuoto = la principale"}
PRACTICE = {"type": "string", "description": "titolo della pratica: sotto il messaggio compaiono «▶️ Inizia» / "
                                           "«⏹ Fine»; il bot registra la finestra e alla fine arriva l'evento "
                                           "practice_done (da leggere sulla FC al minuto). Per meditazioni e "
                                           "pratiche guidate; non insieme a buttons"}
REPLY_TO = {"type": "string", "description": "id di un messaggio della persona nella inbox (non di un evento di sistema): "
                                           "di giorno parte subito, di notte passa dal cancello; il messaggio è segnato fatto"}

TOOLS = [
    {"name": "telegram_send",
     "description": "Manda un messaggio d'iniziativa alla persona su Telegram, come Hṛdaya. Passa dal cancello: "
                    "di notte (dall'ora di letto all'alzata) resta in attesa e si fonde col messaggio del mattino; "
                    "urgent=true solo per red flag clinici.",
     "inputSchema": _schema({"text": {"type": "string"}, "kind": KIND,
                             "parse_mode": {"type": "string", "enum": ["HTML"]},
                             "urgent": {"type": "boolean"}, "in_reply_to": REPLY_TO,
                             "done": {"type": "boolean"}, "buttons": BUTTONS, "practice": PRACTICE}, ["text"])},
    {"name": "telegram_send_card",
     "description": "Manda una scheda: testo HTML + album di immagini (es. la scheda del Coach Longevità). "
                    "spec_path = JSON lista di passi {text} | {photos, caption}, foto relative alla spec; "
                    "foto solo .png/.jpg/.jpeg/.webp/.gif dalle cartelle di export o dagli asset dei plugin.",
     "inputSchema": _schema({"spec_path": {"type": "string"}, "steps": {"type": "array"},
                             "base_dir": {"type": "string"}, "kind": KIND, "in_reply_to": REPLY_TO})},
    {"name": "telegram_send_file",
     "description": "Manda un documento (PDF, immagine…) solo da data/coach-longevita/daily/, data/reports/, "
                    "data/reviews/, data/dream-agent/reviews/, data/exports/ (mai segreti, chiavi, log). "
                    "Di notte senza in_reply_to non parte.",
     "inputSchema": _schema({"path": {"type": "string"}, "caption": {"type": "string"},
                             "in_reply_to": REPLY_TO}, ["path"])},
    {"name": "telegram_send_player",
     "description": "Manda il bottone «▶️ Avvia allenamento» (Mini App del Coach Longevità) per un player.json "
                    "(data/coach-longevita/daily/YYYY-MM-DD.player.json). Valida lo schema prima di inviare.",
     "inputSchema": _schema({"player_json": {"type": "string"}, "text": {"type": "string"},
                             "in_reply_to": REPLY_TO, "dry_run": {"type": "boolean"}}, ["player_json"])},
    {"name": "telegram_send_rito",
     "description": "Manda il bottone «♨️ Apri il rito» (Mini App del Maestro di sauna) per una partitura "
                    "(data/sauna/riti/YYYY-MM-DD.rito.json). Prima passa dalla soglia del Maestro (forma, tetti "
                    "della persona, condizioni del giorno): se non passa, torna l'elenco dei motivi e il rito "
                    "torna al Maestro. text = le righe del Maestro, firmate (parse_mode HTML per il grassetto "
                    "della firma). dry_run=true controlla senza mandare. Un rito già chiuso oggi non si rimanda.",
     "inputSchema": _schema({"rito_json": {"type": "string"}, "text": {"type": "string"},
                             "parse_mode": {"type": "string", "enum": ["HTML"]},
                             "in_reply_to": REPLY_TO, "dry_run": {"type": "boolean"}}, ["rito_json"])},
    {"name": "telegram_inbox",
     "description": "Messaggi in attesa nella coda Telegram (della persona e, kind=system, eventi per Hṛdaya: "
                    "alzata rilevata, seduta registrata, red flag).",
     "inputSchema": _schema({"include_system": {"type": "boolean"}})},
    {"name": "telegram_reply",
     "description": "Risponde a un messaggio della persona della inbox e lo segna fatto. Di giorno parte subito; "
                    "nella finestra di silenzio passa dal cancello (esce dopo l'alzata), salvo urgent=true su un "
                    "messaggio con red flag. Agli eventi di sistema (kind=system) non si risponde.",
     "inputSchema": _schema({"id": {"type": "string"}, "text": {"type": "string"},
                             "parse_mode": {"type": "string", "enum": ["HTML"]},
                             "done": {"type": "boolean"}, "urgent": {"type": "boolean"},
                             "buttons": BUTTONS, "practice": PRACTICE}, ["id", "text"])},
    {"name": "telegram_react",
     "description": "Mette una reazione emoji su un messaggio della persona della inbox: un feedback leggero "
                    "(dato registrato, seduta fatta, buona notizia), al posto di una risposta di sole parole "
                    "o prima della risposta. Non sempre: quando dice qualcosa. Di notte non parte. "
                    "done=true se la reazione basta come risposta.",
     "inputSchema": _schema({"id": {"type": "string"}, "emoji": {"type": "string", "enum": REACTIONS},
                             "done": {"type": "boolean"}}, ["id", "emoji"])},
    {"name": "telegram_send_voice",
     "description": "Manda un VOCALE (voce sintetica locale, se i vocali sono accesi nel setup). text = la "
                    "versione per l'orecchio scritta da chi parla (frasi brevi; riga vuota = pausa lunga; "
                    "«...» = pausa breve; niente HTML né emoji), non il messaggio scritto. Per pratiche guidate "
                    "da ascoltare a occhi chiusi o se la persona chiede un vocale; mai dati, schede, temi clinici. "
                    "Serve in_reply_to (risposta) oppure after=evening|wake (subito dopo il messaggio della sera "
                    "o del mattino già partito, uno al giorno). Risponde subito «preparing»: sintesi e invio vanno "
                    "in background (se falliscono arriva un evento voice_failed). Di notte non parte.",
     "inputSchema": _schema({"text": {"type": "string"}, "caption": {"type": "string"},
                             "title": {"type": "string", "description": "breve, per il nome del file"},
                             "in_reply_to": REPLY_TO, "voice_profile": VOICE_PROFILE,
                             "practice": {"type": "boolean", "description": "pratica guidata: «Inizia»/«Fine» sotto "
                                          "il vocale (le meditazioni li hanno sempre)"},
                             "after": {"type": "string", "enum": ["evening", "wake"]}}, ["text"])},
    {"name": "telegram_send_meditation",
     "description": "Prepara e manda una MEDITAZIONE LUNGA da ascoltare in cuffia (5-60 minuti): voce sintetica, "
                    "campane, silenzi e musica di sottofondo, come brano audio. script = copione a tempo scritto "
                    "dal Kaula (segmenti che cominciano con «@mm:ss» o «@mm:ss campana», ultima riga «@mm:ss fine»). "
                    "music = parola del nome di un brano delle cartelle musicali (es. tanpura, bansuri), «drone» "
                    "o «nessuna». Solo su richiesta (in_reply_to). Risponde subito «preparing»: il montaggio "
                    "richiede alcuni minuti, l'invio è in background (errore → evento voice_failed).",
     "inputSchema": _schema({"script": {"type": "string"}, "title": {"type": "string"},
                             "music": {"type": "string"}, "caption": {"type": "string"},
                             "as_voice": {"type": "boolean", "description": "come vocale invece che come brano "
                                          "(se la persona lo chiede; default: brano)"},
                             "voice_profile": VOICE_PROFILE,
                             "in_reply_to": REPLY_TO}, ["script", "title", "in_reply_to"])},
    {"name": "telegram_send_song",
     "description": "Prepara e manda una CANZONE CANTATA (ACE-Step in locale, se le canzoni sono accese nella "
                    "config: song.enabled) come brano audio. lyrics = testo da cantare con i tag di sezione "
                    "([Intro], [Verse 1], [Chorus], [Bridge - almost whispered], [Outro]…), scritto da chi parla "
                    "(il Kaula per le canzoni della pratica); style = una riga in inglese sul suono (voce, "
                    "strumenti, atmosfera; niente nomi di artisti). Solo su richiesta (in_reply_to). Risponde "
                    "subito «preparing»: la generazione richiede qualche minuto, l'invio è in background "
                    "(errore → evento voice_failed). Di notte non parte.",
     "inputSchema": _schema({"lyrics": {"type": "string"}, "style": {"type": "string"},
                             "title": {"type": "string"}, "caption": {"type": "string"},
                             "duration_s": {"type": "integer", "description": "30-480, default 240"},
                             "bpm": {"type": "integer"}, "key": {"type": "string", "description": "es. D major"},
                             "language": {"type": "string", "description": "lingua del canto, default it"},
                             "performer": {"type": "string", "description": "default Kaula"},
                             "in_reply_to": REPLY_TO}, ["lyrics", "style", "title", "in_reply_to"])},
    {"name": "hridaya_service",
     "description": "Accende/spegne il servizio nella sessione (battito che dice al bot che Hṛdaya c'è) "
                    "e riporta cosa si sta ascoltando.",
     "inputSchema": _schema({"action": {"type": "string", "enum": ["on", "off", "status"]},
                             "force": {"type": "boolean", "description": "accendi anche se il servizio batte "
                                       "già in un'altra sessione (solo su richiesta esplicita della persona)"}},
                            ["action"])},
    {"name": "gate_status",
     "description": "Stato del cancello: silenzio, ora di letto, alzata rilevata, messaggi della sera/mattino "
                    "partiti, push trattenuti, conflitti 409.",
     "inputSchema": _schema({})},
    {"name": "reviews_due",
     "description": "Review dei coach dovute adesso (calendario di Hṛdaya in data/hridaya/calendar.json).",
     "inputSchema": _schema({})},
    {"name": "log_plan",
     "description": "Il registro delle cose da loggare (data/hridaya/log_plan.json). list = voci e cosa manca oggi; "
                    "add = nuova voce (item: title, why, origin, when morning|evening, days, start?, fields "
                    "[{key, ask, options, target (path a punti nel diario, due livelli almeno, es. bowel.bristol), "
                    "skip_when?}], followup? {action council|ask|review, question, cost}); proposed=true (default) "
                    "se la propone il consiglio o un agente: il bot chiede Sì/No all'apertura del prossimo momento "
                    "(dopo il messaggio del mattino o della sera); false se l'ha decisa la persona. "
                    "set = status active|paused|closed; record = scrive una risposta data a parole (id, key, "
                    "value, date?); followup_done = follow-up di fine voce fatto. Le domande coi bottoni e i "
                    "nudge li manda il bot da solo, dopo i messaggi del mattino e della sera.",
     "inputSchema": _schema({"action": {"type": "string", "enum": ["list", "add", "set", "record", "followup_done"]},
                             "item": {"type": "object"}, "proposed": {"type": "boolean"},
                             "id": {"type": "string"}, "status": {"type": "string",
                                                                  "enum": ["active", "paused", "closed"]},
                             "key": {"type": "string"}, "value": {"type": "string"},
                             "date": {"type": "string"}}, ["action"])},
    {"name": "review_done",
     "description": "Segna fatta una review del calendario.",
     "inputSchema": _schema({"job": {"type": "string"}}, ["job"])},
]


class ToolError(Exception):
    pass


def _reply_target(msg_id: str) -> tuple[int, dict]:
    """Chat e riga del messaggio a cui si risponde. Agli eventi di sistema non si risponde."""
    row = tq.get_message(msg_id)
    if not row:
        raise ToolError(f"messaggio {msg_id} non trovato nella inbox")
    if row.get("kind") == "system":
        raise ToolError(f"{msg_id} è un evento di sistema ({row.get('event')}), non un messaggio della persona: "
                        "non si risponde a un evento. Per un'iniziativa usa telegram_send senza in_reply_to "
                        "(passa dal cancello); poi segna l'evento fatto.")
    return int(row.get("chat_id") or cc.primary_chat_id()), row


def _reply_chat(msg_id: str) -> int:
    return _reply_target(msg_id)[0]


def _is_night() -> bool:
    return push_gate.is_silent(datetime.now(cc.tz()), cc.rhythm(), push_gate.load_state())


def _reply_held(row: dict, urgent: bool) -> bool:
    """Di notte anche le risposte passano dal cancello; subito solo una red flag."""
    if not _is_night():
        return False
    if urgent:
        from telegram_bot import check_red_flags
        if check_red_flags(row.get("text") or ""):
            return False
        raise ToolError("urgent vale solo per rispondere a un messaggio con red flag clinico")
    return True


def _practice_markup(title: Any, buttons: Any) -> dict | None:
    if not title:
        return None
    if buttons:
        raise ToolError("practice e buttons insieme no: una sola tastiera per messaggio")
    if not isinstance(title, str):
        raise ToolError("practice: il titolo della pratica (stringa)")
    import practice
    return practice.create(title)[1]


def _buttons(spec: Any, text: str) -> tuple[str | None, dict | None]:
    """Registra la scelta → (cid, reply_markup); (None, None) se non ci sono bottoni."""
    if spec is None:
        return None, None
    import choices
    if not isinstance(spec, dict) or not isinstance(spec.get("multi", False), bool):
        raise ToolError('buttons: {"options": [...], "multi": true|false}')
    if not (text or "").strip():
        raise ToolError("i bottoni stanno sotto un testo: serve text")
    if len(text) > tt.MAX_TEXT:
        # spezzato in più messaggi, i bottoni finirebbero sull'ultimo pezzo e un errore lì li perderebbe
        raise ToolError(f"con i bottoni il testo sta in un messaggio solo (≤ {tt.MAX_TEXT} caratteri): "
                        "accorcia o manda prima il testo lungo e poi la domanda coi bottoni")
    try:
        return choices.create(spec.get("options"), text, multi=spec.get("multi", False))
    except choices.ChoiceError as e:
        raise ToolError(str(e)) from e


def _with_buttons(cid: str | None, fn):
    """Invio con bottoni: se non è partito di sicuro, la scelta non resta aperta.
    Su un errore di rete non definitivo il messaggio può essere arrivato: la scelta resta aperta."""
    try:
        out = fn()
    except Exception as e:
        if cid and (isinstance(e, ToolError) or tt.is_permanent(e)):
            import choices
            choices.discard(cid)
        raise
    if cid:
        if out.get("status") not in ("sent", "held"):
            import choices
            choices.discard(cid)
        else:
            out["choice_id"] = cid
    return out


def _reply_text(msg_id: str, text: str, parse_mode: str | None, urgent: bool, done: bool,
                buttons: dict | None = None, practice_title: str | None = None) -> dict:
    chat, row = _reply_target(msg_id)
    held = _reply_held(row, urgent)
    pm = _practice_markup(practice_title, buttons)
    cid, markup = _buttons(buttons, text) if not pm else (None, pm)

    def go() -> dict:
        if held:
            r = push_gate.deliver(text, "reply", _sender(), parse_mode=parse_mode, source=f"reply:{msg_id}",
                                  reply_markup=markup)
            return {**r, "as": "reply"}
        s = _sender()
        tt.send_text(s.token, chat, text, parse_mode=parse_mode, reply_markup=markup, call=transport_call)
        tq.record_sent(msg_id, chat, text)
        return {"status": "sent", "as": "reply"}

    out = _with_buttons(cid, go)
    if done:
        tq.mark_done(msg_id)
    return {**out, "done": done}


def _song_line() -> str:
    try:
        import song
        if not song.config():
            return "canzoni: spente"
        errs = song.check()
        return "canzoni: accese (ACE-Step)" if not errs else f"canzoni: accese ma {errs[0]}"
    except Exception as e:  # noqa: BLE001
        return f"canzoni: config non valida ({e})"


def _voice_line() -> str:
    try:
        import voice_note as vn
        v = vn.config()
        if not v:
            return "vocali: spenti"
        return f"vocali: accesi (voci: {', '.join(vn.profiles(v))}; la prima è la principale)"
    except Exception as e:  # noqa: BLE001 — una funzione facoltativa non deve fermare il servizio
        return f"vocali: config non valida ({e})"


def _voice_job(name: str, args: dict) -> dict:
    """Vocale o meditazione: valida subito, poi un lavoro in background (niente server bloccato,
    niente doppioni se la chiamata si ripete)."""
    import voice_note as vn
    vcfg = vn.config()
    if not vcfg:
        raise ToolError("vocali spenti: si accendono nella skill setup (fase Vocali), "
                        "config/hridaya.json → voice.enabled")
    meditation = name == "telegram_send_meditation"
    reply, after = args.get("in_reply_to"), args.get("after")
    chat = _reply_target(reply)[0] if reply else None
    try:
        vcfg = vn.with_profile(vcfg, args.get("voice_profile"))
        if meditation:
            import meditation as md
            md.parse(args["script"])
            if vcfg.get("engine", "mlx-audio") != "mlx-audio":
                raise vn.VoiceError("le meditazioni lunghe richiedono il motore mlx-audio")
        else:
            vn.spoken(args["text"])
    except vn.VoiceError as e:
        raise ToolError(str(e))
    if _is_night():
        return {"status": "silent", "note": "finestra di silenzio: niente vocali di notte"}
    if reply:
        key = f"reply:{reply}"            # un vocale (o una meditazione) per messaggio a cui si risponde
    elif after and not meditation:
        st = push_gate.status(session_active=session_state.is_active())
        if not st.get(f"{after}_sent"):
            raise ToolError(f"il messaggio «{after}» di oggi non è ancora partito: il vocale viene dopo")
        key = f"{after}:{datetime.now(cc.tz()).date().isoformat()}"
    else:
        raise ToolError("un vocale è una risposta (in_reply_to) oppure segue il messaggio della sera o del "
                        "mattino (after); le meditazioni solo su richiesta (in_reply_to)")
    payload = {"chat_id": chat or _sender().chat_id, "title": args.get("title") or "",
               "practice": meditation or bool(args.get("practice")),
               "voice_profile": args.get("voice_profile") or "",
               "caption": args.get("caption") or "", "reply_to": reply or ""}
    if meditation:
        payload.update(script=args["script"], music=args.get("music") or "", performer="Kaula",
                       as_voice=bool(args.get("as_voice")))
    else:
        payload["text"] = args["text"]
    r = vn.create_job("meditation" if meditation else "voice", key, payload)
    if reply:
        tq.mark_done(reply)
    return {**r, "done": bool(reply)}


def _song_job(args: dict) -> dict:
    import song
    import voice_note as vn
    cfg = song.config()
    if not cfg:
        raise ToolError("canzoni spente: config/hridaya.json → song (ACE-Step installato, song.enabled)")
    try:
        song._python(cfg)
    except song.SongError as e:
        raise ToolError(str(e)) from e
    try:
        params = song.validate(args.get("lyrics") or "", args.get("style") or "", args.get("duration_s"),
                               args.get("bpm"), args.get("key"), args.get("language"))
    except song.SongError as e:
        raise ToolError(str(e)) from e
    reply = args["in_reply_to"]
    chat = _reply_target(reply)[0]
    if _is_night():
        return {"status": "silent", "note": "finestra di silenzio: niente canzoni di notte"}
    payload = {"chat_id": chat, "title": args.get("title") or "", "params": params,
               "performer": args.get("performer") or "Kaula", "caption": args.get("caption") or "",
               "reply_to": reply}
    r = vn.create_job("song", f"reply:{reply}", payload)
    tq.mark_done(reply)
    return {**r, "done": True}


def _installed_plugins() -> set[str]:
    from _plugins import plugin_scripts
    return {p for p in ("coach-longevita", "dream-agent", "nutritionist") if plugin_scripts(p)}


def _log_plan(args: dict) -> Any:
    import log_plan as lp
    act = args.get("action")
    try:
        if act == "list":
            st = lp.load()
            return {"today": lp.summary(), "followups_due": lp.followups_due(st),
                    "items": {k: {x: v.get(x) for x in ("title", "status", "when", "start", "end", "origin")}
                              for k, v in st["items"].items()}}
        if act == "add":
            iid = lp.add(args.get("item"), proposed=args.get("proposed", True))
            return {"id": iid, "status": lp.load()["items"][iid]["status"]}
        if act == "set":
            it = lp.set_status(args.get("id") or "", args.get("status") or "")
            return {"id": args["id"], "status": it["status"], "start": it.get("start"), "end": it.get("end")}
        if act == "record":
            day = args.get("date") or lp._today()
            new = lp.record(args.get("id") or "", args.get("key") or "", args.get("value") or "", day)
            return {"status": "ok" if new else "already_recorded", "date": day}
        if act == "followup_done":
            lp.followup_done(args.get("id") or "")
            return {"status": "ok"}
    except lp.PlanError as e:
        raise ToolError(str(e)) from e
    raise ToolError("action: list | add | set | record | followup_done")


def call_tool(name: str, args: dict) -> Any:
    if not cc.is_data_repo():
        raise ToolError(f"non sono in un repo dati ({cc.data_root()} senza data/profile.json): "
                        "apri la sessione nel repo dati o imposta WELLNESS_DATA")
    if name == "telegram_send_song":
        return _song_job(args)
    if name == "log_plan":
        return _log_plan(args)
    if name == "telegram_send":
        if args.get("in_reply_to"):
            return _reply_text(args["in_reply_to"], args["text"], args.get("parse_mode"),
                               bool(args.get("urgent")), args.get("done", True), args.get("buttons"),
                               args.get("practice"))
        pm = _practice_markup(args.get("practice"), args.get("buttons"))
        cid, markup = _buttons(args.get("buttons"), args["text"]) if not pm else (None, pm)
        return _with_buttons(cid, lambda: push_gate.deliver(
            args["text"], args.get("kind") or "message", _sender(), parse_mode=args.get("parse_mode"),
            urgent=bool(args.get("urgent")), reply_markup=markup))
    if name == "telegram_send_card":
        if args.get("spec_path"):
            spec = cc.safe_path(args["spec_path"], kind="file")
            if spec.suffix != ".json":
                raise ToolError("spec_path deve essere un .json")
            steps, base = json.loads(spec.read_text(encoding="utf-8")), spec.parent
        elif args.get("steps"):
            steps = args["steps"]
            base = (cc.safe_path(args["base_dir"], kind="image", dir_ok=True) if args.get("base_dir")
                    else cc.data_root().resolve() / "data" / "coach-longevita" / "daily")
        else:
            raise ToolError("serve spec_path o steps")
        steps = cc.safe_card(steps, base)
        if args.get("in_reply_to"):
            chat, row = _reply_target(args["in_reply_to"])
            if _reply_held(row, False):
                r = push_gate.deliver("", "reply", _sender(), card={"steps": steps, "base": str(base)},
                                      source=f"reply:{args['in_reply_to']}")
                tq.mark_done(args["in_reply_to"])
                return {**r, "as": "reply", "done": True}
            s = _sender()
            n = tt.send_card(s.token, chat, steps, base, call=transport_call, multipart=transport_multipart)
            tq.mark_done(args["in_reply_to"])
            return {"status": "sent", "as": "reply", "steps": n, "done": True}
        return push_gate.deliver("", args.get("kind") or "message", _sender(),
                                 card={"steps": steps, "base": str(base)})
    if name == "telegram_send_file":
        path = cc.safe_path(args["path"], kind="file")
        if not path.is_file():
            raise ToolError(f"file non trovato: {path}")
        reply = args.get("in_reply_to")
        chat = _reply_target(reply)[0] if reply else None
        if _is_night():   # di notte un file non parte, nemmeno in risposta: si riprova dopo l'alzata
            return {"status": "silent", "note": "finestra di silenzio: riprova dopo l'alzata (messaggio lasciato in coda)"}
        s = _sender()
        tt.send_file(s.token, chat or s.chat_id, path, args.get("caption") or "", multipart=transport_multipart)
        if reply:
            tq.mark_done(reply)
        return {"status": "sent", "file": path.name, "done": bool(reply)}
    if name == "telegram_send_player":
        import workout_player as wp
        path = cc.safe_path(args["player_json"], kind="player")
        w = json.loads(path.read_text(encoding="utf-8"))
        errs = wp.validate_workout(w)
        if errs:
            raise ToolError("player.json non valido: " + "; ".join(errs))
        blocked = wp.guard(w, root=cc.data_root())
        if blocked:
            raise ToolError("seduta bloccata, esercizi vietati: " + "; ".join(blocked)
                            + " — torna al coach per cambiarla")
        base = cc.load_env().get("WORKOUT_PLAYER_URL", "")
        if not base:
            raise ToolError("manca WORKOUT_PLAYER_URL nel .env del repo dati")
        url = wp.build_url(base, w)
        if args.get("dry_run"):
            return {"status": "ok", "url_length": len(url)}
        reply = args.get("in_reply_to")
        chat = _reply_target(reply)[0] if reply else None
        if _is_night():
            return {"status": "silent", "note": "finestra di silenzio: riprova dopo l'alzata (messaggio lasciato in coda)"}
        s = _sender()
        wp.send_player_button(s.token, chat or s.chat_id, w, base, call=transport_call, text=args.get("text"))
        if reply:
            tq.mark_done(reply)
        return {"status": "sent", "url_length": len(url), "done": bool(reply)}
    if name == "telegram_send_rito":
        import rito_player as rp
        path = cc.safe_path(args["rito_json"], kind="rito")
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ToolError(f"rito illeggibile: {e}") from e
        if not isinstance(r, dict) or (not r.get("demo") and r.get("date") != path.name[:10]):
            raise ToolError(f"la partitura dice date={r.get('date') if isinstance(r, dict) else None!r} ma il file è "
                            f"{path.name}: un rito vale per il suo giorno")
        blocked = rp.guard(r, cc.data_root())
        if blocked:
            raise ToolError("la soglia resta chiusa: " + "; ".join(blocked) + " — torna al Maestro di sauna")
        if not r.get("demo") and rp.closed_session(cc.data_root()):
            raise ToolError("il rito di oggi è già stato fatto e chiuso: per un secondo rito serve una partitura nuova "
                            "e il sì della persona")
        base = cc.load_env().get("RITO_PLAYER_URL", "")
        if not base:
            raise ToolError("manca RITO_PLAYER_URL nel .env del repo dati (la pagina del rito va pubblicata: "
                            "maestro-sauna/apps/rito/deploy.sh)")
        try:
            url = rp.build_url(base, r)
        except ValueError as e:
            raise ToolError(str(e)) from e
        if args.get("dry_run"):
            return {"status": "ok", "url_length": len(url)}
        reply = args.get("in_reply_to")
        chat = _reply_target(reply)[0] if reply else None
        if _is_night():
            return {"status": "silent", "note": "finestra di silenzio: niente riti di notte"}
        s = _sender()
        rp.send_rito_button(s.token, chat or s.chat_id, r, base, call=transport_call, text=args.get("text"),
                            parse_mode=args.get("parse_mode"))
        if not r.get("demo"):
            rp.mark_sent(cc.data_root())
        if reply:
            tq.mark_done(reply)
        return {"status": "sent", "url_length": len(url), "done": bool(reply)}
    if name == "telegram_inbox":
        rows = tq.list_pending(include_system=args.get("include_system", True))
        return {"pending": rows, "count": len(rows)}
    if name == "telegram_reply":
        return _reply_text(args["id"], args["text"], args.get("parse_mode"), bool(args.get("urgent")),
                           args.get("done", True), args.get("buttons"), args.get("practice"))
    if name == "telegram_react":
        chat, row = _reply_target(args["id"])
        if args["emoji"] not in REACTIONS:
            raise ToolError(f"reazione non ammessa: {args['emoji']} (ammesse: {' '.join(REACTIONS)})")
        if not row.get("tg_message_id"):
            raise ToolError("il messaggio non ha l'id Telegram (accodato prima delle reazioni, o un bottone): "
                            "rispondi con telegram_reply")
        if _is_night():
            return {"status": "silent", "note": "finestra di silenzio: niente reazioni di notte"}
        transport_call(_sender().token, "setMessageReaction", chat_id=chat, message_id=row["tg_message_id"],
                       reaction=[{"type": "emoji", "emoji": args["emoji"]}])
        if args.get("done"):
            tq.mark_done(args["id"])
        return {"status": "sent", "emoji": args["emoji"], "done": bool(args.get("done"))}
    if name in ("telegram_send_voice", "telegram_send_meditation"):
        return _voice_job(name, args)
    if name == "hridaya_service":
        act = args["action"]
        listening = [f"coda: {tq.inbox_path()}", "cancello: silenzio notturno, alzata, sera",
                     f"review: {', '.join(sorted(_installed_plugins())) or 'nessun coach installato'}",
                     _voice_line(), _song_line()]
        if act == "on":
            why = None if args.get("force") else session_state.guard(cc.rhythm()["session_heartbeat_max_age_s"])
            if why:
                raise ToolError(why + ". Questa è una sessione di lavoro: niente Monitor, niente risposte su Telegram.")
            SERVICE.start(listening, yield_to_dedicated=not args.get("force"))
        elif act == "off":
            SERVICE.stop()
        la, rc = session_state.listen_age_s(), cc.rhythm()
        active = session_state.is_active(max_age_s=rc["session_heartbeat_max_age_s"],
                                         listen_max_s=rc["session_listen_max_age_s"])
        return {"on": SERVICE.on, "active_for_bot": active, "listening": listening,
                "listening_age_s": None if la is None else int(la),
                "listening_note": ("l'ascolto della coda è fermo: riarma il Monitor (skill servizio, Ascolto)"
                                   if SERVICE.on and la is not None and la > rc["session_nudge_after_s"] else "ok"),
                "inbox": str(tq.inbox_path()), "pending": len(tq.list_pending()),
                "gate": push_gate.status(session_active=session_state.is_active())}
    if name == "gate_status":
        return push_gate.status(session_active=session_state.is_active())
    if name == "reviews_due":
        import hridaya_calendar as hc
        return {"due": hc.due(datetime.now(cc.tz()), plugins=_installed_plugins())}
    if name == "review_done":
        import hridaya_calendar as hc
        if not hc.mark_done(args["job"], datetime.now(cc.tz()).date().isoformat()):
            raise ToolError(f"job sconosciuto: {args['job']}")
        return {"status": "ok"}
    raise ToolError(f"tool sconosciuto: {name}")


# --- JSON-RPC ---------------------------------------------------------------------------

def handle(req: Any) -> dict | list | None:
    if isinstance(req, list):   # batch JSON-RPC (lecito nel protocollo 2025-03-26)
        if not req:
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "batch vuoto"}}
        out = [r for r in (handle(x) for x in req) if r is not None]
        return out or None
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "richiesta non valida"}}
    method, rid = req.get("method"), req.get("id")
    if rid is None:   # notifica (es. notifications/initialized): nessuna risposta
        return None
    try:
        if method == "initialize":
            asked = (req.get("params") or {}).get("protocolVersion")
            result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                      "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER,
                      "instructions": "Canale Telegram di Hṛdaya: risposta = subito, iniziativa = cancello."}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            p = req.get("params") or {}
            try:
                out = call_tool(p.get("name"), p.get("arguments") or {})
                old = outdated()
                if old and isinstance(out, dict):
                    out = {**out, "server_outdated": old}
                result = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, default=str)}],
                          "isError": False}
            except (ToolError, tt.TelegramError, RuntimeError, OSError, ValueError, KeyError) as e:
                # PathNotAllowed è un ValueError: il messaggio dice perché, senza inviare nulla
                result = {"content": [{"type": "text", "text": f"Errore: {e}"}], "isError": True}
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"metodo sconosciuto: {method}"}}
        return {"jsonrpc": "2.0", "id": rid, "result": result}
    except Exception as e:  # noqa: BLE001
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32603, "message": str(e)}}


def main() -> int:
    cc.apply_ca_bundle()
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError:
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON non valido"}}
            else:
                resp = handle(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
    finally:
        SERVICE.stop()   # sessione chiusa: il battito si ferma, il bot lo vede
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
