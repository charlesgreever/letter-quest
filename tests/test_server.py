#!/usr/bin/env python3
"""Public-behavior tests for the Letter Quest server (ENG-04)."""
from __future__ import annotations

import gzip
import importlib
from concurrent.futures import ThreadPoolExecutor
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _load_server(data_dir: Path):
    os.environ["DATA_DIR"] = str(data_dir)
    os.environ.pop("LETTER_QUEST_PIN", None)
    import server as srv

    importlib.reload(srv)
    srv.DATA = data_dir
    srv.WORDS_JSON = data_dir / "words.json"
    srv.WORDS_TXT = data_dir / "words.txt"
    srv.LESSONS_OVERLAY = data_dir / "lessons.json"
    return srv


class ParseAndLessonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = _load_server(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_parse_words_keeps_unique_lowercase_letters_only(self) -> None:
        got = self.srv.parse_words("Sun, SUN!  glum\n42 plug?")
        self.assertEqual(got, ["sun", "glum", "plug"])

    def test_normalize_lesson_requires_id_and_content(self) -> None:
        self.assertIsNone(self.srv.normalize_lesson({"title": "Nope"}))
        self.assertIsNone(self.srv.normalize_lesson({"id": "42b"}))

    def test_normalize_lesson_keeps_a_chain_and_hearts(self) -> None:
        lesson = self.srv.normalize_lesson(
            {
                "id": "39b",
                "title": "Short U <b>Advanced</b>",
                "concept": "short u advanced review",
                "words": ["spun", "plum"],
                "chains": [{"steps": ["glum", "plum", "plug"]}],
                "hearts": ["look"],
                "sentences": ["The cubs are fast."],
            }
        )
        assert lesson is not None
        self.assertEqual(lesson["id"], "39b")
        self.assertNotIn("<", lesson["title"])
        self.assertEqual(lesson["chains"][0]["steps"], ["glum", "plum", "plug"])
        self.assertEqual(lesson["hearts"], ["look"])


class FailClosedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = _load_server(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_corrupt_words_json_is_not_treated_as_an_empty_list(self) -> None:
        self.srv.WORDS_JSON.write_text("{not json", encoding="utf-8")
        with self.assertRaises(self.srv.DataError):
            self.srv.load_words()

    def test_missing_words_file_is_an_empty_list(self) -> None:
        self.assertEqual(self.srv.load_words(), [])

    def test_corrupt_overlay_is_not_treated_as_no_lessons(self) -> None:
        self.srv.LESSONS_OVERLAY.write_text("{nope", encoding="utf-8")
        with self.assertRaises(self.srv.DataError):
            self.srv.load_overlay()


class WriteGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = _load_server(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_lan_can_write_without_a_pin(self) -> None:
        self.assertTrue(self.srv.can_write("127.0.0.1", pin="", provided=None))
        self.assertTrue(self.srv.can_write("192.168.1.95", pin="", provided=None))
        self.assertTrue(self.srv.can_write("10.0.0.4", pin="", provided=None))
        self.assertTrue(self.srv.can_write("172.16.8.2", pin="", provided=None))

    def test_public_ip_cannot_write_without_a_pin(self) -> None:
        self.assertFalse(self.srv.can_write("8.8.8.8", pin="", provided=None))

    def test_pin_is_required_when_set_and_does_not_say_why(self) -> None:
        self.assertTrue(self.srv.can_write("8.8.8.8", pin="secret", provided="secret"))
        self.assertFalse(self.srv.can_write("8.8.8.8", pin="secret", provided="wrong"))
        self.assertFalse(self.srv.can_write("127.0.0.1", pin="secret", provided=None))


class VoiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = _load_server(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_known_voice_maps_to_an_espeak_name(self) -> None:
        self.assertEqual(self.srv.resolve_voice("annie"), "en-us+Annie")

    def test_unknown_or_nasty_voice_falls_back_to_teacher(self) -> None:
        self.assertEqual(self.srv.resolve_voice("hax;rm -rf"), self.srv.resolve_voice("teacher"))
        self.assertEqual(self.srv.resolve_voice(None), self.srv.resolve_voice("teacher"))


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.srv = _load_server(Path(self.tmp.name))
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self.srv.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.httpd.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _json(self, method: str, path: str, body: object | None = None, pin: str | None = None,
              player="a" * 32) -> tuple[int, object]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if player is not None:
            headers["X-Letter-Quest-Player"] = player
        if pin is not None:
            headers["X-Letter-Quest-Pin"] = pin
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=4) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            with err:
                raw = err.read().decode("utf-8", "replace")
            try:
                return err.code, json.loads(raw)
            except json.JSONDecodeError:
                return err.code, raw

    def test_terrain_matches_world_dimensions_and_region_spawns(self) -> None:
        _, snapshot = self._json("GET", "/api/world")
        rules = snapshot["rules"]
        size = rules["size"]
        with urllib.request.urlopen(self.base + "/api/terrain", timeout=4) as resp:
            terrain = gzip.decompress(resp.read())
        self.assertEqual(len(terrain), size * size * rules["height"])
        for region in rules["regions"]:
            pos = region["x"] + size * (region["z"] - size * rules["bottom"])
            self.assertTrue(terrain[pos + 8 * size * size])
            self.assertFalse(any(terrain[pos + 9 * size * size::size * size]))

    def test_world_save_survives_server_reload(self) -> None:
        code, built = self._json("POST", "/api/world", dict(type="build", x=48, y=9, z=34, item=8, revision=0))
        self.assertEqual(code, 200)
        self.assertEqual(built["inventory"]["8"], 7)
        self.assertEqual(list(built["edits"].values()), [8])
        self.srv = _load_server(Path(self.tmp.name))
        self.assertEqual(self._json("GET", "/api/world")[1]["world"], built)
        code, mined = self._json("POST", "/api/world", dict(type="mine", x=48, y=9, z=34, revision=1))
        self.assertEqual(code, 200)
        self.assertEqual(mined["edits"], {})
        self.assertEqual(mined["inventory"]["8"], 8)
        with urllib.request.urlopen(self.base + "/api/world?since=2", timeout=4) as resp:
            self.assertEqual(resp.status, 204)

    def test_simultaneous_devices_do_not_duplicate_drops(self) -> None:
        action = dict(type="mine", x=48, y=8, z=34, revision=0)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self._json("POST", "/api/world", action), range(2)))
        self.assertEqual(sorted(code for code, _ in results), [200, 409])
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual(results[0][1]["inventory"]["2"], 9)

    def test_orders_pay_once_and_never_charge_for_missing_materials(self) -> None:
        revision = 0
        def submit(kind, expected=200, **fields):
            nonlocal revision
            action = dict(type=kind, revision=revision, **fields)
            code, state = self._json("POST", "/api/world", action)
            self.assertEqual(code, expected, state)
            if code == 200:
                revision = state["revision"]
            return state

        for y in (9, 10):
            submit("mine", x=35, y=y, z=40)
            submit("craft", item=8)
        submit("deliver", 400, item="bridge")
        for x in (47, 48, 49):
            submit("mine", x=x, y=5, z=34)
        delivered = submit("deliver", item="bridge")
        self.assertEqual(delivered["coins"], 30)
        self.assertEqual(delivered["inventory"]["8"], 2)
        self.assertEqual(delivered["inventory"]["3"], 0)
        submit("deliver", 400, item="bridge")
        self.assertEqual(self._json("GET", "/api/world")[1]["world"], delivered)

    def test_earn_trade_craft_upgrade_and_unlock_regions(self) -> None:
        def act(kind, expected=200, **fields):
            code, before = self._json("GET", "/api/world")
            self.assertEqual(code, 200)
            action = dict(type=kind, revision=before["world"]["revision"], **fields)
            code, result = self._json("POST", "/api/world", action)
            self.assertEqual(code, expected, result)
            if expected != 200:
                self.assertEqual(self._json("GET", "/api/world")[1], before)
            return result

        act("mine", 400, x=19, y=8, z=44)
        act("buy", 400, item=4)
        act("craft", 400, item=9)
        act("upgrade", 400, item="pick")
        act("mine", x=35, y=9, z=40)
        self.assertEqual(act("craft", item=8)["inventory"]["8"], 11)
        self.assertEqual(act("sell", item=8)["coins"], 1)
        act("word", word="map")
        self.assertEqual(act("buy", item=4)["inventory"]["4"], 1)
        act("word", word="lamp")
        act("word", word="cave")
        self.assertEqual(act("upgrade", item="pick")["gear"], ["pick"])
        act("upgrade", 400, item="pick")
        act("mine", x=19, y=8, z=44)
        act("mine", 400, x=77, y=8, z=44)
        for word in ["sun", "fun", "run", "ran"]:
            act("word", word=word)
        act("mine", x=77, y=8, z=44)
        self.assertIn("boots", act("upgrade", item="boots")["gear"])

    def test_personal_rewards_survive_reload_and_conflicts_only_return_your_bag(self):
        other = 'b' * 32
        for rev in range(3):
            _, first = self._json("POST", "/api/world", dict(type="word", word="cat", revision=rev))
        self.assertEqual(first["coins"], 18)
        code, second = self._json("POST", "/api/world", dict(type="buy", item=2, revision=0), player=other)
        self.assertEqual(code, 409)
        self.assertEqual(second["coins"], 0)
        self.assertEqual(second["words"], 3)
        self.assertNotIn("players", second)
        self.assertEqual(self._json("POST", "/api/world", dict(type="buy", item=2, revision=3), player=other)[0], 400)
        _, built = self._json("POST", "/api/world", dict(type="build", x=19, y=9, z=44, item=8, revision=3),
                              player=other)
        self.assertEqual(built["inventory"]["8"], 7)
        self.assertTrue(built["edits"])
        _, first = self._json("GET", "/api/world?since=3")
        self.assertEqual(first["edits"], built["edits"])
        self.assertEqual(first["inventory"]["8"], 8)
        _, upgraded = self._json("POST", "/api/world", dict(type="upgrade", item="pick", revision=4))
        self.assertEqual(upgraded["coins"], 6)
        self.assertNotIn('a' * 32, (Path(self.tmp.name) / 'world.json').read_text())
        self.assertEqual(self._json("GET", "/api/world")[1]["world"], upgraded)
        second = self._json("GET", "/api/world", player=other)[1]["world"]
        self.assertEqual(second["gear"], ["pick"])
        self.assertEqual(second["inventory"]["8"], 7)
        self.assertEqual(second["coins"], 0)
        self.assertNotIn("players", second)

    def test_world_writes_require_a_well_formed_player(self):
        for player in (None, "Sunny", "f" * 31, "g" * 32):
            code, _ = self._json("POST", "/api/world", dict(type="word", word="cat", revision=0), player=player)
            self.assertEqual(code, 400)
        self.assertFalse((Path(self.tmp.name) / 'world.json').exists())

    def test_old_world_moves_to_one_finite_shared_chest(self):
        old = dict(revision=4, words=3, inventory={"4": 1}, coins=18, edits={"55": 2}, gear=["pick"], delivered=[])
        path = Path(self.tmp.name) / "world.json"
        path.write_text(json.dumps(old))
        view = self._json("GET", "/api/world")[1]["world"]
        self.assertEqual(view["chest"], dict(coins=18, inventory={"4": 1}))
        self.assertEqual(view["coins"], 0)
        self.assertEqual(json.loads(path.read_text()), old)
        action = dict(type="withdraw", item="coins", amount=9, revision=4)
        code, first = self._json("POST", "/api/world", action)
        self.assertEqual((code, first["coins"], first["chest"]["coins"]), (200, 9, 9))
        other = "b" * 32
        self.assertEqual(self._json("POST", "/api/world", action, player=other)[0], 409)
        self.assertEqual(self._json("POST", "/api/world", dict(action, revision=5, amount=10))[0], 400)
        _, second = self._json("POST", "/api/world", dict(action, revision=5), player=other)
        self.assertEqual(second["coins"], 9)
        _, first = self._json("POST", "/api/world", dict(action, revision=6, item=4, amount=1))
        self.assertEqual(first["inventory"]["4"], 1)
        self.assertIsNone(first["chest"])
        self.assertEqual(first["edits"], {str(self.srv.terrain.index(55, 0, 0)): 2})
        self.assertEqual(first["words"], 3)
        self.assertEqual(first["gear"], ["pick"])
        self.assertEqual(self._json("POST", "/api/world", dict(action, revision=7))[0], 400)

    def test_register_existing_player_login_on_new_device_logout_and_restart(self):
        guest = "a" * 32
        self._json("POST", "/api/world", dict(type="word", word="red", revision=0))
        _, bag = self._json("POST", "/api/world", dict(type="sell", item=8, revision=1))
        sign = dict(type="register", login="Red Fox", pin="0876")
        code, saved = self._json("POST", "/api/profile", sign)
        self.assertEqual(code, 200)
        self.assertEqual(self._json("GET", "/api/world", player=guest)[0], 401)
        self.assertEqual(self._json("POST", "/api/profile", dict(sign, login="Other"))[0], 401)
        self.assertEqual(self._json("POST", "/api/profile", dict(sign, login="RED fox"), player="b"*32)[0], 400)
        session = saved["session"]
        self.assertEqual(self._json("GET", "/api/world", player=session)[1]["world"], bag)
        changed = self._json("POST", "/api/profile", dict(type="rename", name="Scout"), player=session)[1]
        self.assertEqual(changed["account"], dict(name="Scout", login="Red Fox"))
        db = (Path(self.tmp.name) / "profiles.json").read_text()
        for secret in [guest, session, '"0876"']:
            self.assertNotIn(secret, db)
        self.assertEqual(self._json("POST", "/api/profile", dict(type="logout"), player=session)[0], 200)
        self.assertEqual(self._json("GET", "/api/world", player=session)[0], 401)
        self.srv = _load_server(Path(self.tmp.name))
        login = dict(sign, type="login", login="red FOX")
        self.assertEqual(self._json("POST", "/api/profile", dict(login, pin="0000"), player=None)[0], 401)
        code, other = self._json("POST", "/api/profile", login, player=None)
        self.assertEqual(code, 200)
        self.assertNotEqual(other["session"], session)
        snapshot = self._json("GET", "/api/world", player=other["session"])[1]
        self.assertEqual(snapshot["world"], bag)
        self.assertEqual(snapshot["account"], changed["account"])
        self.assertNotIn("verifier", json.dumps(snapshot))
        self.assertIsNone(self._json("GET", "/api/world", player=None)[1]["account"])
        self.assertEqual(self._json("GET", "/api/world", player="b"*32)[1]["world"]["coins"], 0)

    def test_profile_validation_family_pin_and_throttling(self):
        self.srv.PIN = "5678"
        sign = dict(type="register", login="Robin", pin="1234")
        self.assertEqual(self._json("POST", "/api/profile", sign)[0], 403)
        for bad in [dict(login=""), dict(login="<a>"), dict(pin=4123), dict(pin="123"), dict(pin="abcd")]:
            self.assertEqual(self._json("POST", "/api/profile", dict(sign, **bad), pin="5678")[0], 400)
        for i in range(7):
            code, _ = self._json("POST", "/api/profile", dict(sign, type="login"), pin="5678")
            self.assertEqual(code, 401 if i < 6 else 429)

    def test_broken_profiles_cannot_unlock_guest_access_or_be_replaced(self):
        path = Path(self.tmp.name) / 'profiles.json'
        path.write_text('{bad')
        self.assertEqual(self._json("GET", "/api/world")[0], 500)
        sign = dict(type="register", login="Robin", pin="1234")
        self.assertEqual(self._json("POST", "/api/profile", sign)[0], 500)
        self.assertEqual(path.read_text(), '{bad')

    def test_bad_actions_leave_world_unchanged(self) -> None:
        before = self._json("GET", "/api/world")
        for action in [dict(type="word", word=""), dict(type="sell", item=3),
                       dict(type="mine", x=-1, y=8, z=4), dict(type="mine", x=48, y=self.srv.terrain.BOTTOM, z=34),
                       dict(type="build", x=48, y=8, z=34, item=2),
                       dict(type="build", x=48, y=9, z=34, item=11)]:
            with self.subTest(action=action):
                code, _ = self._json("POST", "/api/world", dict(action, revision=0))
                self.assertEqual(code, 400)
        self.assertEqual(self._json("GET", "/api/world"), before)

    def test_world_updates_require_configured_pin(self) -> None:
        self.srv.PIN = "1234"
        action = dict(type="word", word="cat", revision=0)
        self.assertEqual(self._json("POST", "/api/world", action)[0], 403)
        self.assertEqual(self._json("POST", "/api/world", action, pin="1234")[0], 200)

    def test_broken_world_is_never_silently_replaced(self) -> None:
        path = Path(self.tmp.name) / "world.json"
        for contents in ["{bad", "{}", "[]"]:
            path.write_text(contents)
            self.assertEqual(self._json("GET", "/api/world")[0], 500)
            self.assertEqual(self._json("POST", "/api/world", dict(type="word", word="hi", revision=0))[0], 500)
            self.assertEqual(path.read_text(), contents)

    def test_health_reports_tts_flag(self) -> None:
        code, body = self._json("GET", "/api/health")
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        self.assertIn("tts", body)

    def test_voices_list_includes_teacher_and_annie(self) -> None:
        code, body = self._json("GET", "/api/voices")
        self.assertEqual(code, 200)
        ids = [v["id"] for v in body["voices"]]
        self.assertIn("teacher", ids)
        self.assertIn("annie", ids)

    def test_phonics_validates_pickup_and_returns_audio_with_tile_ranges(self):
        for query in ("word=cat&index=3", "word=c%40t&index=0", "word=cat&index=-1",
                      "word=cat&index=bad", "word=cat&index=0&finish=maybe", "word=catastrophist&index=1"):
            code, _ = self._json("GET", "/api/phonics?" + query)
            self.assertEqual(code, 400, query)
        from unittest.mock import patch
        speech = (ROOT / "phonics_data" / "M.wav").read_bytes()
        with patch.object(self.srv, 'speak_wav', return_value=speech):
            with urllib.request.urlopen(self.base + "/api/phonics?word=Sheep&index=3&finish=1&v=clear") as r:
                self.assertEqual(r.headers['Content-Type'], 'audio/wav')
                self.assertEqual(r.read()[:4], b'RIFF')
                cues = json.loads(r.headers['X-Phonics'])
                self.assertEqual([c[1:] for c in cues], [
                    [3, 4, 'name'], [2, 4, 'team'], [2, 4, 'sound'],
                    [0, 2, 'blend'], [2, 4, 'blend'], [4, 5, 'blend'], [0, 5, 'word'],
                ])
        self.assertFalse((Path(self.tmp.name) / 'world.json').exists())

    def test_post_lesson_then_get_catalog_includes_it(self) -> None:
        code, body = self._json(
            "POST",
            "/api/lessons",
            {
                "id": "42b",
                "title": "Test Add",
                "words": ["sun", "bug"],
                "chains": [{"steps": ["sun", "run"]}],
                "hearts": ["was"],
            },
        )
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])
        code, cat = self._json("GET", "/api/lessons")
        self.assertEqual(code, 200)
        self.assertIn("42b", cat["lessons"])
        self.assertEqual(cat["lessons"]["42b"]["words"], ["sun", "bug"])

    def test_delete_custom_lesson_removes_only_that_id(self) -> None:
        self._json("POST", "/api/lessons", {"id": "99z", "words": ["cat"]})
        code, cat = self._json("DELETE", "/api/lessons?id=99z")
        self.assertEqual(code, 200)
        self.assertNotIn("99z", cat["lessons"])

    def test_put_unknown_path_is_not_a_word_save(self) -> None:
        code, _ = self._json("PUT", "/api/nope", {"words": ["sun"]})
        self.assertEqual(code, 404)
        self.assertEqual(self.srv.load_words(), [])

    def test_oversized_body_is_rejected(self) -> None:
        code, body = self._json("POST", "/api/lessons", {"id": "x", "words": ["aa"] * 20000})
        self.assertEqual(code, 413)
        self.assertFalse(body["ok"])


if __name__ == "__main__":
    unittest.main()
