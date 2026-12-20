#!/usr/bin/env python3
"""Letter Quest — serves the game and a shared spelling-list API."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import adventure
import multiplayer
import phonics
import profiles
import reading
import terrain

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
WORDS_JSON = DATA / "words.json"
WORDS_TXT = DATA / "words.txt"
LESSONS_OVERLAY = DATA / "lessons.json"
BUNDLED_CATALOG = PUBLIC / "catalog.json"
PORT = int(os.environ.get("PORT", "8080"))
HOST = os.environ.get("HOST", "0.0.0.0")
WORD_RE = re.compile(r"^[a-z]{2,12}$")
SAY_SAFE = re.compile(r"[^A-Za-z0-9 .,!?'\-]")
ESPEAK = shutil.which("espeak-ng") or shutil.which("espeak")
BODY_LIMIT = 65536
PIN = os.environ.get("LETTER_QUEST_PIN", "").strip()
VOICES = {
    "teacher": {"id": "teacher", "label": "Teacher", "espeak": "en+f3"},
    "annie": {"id": "annie", "label": "Annie", "espeak": "en-us+Annie"},
    "alicia": {"id": "alicia", "label": "Alicia", "espeak": "en-us+Alicia"},
    "andrea": {"id": "andrea", "label": "Andrea", "espeak": "en-us+Andrea"},
    "andy": {"id": "andy", "label": "Andy", "espeak": "en-us+Andy"},
    "david": {"id": "david", "label": "David", "espeak": "en-us+David"},
}
VOICE_ORDER = ["teacher", "annie", "alicia", "andrea", "andy", "david"]
SAVE_LOCK = threading.Lock()
ROOM = multiplayer.Room()
PROFILES = profiles.Profiles()


def resolve_voice(name: str | None) -> str:
    key = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    return VOICES.get(key, VOICES["teacher"])["espeak"]


def list_voices() -> list[dict]:
    classic = [{"id": VOICES[k]["id"], "label": VOICES[k]["label"]} for k in VOICE_ORDER]
    return ([{"id": "clear", "label": "Clear reader · US English"}] if reading.available() else []) + classic


class DataError(Exception):
    """On-disk data is present but unreadable. Do not invent an empty list."""


def can_write(ip: str, pin: str = "", provided: str | None = None) -> bool:
    pin = (pin or "").strip()
    if pin:
        return provided == pin
    return _is_lan(ip)


def _is_lan(ip: str) -> bool:
    if not ip:
        return False
    if ip.startswith("::ffff:"):
        ip = ip[7:]
    if ip in {"127.0.0.1", "::1", "localhost"}:
        return True
    parts = ip.split(".")
    if len(parts) != 4:
        return False
    try:
        a, b = int(parts[0]), int(parts[1])
    except ValueError:
        return False
    return a == 127 or a == 10 or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)


def speak_wav(text: str, voice: str | None = None) -> bytes | None:
    cleaned = SAY_SAFE.sub("", text or "").strip()[:180]
    if not cleaned:
        return None
    if voice == "clear" and reading.available():
        sound = reading.synthesize(cleaned)
        if sound:
            return sound
    if not ESPEAK:
        return None
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        proc = subprocess.run(
            [ESPEAK, "-w", path, "-s", "120", "-a", "180", "-v", resolve_voice(voice), "--stdin"],
            input=cleaned.encode(),
            capture_output=True,
            timeout=8,
            check=False,
        )
        if proc.returncode != 0:
            return None
        data = Path(path).read_bytes()
        return data if len(data) > 44 else None
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def parse_words(text: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in re.split(r"[^A-Za-z]+", text or ""):
        w = raw.lower()
        if WORD_RE.match(w) and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def load_words() -> list[str]:
    if WORDS_JSON.exists():
        try:
            data = json.loads(WORDS_JSON.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DataError("words.json is not valid") from exc
        if isinstance(data, dict) and isinstance(data.get("words"), list):
            return parse_words(" ".join(str(x) for x in data["words"]))
        if isinstance(data, list):
            return parse_words(" ".join(str(x) for x in data))
        raise DataError("words.json is not a word list")
    if WORDS_TXT.exists():
        try:
            return parse_words(WORDS_TXT.read_text(encoding="utf-8"))
        except OSError as exc:
            raise DataError("words.txt cannot be read") from exc
    return []


def save_words(words: list[str]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"words": words}, indent=2) + "\n"
    with SAVE_LOCK:
        adventure.atomic_write(WORDS_TXT, ("\n".join(words) + "\n") if words else "")
        adventure.atomic_write(WORDS_JSON, payload)


def _empty_catalog() -> dict:
    return {"units": [], "lessons": {}}


def load_bundled_catalog() -> dict:
    if not BUNDLED_CATALOG.exists():
        return _empty_catalog()
    try:
        data = json.loads(BUNDLED_CATALOG.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError("catalog.json is not valid") from exc
    if not isinstance(data, dict):
        raise DataError("catalog.json is not a catalog")
    lessons = data.get("lessons") if isinstance(data.get("lessons"), dict) else {}
    units = data.get("units") if isinstance(data.get("units"), list) else []
    return {"units": units, "lessons": lessons}


def load_overlay() -> dict:
    if not LESSONS_OVERLAY.exists():
        return {}
    try:
        data = json.loads(LESSONS_OVERLAY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DataError("lessons.json is not valid") from exc
    if isinstance(data, dict) and isinstance(data.get("lessons"), dict):
        return data["lessons"]
    if isinstance(data, dict):
        return {k: v for k, v in data.items() if isinstance(v, dict)}
    return {}


def save_overlay(lessons: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    adventure.atomic_write(LESSONS_OVERLAY, json.dumps({"lessons": lessons}, indent=2) + "\n")


def normalize_lesson(raw: object) -> dict | None:
    if not isinstance(raw, dict):
        return None
    if any(not isinstance(raw.get(key, []), list) for key in ("words", "hearts", "chains", "sentences")):
        return None
    lid = re.sub(r"[^A-Za-z0-9._-]", "", str(raw.get("id") or "").strip())
    if not lid:
        return None
    words = parse_words(" ".join(str(x) for x in (raw.get("words") or [])))
    hearts = parse_words(" ".join(str(x) for x in (raw.get("hearts") or [])))
    sentences = []
    for s in raw.get("sentences") or []:
        t = SAY_SAFE.sub("", str(s)).strip()
        if t:
            sentences.append(t[:180])
    chains = []
    for ch in raw.get("chains") or []:
        steps = []
        if isinstance(ch, dict) and isinstance(ch.get("steps"), list):
            steps = [str(x).lower() for x in (ch.get("steps") or [])]
        elif isinstance(ch, list):
            steps = [str(x).lower() for x in ch]
        steps = [w for w in steps if WORD_RE.match(w)]
        if len(steps) >= 2:
            chains.append({"steps": steps})
    if not words and not chains and not hearts:
        return None
    title = SAY_SAFE.sub("", str(raw.get("title") or lid)).strip()[:40] or lid
    concept = SAY_SAFE.sub("", str(raw.get("concept") or "")).strip()[:80]
    unit = re.sub(r"[^A-Za-z0-9._-]", "", str(raw.get("unit") or "custom")) or "custom"
    return {
        "id": lid,
        "title": title,
        "concept": concept,
        "unit": unit,
        "words": words,
        "chains": chains,
        "hearts": hearts,
        "sentences": sentences,
    }


def load_catalog() -> dict:
    bundled = load_bundled_catalog()
    overlay = load_overlay()
    lessons = dict(bundled["lessons"])
    for lid, raw in overlay.items():
        lesson = normalize_lesson({**raw, "id": raw.get("id") or lid})
        if lesson:
            lessons[lesson["id"]] = lesson
    units = list(bundled["units"])
    if any((lessons[k].get("unit") == "custom") for k in lessons):
        if not any(u.get("id") == "custom" for u in units if isinstance(u, dict)):
            units.append({"id": "custom", "title": "Our lessons", "blurb": "Homework you add."})
    return {"units": units, "lessons": lessons}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC), **kwargs)

    def log_message(self, fmt: str, *args) -> None:
        print(f"{self.client_address[0]} {fmt % args}", flush=True)

    def log_request(self, code="-", size="-") -> None:
        if self.path != "/api/live" or code not in (200, 204):
            super().log_request(code, size)

    def end_headers(self) -> None:
        if urlparse(self.path).path == "/api/world":
            self.send_header("X-World-Time", str(time.time()))
        if urlparse(self.path).path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _json(self, code: int, obj: object) -> None:
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Letter-Quest-Pin, X-Letter-Quest-Player")
        self.end_headers()

    def _profile(self, required=True):
        key = self.headers.get("X-Letter-Quest-Player")
        if key is None and not required:
            return None, None
        try:
            return PROFILES.resolve(DATA / "profiles.json", key)
        except ValueError as exc:
            raise adventure.ActionError(str(exc)) from exc

    def _account(self):
        raw = self._read_body()
        if raw is None:
            return
        key = self.headers.get("X-Letter-Quest-Player")
        try:
            data = json.loads(raw)
            if not isinstance(data, dict) or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON object.")
            result = PROFILES.handle(DATA / "profiles.json", data, key, self.client_address[0])
            if data.get("type") == "register":
                ROOM.remove_profile(profiles.digest(key))
        except profiles.TryLater as exc:
            self._json(429, {"error": str(exc)})
        except profiles.SignInRequired as exc:
            self._json(401, {"error": str(exc)})
        except ValueError as exc:
            self._json(400, {"error": str(exc)})
        except OSError:
            self._json(500, {"error": "Cannot open or save player profiles."})
        else:
            self._json(200, result)

    def _allow_write(self) -> bool:
        provided = self.headers.get("X-Letter-Quest-Pin")
        if can_write(self.client_address[0], pin=PIN, provided=provided):
            return True
        self._json(403, {"ok": False, "error": "not allowed"})
        return False

    def _read_body(self) -> str | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length < 0 or length > BODY_LIMIT:
            self._json(413, {"ok": False, "error": "too large"})
            return None
        return self.rfile.read(length).decode("utf-8", "replace")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/terrain":
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Content-Length", str(len(terrain.COMPRESSED)))
            self.end_headers()
            self.wfile.write(terrain.COMPRESSED)
            return
        if path == "/api/world":
            try:
                player, account = self._profile(required=False)
                state = adventure.view(adventure.load(DATA / "world.json"), player)
            except profiles.SignInRequired as exc:
                self._json(401, {"error": str(exc)})
                return
            except adventure.ActionError as exc:
                self._json(400, {"error": str(exc)})
                return
            except (OSError, ValueError, TypeError):
                self._json(500, {"error": "Cannot read world.json. Check the save on the server."})
                return
            since = parse_qs(urlparse(self.path).query).get("since", [None])[0]
            if since == str(state["revision"]):
                self.send_response(204)
                self.end_headers()
            elif since is None:
                self._json(200, {"world": state, "rules": adventure.RULES, "pin": bool(PIN), "account": account})
            else:
                self._json(200, state)
            return
        try:
            if path == "/api/health":
                self._json(
                    200,
                    {
                        "ok": True,
                        "words": len(load_words()),
                        "tts": bool(ESPEAK) or reading.available(),
                        "writes": "pin" if PIN else "lan",
                    },
                )
                return
            if path == "/api/words":
                self._json(200, {"words": load_words()})
                return
            if path == "/api/lessons":
                self._json(200, load_catalog())
                return
            if path == "/api/voices":
                self._json(200, {"voices": list_voices()})
                return
        except DataError as exc:
            self._json(500, {"ok": False, "error": str(exc)})
            return
        if path in ("/api/say", "/api/phonics"):
            qs = parse_qs(urlparse(self.path).query)
            voice = (qs.get("v") or qs.get("voice") or [""])[0]
            cues = None
            if path == "/api/phonics":
                word = qs.get("word", [""])[0].lower()
                slot = qs.get("index", ["-1"])[0]
                finish = qs.get("finish", ["0"])[0]
                if (not WORD_RE.fullmatch(word) or finish not in ("0", "1")
                        or not re.fullmatch(r"-1|[0-9]{1,2}", slot)
                        or int(slot) >= len(word) or (slot == "-1" and finish != "1")):
                    self._json(400, {"error": "Choose a letter or a whole word."})
                    return
                try:
                    wav, cues = phonics.render(word, int(slot), finish == "1",
                                              voice if voice in VOICES or voice == "clear" else "teacher",
                                              speak_wav)
                except (ValueError, OSError):
                    wav = None
            else:
                raw = (qs.get("t") or qs.get("text") or [""])[0]
                wav = speak_wav(raw, voice)
            if not wav:
                self.send_error(503, "tts unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            if cues:
                self.send_header("X-Phonics", json.dumps(cues, separators=(",", ":")))
            self.send_header("Content-Length", str(len(wav)))
            self.end_headers()
            self.wfile.write(wav)
            return
        super().do_GET()

    def do_PUT(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/lessons":
            if self._allow_write():
                self._write_lesson()
            return
        if path == "/api/words":
            if self._allow_write():
                self._write_words()
            return
        self.send_error(404)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/profile":
            if self._allow_write():
                self._account()
            return
        if path == "/api/live":
            if self._allow_write():
                self._live()
            return
        if path in ("/api/world", "/api/trade"):
            if not self._allow_write():
                return
            raw = self._read_body()
            if raw is None:
                return
            try:
                action = json.loads(raw)
            except json.JSONDecodeError:
                self._json(400, {"error": "Invalid action."})
                return
            try:
                player, _ = self._profile()
                if path == "/api/trade":
                    if not isinstance(action, dict):
                        raise adventure.ActionError("Invalid trade.")
                    ROOM.trade(DATA / "world.json", player, action)
                    self._json(200, {"ok": True})
                    return
                pose = None
                if isinstance(action, dict) and action.get("type") == "farm":
                    pose = ROOM.position(action.get("token"), player)
                code, state = adventure.perform(DATA / "world.json", action, player, pose)
            except profiles.SignInRequired as exc:
                self._json(401, {"error": str(exc)})
                return
            except adventure.ActionError as exc:
                self._json(400, {"error": str(exc)})
                return
            except (OSError, ValueError, TypeError):
                self._json(500, {"error": "Cannot update world.json. Check the save on the server."})
                return
            if code == 200:
                ROOM.world_changed(state["revision"])
            self._json(code, state)
            return
        if path == "/api/lessons":
            if self._allow_write():
                self._write_lesson()
            return
        if path == "/api/words":
            if self._allow_write():
                self._write_words()
            return
        self.send_error(404)

    def _live(self) -> None:
        raw = self._read_body()
        if raw is None:
            return
        try:
            data = json.loads(raw)
            if not isinstance(data, dict) or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a JSON object.")
            kind = data.get("type")
            if kind == "join":
                player, account = self._profile()
                if account:
                    data["name"] = account["name"]
                token, number = ROOM.join(data, player)
            elif isinstance(data.get("token"), str) and kind in ("move", "leave"):
                if kind == "leave":
                    ROOM.leave(data["token"])
                elif not ROOM.move(data):
                    self._json(410, {"error": "Player has left."})
                    return
                self.send_response(204)
                self.end_headers()
                return
            else:
                raise ValueError("Unknown player action.")
        except profiles.SignInRequired as exc:
            self._json(401, {"error": str(exc)})
            return
        except OSError:
            self._json(500, {"error": "Cannot read player profiles."})
            return
        except multiplayer.RoomFull:
            self._json(409, {"error": "All eight players are here. Waiting for space…"})
            return
        except multiplayer.AlreadyPlaying:
            self._json(409, {"error": "Player already online.", "inUse": True})
            return
        except (adventure.ActionError, ValueError) as exc:
            self._json(400, {"error": str(exc)})
            return
        self._stream_players(ROOM, token, number)

    def _stream_players(self, room, token, number):
        # One authenticated, newline-delimited stream per player on the normal game port.
        self.close_connection = True
        try:
            self.connection.settimeout(6)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Connection", "close")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            version = None
            while packet := room.snapshot(token, version):
                if version is None:
                    packet.update(token=token, you=number)
                version = packet["version"]
                self.wfile.write((json.dumps(packet, separators=(",", ":")) + "\n").encode())
                self.wfile.flush()
        except (ConnectionError, TimeoutError):
            # A closing tab can drop the stream before its leave request arrives.
            return
        finally:
            room.leave(token)

    def do_DELETE(self) -> None:
        path = urlparse(self.path).path
        if not self._allow_write():
            return
        if path == "/api/lessons":
            qs = parse_qs(urlparse(self.path).query)
            lid = re.sub(r"[^A-Za-z0-9._-]", "", (qs.get("id") or [""])[0])
            try:
                with SAVE_LOCK:
                    overlay = load_overlay()
                    if lid and lid in overlay:
                        del overlay[lid]
                        save_overlay(overlay)
                self._json(200, load_catalog())
            except DataError as exc:
                self._json(500, {"ok": False, "error": str(exc)})
            return
        if path != "/api/words":
            self.send_error(404)
            return
        save_words([])
        self._json(200, {"ok": True, "words": []})

    def _write_lesson(self) -> None:
        raw = self._read_body()
        if raw is None:
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self._json(400, {"ok": False, "error": "bad json"})
            return
        lesson = normalize_lesson(data)
        if not lesson:
            self._json(400, {"ok": False, "error": "need an id and some words or a chain"})
            return
        try:
            with SAVE_LOCK:
                overlay = load_overlay()
                overlay[lesson["id"]] = lesson
                save_overlay(overlay)
            self._json(200, {"ok": True, "lesson": lesson, "catalog": load_catalog()})
        except DataError as exc:
            self._json(500, {"ok": False, "error": str(exc)})

    def _write_words(self) -> None:
        raw = self._read_body()
        if raw is None:
            return
        text = raw
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                if isinstance(data.get("words"), list):
                    text = " ".join(str(x) for x in data["words"])
                else:
                    text = str(data.get("text") or "")
            elif isinstance(data, list):
                text = " ".join(str(x) for x in data)
        except json.JSONDecodeError:
            pass
        words = parse_words(text)
        save_words(words)
        self._json(200, {"ok": True, "words": words})


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)

    def stop(_signum, _frame) -> None:
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"Letter Quest  http://{HOST}:{PORT}  data={DATA}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
