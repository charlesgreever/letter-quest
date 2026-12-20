"""Live island membership. Positions expire and never enter the world save."""
import math
import secrets
import threading
import time
from dataclasses import dataclass

import adventure
import terrain

NAMES = ("Sunny", "Pip", "Fern", "Clover", "Nova", "River", "Maple", "Sky")
IDLE_SECONDS = 15
HEARTBEAT = 3


class RoomFull(Exception):
    pass


class AlreadyPlaying(Exception):
    pass


def read_pose(raw):
    if not isinstance(raw, dict):
        raise ValueError("Missing position.")
    pose = {}
    for key, limit in (("x", terrain.SIZE), ("y", terrain.HEIGHT + terrain.BOTTOM + 4), ("z", terrain.SIZE),
                       ("heading", math.tau)):
        value = raw.get(key)
        low = -math.tau if key == "heading" else terrain.BOTTOM if key == "y" else 0
        if type(value) not in (int, float) or not low <= value < limit:
            raise ValueError("Invalid position.")
        pose[key] = value
    for key in ("hit", "wave"):
        value = raw.get(key, 0)
        if type(value) is not int or not 0 <= value < 2**32:
            raise ValueError("Invalid gesture.")
        pose[key] = value
    pose["walking"] = raw.get("walking") is True
    return pose


def nickname(value):
    if not isinstance(value, str):
        raise ValueError("Invalid nickname.")
    name = " ".join(value.split())
    if len(name) > 16 or any(not (ch.isalnum() or ch in " -") for ch in name):
        raise ValueError("Use up to 16 letters, numbers, spaces or dashes.")
    return name


@dataclass
class Member:
    number: int
    slot: int
    name: str
    pose: dict
    seen: float
    profile: str
    offer: dict | None = None
    result: dict | None = None

    def public(self):
        return dict(id=self.number, slot=self.slot, name=self.name, **self.pose)


class Room:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.changed = threading.Condition()
        self.members = {}
        self.serial = 0
        self.version = 0
        self.revision = 0

    def _notify(self):
        self.version += 1
        self.changed.notify_all()

    def _expire(self):
        cutoff = self.clock() - IDLE_SECONDS
        expired = [k for k, m in self.members.items() if m.seen < cutoff]
        for key in expired:
            self._remove(key)
        if expired:
            self._notify()

    def _name(self, preferred, slot, exclude=None):
        used = {m.name.casefold() for m in self.members.values() if m is not exclude}
        base = preferred or NAMES[slot]
        name = base
        n = 2
        while name.casefold() in used:
            name = f"{base[:14]} {n}"
            n += 1
        return name

    def join(self, data, profile):
        pose = read_pose(data.get("pose"))
        name = nickname(data.get("name", ""))
        with self.changed:
            self._expire()
            if any(m.profile == profile for m in self.members.values()):
                raise AlreadyPlaying
            taken = {m.slot for m in self.members.values()}
            if len(taken) >= len(NAMES):
                raise RoomFull
            slot = next(i for i in range(len(NAMES)) if i not in taken)
            self.serial += 1
            token = secrets.token_urlsafe(24)
            self.members[token] = Member(self.serial, slot, self._name(name, slot), pose, self.clock(), profile)
            self._notify()
            return token, self.serial

    def position(self, token, player):
        with self.changed:
            self._expire()
            member = self.members.get(token) if isinstance(token, str) else None
            if not member or member.profile != player:
                raise adventure.ActionError("Join the island to visit your farm.")
            return member.pose.copy()

    def move(self, data):
        pose = read_pose(data.get("pose"))
        with self.changed:
            self._expire()
            member = self.members.get(data["token"])
            if not member:
                return False
            name = member.name
            if "name" in data:
                name = self._name(nickname(data["name"]), member.slot, member)
            member.seen = self.clock()
            if pose != member.pose or name != member.name:
                member.pose = pose
                member.name = name
                self._notify()
            return True

    def _remove(self, token):
        member = self.members.pop(token)
        if member.offer:
            self._finish(member.offer, "Trade canceled. Your friend left.")

    def remove_profile(self, profile):
        with self.changed:
            for token, member in list(self.members.items()):
                if member.profile == profile:
                    self.leave(token)

    def leave(self, token):
        with self.changed:
            if token in self.members:
                self._remove(token)
                self._notify()

    def _finish(self, offer, message):
        for member in self.members.values():
            if member.offer is offer:
                member.offer = None
                member.result = dict(id=offer['id'], message=message)
        self._notify()

    def _propose(self, path, member, data):
        target = data.get('to')
        peer = next((m for m in self.members.values() if m.number == target), None)
        if type(target) is not int or not peer or peer is member:
            raise adventure.ActionError("Choose another player who is online.")
        if member.offer or peer.offer:
            raise adventure.ActionError("Finish the current trade first.")
        give = adventure.resource(data.get('give'))
        want = adventure.resource(data['want']) if data.get('want') is not None else None
        if want and want['item'] == give['item']:
            raise adventure.ActionError("Ask for a different item or send a gift.")
        adventure.check_balance(adventure.view(adventure.load(path), member.profile), give)
        member.offer = peer.offer = dict(id=secrets.token_hex(12), sender=member.number,
                                         recipient=peer.number, give=give, want=want)
        self._notify()

    def trade(self, path, profile, data):
        # Serialize decisions with departures. Only acceptance takes the save lock,
        # and ordinary world writes release that lock before notifying the room.
        with self.changed:
            self._expire()
            token = data.get('token')
            member = self.members.get(token) if isinstance(token, str) else None
            if not member or member.profile != profile:
                raise adventure.ActionError("Join the island to trade.")
            kind = data.get('type')
            if kind == 'offer':
                self._propose(path, member, data)
                return
            offer = member.offer
            if not offer or data.get('id') != offer['id']:
                raise adventure.ActionError("That offer is no longer open.")
            incoming = member.number == offer['recipient']
            if kind == 'accept' and incoming:
                sender = next(m for m in self.members.values() if m.number == offer['sender'])
                try:
                    self.revision = adventure.exchange(path, sender.profile, profile, offer)
                except adventure.ActionError as exc:
                    self._finish(offer, str(exc))
                    raise
                self._finish(offer, "Trade complete! Check your bag.")
            elif kind == 'decline' and incoming:
                self._finish(offer, "Trade declined.")
            elif kind == 'cancel' and not incoming:
                self._finish(offer, "Trade canceled.")
            else:
                raise adventure.ActionError("You cannot do that with this offer.")

    def world_changed(self, revision):
        with self.changed:
            if revision > self.revision:
                self.revision = revision
                self._notify()

    def snapshot(self, token, previous):
        # Slow clients skip old positions. Never hold the room lock during socket I/O.
        with self.changed:
            self.changed.wait_for(lambda: self.version != previous, timeout=HEARTBEAT)
            self._expire()
            if token not in self.members:
                return None
            member = self.members[token]
            return dict(version=self.version, revision=self.revision,
                        offer=member.offer, result=member.result,
                        players=[m.public() for m in self.members.values()])
