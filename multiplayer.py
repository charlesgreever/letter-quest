"""Live island membership. Positions expire and never enter the world save."""
import math
import secrets
import threading
import time
from dataclasses import dataclass

import terrain

NAMES = ("Sunny", "Pip", "Fern", "Clover", "Nova", "River", "Maple", "Sky")
IDLE_SECONDS = 15
HEARTBEAT = 3


class RoomFull(Exception):
    pass


def read_pose(raw):
    if not isinstance(raw, dict):
        raise ValueError("Missing position.")
    pose = {}
    for key, limit in (("x", terrain.SIZE), ("y", terrain.HEIGHT + 4), ("z", terrain.SIZE),
                       ("heading", math.tau)):
        value = raw.get(key)
        low = -math.tau if key == "heading" else 0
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
            del self.members[key]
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

    def join(self, data):
        pose = read_pose(data.get("pose"))
        name = nickname(data.get("name", ""))
        with self.changed:
            self._expire()
            taken = {m.slot for m in self.members.values()}
            if len(taken) >= len(NAMES):
                raise RoomFull
            slot = next(i for i in range(len(NAMES)) if i not in taken)
            self.serial += 1
            token = secrets.token_urlsafe(24)
            self.members[token] = Member(self.serial, slot, self._name(name, slot), pose, self.clock())
            self._notify()
            return token, self.serial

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

    def leave(self, token):
        with self.changed:
            if self.members.pop(token, None):
                self._notify()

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
            return dict(version=self.version, revision=self.revision,
                        players=[m.public() for m in self.members.values()])
