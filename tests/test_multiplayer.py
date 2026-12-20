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

import adventure
import multiplayer
import server


A, B, C = ("a" * 32, "b" * 32, "c" * 32)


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

    def post(self, payload, path="/api/live", pin="1234", player=A):
        connection = HTTPConnection(*self.http.server_address, timeout=4)
        self.stack.callback(connection.close)
        connection.request("POST", path, json.dumps(payload), {
            "Content-Type": "application/json", "X-Letter-Quest-Pin": pin, "X-Letter-Quest-Player": player,
        })
        return self.stack.enter_context(connection.getresponse())

    def join(self, name, player=A):
        stream = self.post(dict(type="join", name=name, pose=pose()), player=player)
        self.assertEqual(stream.status, 200)
        self.assertEqual(stream.getheader("Content-Type"), "application/x-ndjson")
        hello = json.loads(stream.readline())
        self.stack.callback(server.ROOM.leave, hello["token"])
        return stream, hello

    def test_two_players_share_movement_gestures_world_edits_and_departures(self):
        first, a = self.join("Scout")
        second, b = self.join("Scout", B)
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

    def test_gardens_follow_the_connected_profile_and_share_only_public_changes(self):
        _, a = self.join("Scout")
        second, b = self.join("Robin", B)
        start = dict(type="farm", task="starter", revision=0)
        self.assertEqual(self.post(start, "/api/world").status, 400)
        self.assertEqual(self.post(dict(start, token=b["token"]), "/api/world").status, 400)
        response = self.post(dict(start, token=a["token"]), "/api/world")
        self.assertEqual(response.status, 200)
        self.assertGreater(float(response.getheader("X-World-Time")), 0)
        self.assertEqual(json.loads(second.readline())["revision"], 1)
        plant = dict(type="farm", task="plant", token=a["token"], revision=1,
                     x=48, y=8, z=33, kind="wheat")
        self.assertEqual(self.post(plant, "/api/world").status, 200)
        self.assertEqual(json.loads(second.readline())["revision"], 2)
        self.assertEqual(self.post(plant, "/api/world").status, 409)
        other = self.world(B)
        key, plot = next(iter(other["farm"]["plots"].items()))
        self.assertFalse(plot["mine"])
        self.assertNotIn("owner", plot)
        self.assertTrue(other["farm"]["starter"])
        self.assertNotIn("32", other["inventory"])
        water = dict(type="farm", task="water", token=b["token"], revision=2, id=key)
        self.assertEqual(self.post(water, "/api/world", player=B).status, 200)
        self.assertTrue(self.world(A)["farm"]["plots"][key]["watered"])

    def test_pin_and_invalid_updates_do_not_change_other_players(self):
        self.assertEqual(self.post(dict(type="join", pose=pose()), pin="").status, 403)
        _, first = self.join("Robin")
        move = dict(type="move", token=first["token"], pose=pose(42))
        self.assertEqual(self.post(move, pin="bad").status, 403)
        self.assertEqual(self.post(dict(move, token="unknown")).status, 410)
        for bad in (pose(-1), pose(server.terrain.SIZE), pose(float("nan")), pose(wave=-1), {}, None):
            self.assertEqual(self.post(dict(move, pose=bad)).status, 400)
        self.assertEqual(self.post(dict(move, name="<b>")).status, 400)
        _, other = self.join("Finch", B)
        self.assertEqual(other["players"][0]["x"], 48.5)

    def test_lost_tabs_expire_without_clearing_active_players(self):
        now = 0
        room = multiplayer.Room(clock=lambda: now)
        group = [room.join(dict(pose=pose()), name) for name in multiplayer.NAMES]
        with self.assertRaises(multiplayer.RoomFull):
            room.join(dict(pose=pose()), "another")
        staying, _ = group[0]
        now = multiplayer.IDLE_SECONDS - 1
        room.move(dict(token=staying, pose=pose()))
        now += 2
        self.assertEqual(len(room.snapshot(staying, None)["players"]), 1)
        self.assertFalse(room.move(dict(token=group[1][0], pose=pose())))
        _, new_id = room.join(dict(pose=pose()), "another")
        self.assertNotIn(new_id, {p[1] for p in group})

    def world(self, player):
        connection = HTTPConnection(*self.http.server_address, timeout=4)
        self.stack.callback(connection.close)
        connection.request("GET", "/api/world", headers={"X-Letter-Quest-Player": player})
        with connection.getresponse() as response:
            return json.load(response)["world"]

    def trade(self, who, player, kind, **terms):
        payload = dict(type=kind, token=who["token"], **terms)
        with self.post(payload, "/api/trade", player=player) as response:
            return response.status

    def test_private_trade_is_atomic_and_only_recipient_can_accept_once(self):
        _, a = self.join("Fox")
        _, b = self.join("Fox", B)
        _, c = self.join("Robin", C)
        self.post(dict(type="word", word="cat", revision=0), "/api/world", player=B).read()
        terms = dict(to=b["you"], give=dict(item=8, amount=3), want=dict(item="coins", amount=5))
        self.assertEqual(self.trade(a, A, "offer", **terms), 200)
        offer = server.ROOM.snapshot(b["token"], None)["offer"]
        self.assertEqual(offer["give"], terms["give"])
        self.assertIsNone(server.ROOM.snapshot(c["token"], None)["offer"])
        self.assertNotIn(A, json.dumps(server.ROOM.snapshot(b["token"], None)))
        self.assertEqual(self.world(B)["coins"], 6)
        self.assertEqual(self.world(A)["inventory"]["8"], 8)
        for who, player in [(a, A), (b, A), (c, C)]:
            self.assertEqual(self.trade(who, player, "accept", id=offer["id"]), 400)
        self.assertEqual(self.trade(b, B, "accept", id="old"), 400)
        self.assertEqual(self.trade(b, B, "accept", id=offer["id"], give=dict(item=8, amount=8)), 200)
        self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 400)
        self.assertEqual(server.ROOM.snapshot(c["token"], None)["revision"], 2)
        self.assertIsNone(server.ROOM.snapshot(a["token"], None)["offer"])
        self.post(dict(type="leave", token=b["token"])).read()
        self.join("New name", B)
        for player, coins, planks in [(A, 5, 5), (B, 1, 11), (C, 0, 8)]:
            saved = self.world(player)
            self.assertEqual((saved["coins"], saved["inventory"]["8"]), (coins, planks))
            self.assertEqual((saved["words"], saved["revision"]), (1, 2))
            self.assertNotIn("players", saved)

    def test_decline_cancel_and_departure_never_move_items(self):
        _, a = self.join("Fox")
        _, b = self.join("Bear", B)
        for how in ("decline", "cancel", "leave"):
            self.assertEqual(self.trade(a, A, "offer", to=b["you"], give=dict(item=8, amount=8)), 200)
            offer = server.ROOM.snapshot(b["token"], None)["offer"]
            self.assertEqual(self.trade(b, B, "cancel", id=offer["id"]), 400)
            if how == "leave":
                self.post(dict(type="leave", token=a["token"])).read()
            elif how == "decline":
                self.assertEqual(self.trade(b, B, how, id=offer["id"]), 200)
            else:
                self.assertEqual(self.trade(a, A, how, id=offer["id"]), 200)
            self.assertIsNone(server.ROOM.snapshot(b["token"], None)["offer"])
            self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 400)
            self.assertEqual(self.world(B)["revision"], 0)

    def test_spent_or_missing_items_abort_both_sides(self):
        _, a = self.join("Fox")
        _, b = self.join("Bear", B)
        for who in [A, B]:
            give, want = dict(item=8, amount=8), dict(item=2, amount=8)
            self.assertEqual(self.trade(a, A, "offer", to=b["you"], give=give if who == A else want,
                                        want=want if who == A else give), 200)
            offer = server.ROOM.snapshot(b["token"], None)["offer"]
            self.post(dict(type="sell", item=8, revision=self.world(who)["revision"]), "/api/world", player=who).read()
            before = [self.world(A), self.world(B)]
            self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 400)
            self.assertEqual([self.world(A), self.world(B)], before)
            self.assertIsNone(server.ROOM.snapshot(a["token"], None)["offer"])

    def test_trade_rejects_invalid_items_amounts_players_and_pin(self):
        _, a = self.join("Fox")
        _, b = self.join("Bear", B)
        self.assertEqual(self.post(dict(type="join", pose=pose()), player=B).status, 409)
        self.assertEqual(self.post(dict(type="offer"), "/api/trade", pin="").status, 403)
        for raw in [None, [], {}, dict(item=0, amount=1), dict(item=7, amount=1), dict(item=True, amount=2),
                    dict(item=8, amount=False), dict(item=2, amount=0), dict(item=8, amount=-1),
                    dict(item=8, amount=9), dict(item=2, amount=1.5), dict(item="coins", amount=1)]:
            self.assertEqual(self.trade(a, A, "offer", to=b["you"], give=raw), 400)
        for target in [a["you"], 500, True]:
            self.assertEqual(self.trade(a, A, "offer", to=target, give=dict(item=8, amount=1)), 400)
        self.assertEqual(self.world(A)["revision"], 0)

    def test_failed_save_preserves_both_bags_and_offer_can_retry_as_gift(self):
        _, a = self.join("Fox")
        _, b = self.join("Bear", B)
        self.assertEqual(self.trade(a, A, "offer", to=b["you"], give=dict(item=2, amount=4)), 200)
        offer = server.ROOM.snapshot(b["token"], None)["offer"]
        with patch.object(adventure, "atomic_write", side_effect=OSError):
            self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 500)
        self.assertEqual([self.world(p)["inventory"]["2"] for p in [A, B]], [8, 8])
        self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 200)
        self.assertEqual([self.world(p)["inventory"]["2"] for p in [A, B]], [4, 12])

    def test_timed_out_offer_cannot_reach_a_replacement_player(self):
        now = 0
        server.ROOM.clock = lambda: now
        _, a = self.join("Fox")
        _, b = self.join("Bear", B)
        self.assertEqual(self.trade(a, A, "offer", to=b["you"], give=dict(item=2, amount=4)), 200)
        offer = server.ROOM.snapshot(b["token"], None)["offer"]
        now = multiplayer.IDLE_SECONDS - 1
        server.ROOM.move(dict(token=b["token"], pose=pose()))
        now += 2
        _, c = self.join("Fox", C)
        self.assertIsNone(c["offer"])
        self.assertIsNone(server.ROOM.snapshot(b["token"], None)["offer"])
        self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 400)
        self.assertEqual(self.world(B)["revision"], 0)

    def test_signed_in_players_can_trade_and_recover_the_result_on_another_device(self):
        def session(name, key, kind):
            data = dict(type=kind, login=name, pin="3141")
            with self.post(data, "/api/profile", player=key) as response:
                self.assertEqual(response.status, 200)
                return json.load(response)["session"]

        first = session("Ivy", A, "register")
        second = session("Mint", B, "register")
        _, a = self.join("Other name", first)
        _, b = self.join("", second)
        self.assertEqual([p["name"] for p in b["players"]], ["Ivy", "Mint"])
        self.assertNotIn(first, json.dumps(b))
        self.assertEqual(self.trade(a, first, "offer", to=b["you"], give=dict(item=8, amount=2)), 200)
        offer = server.ROOM.snapshot(b["token"], None)["offer"]
        self.assertEqual(self.trade(b, B, "accept", id=offer["id"]), 401)
        self.assertEqual(self.trade(b, second, "accept", id=offer["id"]), 200)
        self.assertEqual(self.world(session("Mint", C, "login"))["inventory"]["8"], 10)
        self.assertEqual(self.world(first)["inventory"]["8"], 6)
