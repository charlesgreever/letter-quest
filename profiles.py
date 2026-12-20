"""Household player logins. World saves keep the same bag ID after registration."""
import hashlib
import hmac
import json
import re
import secrets
import threading
import time

from adventure import atomic_write
from multiplayer import nickname


class SignInRequired(Exception):
    pass


class TryLater(Exception):
    pass


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def verifier(pin, salt):
    return hashlib.pbkdf2_hmac('sha256', pin.encode(), bytes.fromhex(salt), 600_000).hex()


def read(path):
    try:
        return _read(path)
    except (ValueError, TypeError) as exc:
        raise OSError("Invalid profiles file") from exc


def _read(path):
    if not path.exists():
        return {}
    records = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(records, dict):
        raise ValueError("Invalid profiles file")
    for player, record in records.items():
        if not (re.fullmatch('[a-f0-9]{64}', player) and isinstance(record, dict)
                and nickname(record.get('login')) and nickname(record.get('name'))
                and re.fullmatch('[a-f0-9]{32}', record.get('salt', ''))
                and re.fullmatch('[a-f0-9]{64}', record.get('verifier', ''))):
            raise ValueError("Invalid profile")
    return records


def public(account):
    return dict(login=account['login'], name=account['name']) if account else None


class Profiles:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.sessions = {}
        self.failures = {}

    def resolve(self, path, key):
        if not key or not re.fullmatch('[a-f0-9]{32}([a-f0-9]{32})?', key):
            raise ValueError("Reload the game to select a player.")
        with self.lock:
            records = read(path)
            if len(key) == 32:
                player = digest(key)
                if player not in records:
                    return player, None
            else:
                player, expires = self.sessions.get(digest(key), (None, 0))
                if self.clock() < expires and player in records:
                    return player, public(records[player])
        raise SignInRequired("Sign in again to open this bag.")

    def _session(self, player, account):
        now = self.clock()
        self.sessions = {k: v for k, v in self.sessions.items() if v[1] > now}
        token = secrets.token_hex(32)
        self.sessions[digest(token)] = player, now + 86400
        return dict(session=token, account=public(account))

    def handle(self, path, data, key, address):
        kind = data.get('type')
        if kind in ('logout', 'rename'):
            player, account = self.resolve(path, key)
            if not account:
                raise SignInRequired("Log in first.")
            with self.lock:
                if kind == 'logout':
                    self.sessions.pop(digest(key), None)
                    return dict(ok=True)
                records = read(path)
                records[player]['name'] = nickname(data.get('name')) or account['login']
                atomic_write(path, json.dumps(records))
                return dict(account=public(records[player]))
        if kind not in ('register', 'login'):
            raise ValueError("Choose Log in or Create login.")
        login, pin = nickname(data.get('login')), data.get('pin')
        if not login or not isinstance(pin, str) or not re.fullmatch('[0-9]{4,8}', pin):
            raise ValueError("Enter a player name and a 4 to 8 digit PIN.")
        if kind == 'register' and not re.fullmatch('[a-f0-9]{32}', key or ''):
            raise ValueError("Choose a local player first.")
        with self.lock:
            now = self.clock()
            recent = [t for t in self.failures.get(address, []) if t > now - 60]
            if len(recent) >= 6:
                raise TryLater("Too many tries. Wait one minute and try again.")
            records = read(path)
            match = next((p for p, r in records.items() if r['login'].casefold() == login.casefold()), None)
            if kind == 'register':
                if match:
                    raise ValueError("That login is taken. Sign in or use a different name.")
                player = digest(key)
                if player in records:
                    raise SignInRequired("This player already has a login.")
                salt = secrets.token_hex(16)
                records[player] = dict(login=login, name=login, salt=salt, verifier=verifier(pin, salt))
                atomic_write(path, json.dumps(records))
                return self._session(player, records[player])
            account = records.get(match, {})
            attempt = verifier(pin, account.get('salt', '00' * 16))
            if not hmac.compare_digest(attempt, account.get('verifier', '')):
                self.failures[address] = recent + [now]
                raise SignInRequired("Check your player name and PIN.")
            return self._session(match, account)
