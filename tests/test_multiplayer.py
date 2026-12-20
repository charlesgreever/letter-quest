"""Exercise the same streaming protocol two browsers use on the LAN."""
from contextlib import ExitStack
import json
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

import multiplayer
import server


def pose(x=48.5, **extra):
    return dict(x=x, y=9, z=32.5, heading=0, **extra)


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        directory = Path(self.stack.enter_context(TemporaryDirectory()))
        self.stack.enter_context(patch.multiple(server, DATA=directory, ROOM=multiplayer.Room(), PIN="1234"))
        self.http = self.stack.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), server.Handler))
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.addCleanup(self.http.shutdown)

    def post(self, payload, path="/api/live", pin="1234"):
        connection = HTTPConnection(*self.http.server_address, timeout=4)
        self.stack.callback(connection.close)
        connection.request("POST", path, json.dumps(payload), {
            "Content-Type": "application/json", "X-Letter-Quest-Pin": pin,
        })
        return self.stack.enter_context(connection.getresponse())

    def join(self, name):
        stream = self.post(dict(type="join", name=name, pose=pose()))
        self.assertEqual(stream.status, 200)
        self.assertEqual(stream.getheader("Content-Type"), "application/x-ndjson")
        hello = json.loads(stream.readline())
        self.stack.callback(server.ROOM.leave, hello["token"])
        return stream, hello

    def test_two_players_share_movement_gestures_world_edits_and_departures(self):
        first, a = self.join("Scout")
        second, b = self.join("Scout")
        self.assertNotEqual(a["you"], b["you"])
        self.assertNotEqual(a["token"], b["token"])
        arrived = json.loads(first.readline())
        self.assertNotIn("token", arrived)
        self.assertNotIn(a["token"], json.dumps(b))
        self.assertNotIn(b["token"], json.dumps(arrived))
        self.assertEqual([p["name"] for p in arrived["players"]], ["Scout", "Scout 2"])
        self.assertEqual(len({p["slot"] for p in arrived["players"]}), 2)

        update = dict(type="move", token=b["token"], name="Robin", pose=pose(43, wave=1, hit=2, walking=True))
        self.assertEqual(self.post(update).status, 204)
        for stream in (first, second):
            player = json.loads(stream.readline())["players"][1]
            self.assertEqual((player["x"], player["name"], player["wave"], player["hit"]), (43, "Robin", 1, 2))
            self.assertTrue(player["walking"])
        self.assertFalse((server.DATA / "world.json").exists())

        edit = dict(type="build", revision=0, x=48, y=9, z=34, item=8)
        self.assertEqual(self.post(edit, "/api/world").status, 200)
        self.assertEqual(json.loads(first.readline())["revision"], 1)
        self.assertEqual(json.loads(second.readline())["revision"], 1)
        self.assertNotIn("Robin", (server.DATA / "world.json").read_text())

        self.assertEqual(self.post(dict(type="leave", token=b["token"])).status, 204)
        self.assertEqual(len(json.loads(first.readline())["players"]), 1)
        self.assertEqual(second.readline(), b"")
        self.assertEqual(self.post(update).status, 410)

    def test_pin_and_invalid_updates_do_not_change_other_players(self):
        self.assertEqual(self.post(dict(type="join", pose=pose()), pin="").status, 403)
        _, first = self.join("Robin")
        move = dict(type="move", token=first["token"], pose=pose(42))
        self.assertEqual(self.post(move, pin="bad").status, 403)
        self.assertEqual(self.post(dict(move, token="unknown")).status, 410)
        for bad in (pose(-1), pose(96), pose(float("nan")), pose(wave=-1), {}, None):
            self.assertEqual(self.post(dict(move, pose=bad)).status, 400)
        self.assertEqual(self.post(dict(move, name="<b>")).status, 400)
        _, other = self.join("Finch")
        self.assertEqual(other["players"][0]["x"], 48.5)

    def test_lost_tabs_expire_without_clearing_active_players(self):
        now = 0
        room = multiplayer.Room(clock=lambda: now)
        group = [room.join(dict(pose=pose())) for _ in multiplayer.NAMES]
        with self.assertRaises(multiplayer.RoomFull):
            room.join(dict(pose=pose()))
        staying, _ = group[0]
        now = multiplayer.IDLE_SECONDS - 1
        room.move(dict(token=staying, pose=pose()))
        now += 2
        self.assertEqual(len(room.snapshot(staying, None)["players"]), 1)
        self.assertFalse(room.move(dict(token=group[1][0], pose=pose())))
        _, new_id = room.join(dict(pose=pose()))
        self.assertNotIn(new_id, {p[1] for p in group})
