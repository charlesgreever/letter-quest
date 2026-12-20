"""Shared island actions. A revision covers the terrain, wallet and inventory together."""
import json
import os
import re
import tempfile
import threading
from pathlib import Path

from terrain import (AIR, AMBER, BASE, BOARD, BRICK, CRYSTAL, DIRT, GLASS, GRASS, HEIGHT,
                     LOG, MATERIALS, PATH, REGIONS, ROCK, SIZE, TEAL, WATER, index, region)

LOCK = threading.Lock()
# Coins received for one block. Buying one always costs more than selling it.
PRICES = {DIRT: 1, LOG: 3, ROCK: 2, BOARD: 1, BRICK: 3, GLASS: 6, AMBER: 10, CRYSTAL: 15, TEAL: 5}
CRAFTS = [
    dict(item=BOARD, count=3, needs={LOG: 1}),
    dict(item=BRICK, count=2, needs={ROCK: 2, DIRT: 2}),
    dict(item=GLASS, count=2, needs={AMBER: 1, ROCK: 1}),
    dict(item=TEAL, count=4, needs={CRYSTAL: 1, BOARD: 1, ROCK: 2}),
]
GEAR = {
    "pick": dict(name="Long pick", words=2, price=12, description="Mine and build two blocks farther"),
    "boots": dict(name="Trail boots", words=5, price=22, description="Walk faster and jump higher"),
}
ORDERS = {
    "bridge": dict(name="Repair the bridge", words=0, needs={BOARD: 12, ROCK: 3}, reward=30),
    "lamps": dict(name="Light the village", words=3, needs={GLASS: 4, LOG: 3}, reward=50),
    "roof": dict(name="Supply the mountain lodge", words=7, needs={TEAL: 8, BRICK: 6}, reward=80),
}
MARKET_UNLOCKS = {AMBER: 3, GLASS: 3, CRYSTAL: 7, TEAL: 7}
WORD_COINS = 6
RULES = dict(size=SIZE, height=HEIGHT, materials=MATERIALS, prices=PRICES, crafts=CRAFTS,
             gear=GEAR, regions=REGIONS, reward=WORD_COINS, orders=ORDERS, marketUnlocks=MARKET_UNLOCKS)


class ActionError(Exception):
    pass


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False)
    try:
        with temp:
            temp.write(text)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def load(path):
    if not path.exists():
        return dict(revision=0, words=0, coins=0, inventory={str(DIRT): 8, str(BOARD): 8},
                    gear=[], delivered=[], edits={})
    state = json.loads(path.read_text(encoding='utf-8'))
    def count(n):
        return type(n) is int and n >= 0
    def block(n):
        return count(n) and n < len(MATERIALS)
    if not (isinstance(state, dict) and all(count(state.get(k)) for k in ('revision', 'words', 'coins'))
            and isinstance(state.get('gear'), list) and all(g in GEAR for g in state['gear'])
            and isinstance(state.get('delivered'), list) and all(k in ORDERS for k in state['delivered'])
            and isinstance(state.get('inventory'), dict) and isinstance(state.get('edits'), dict)
            and all(block(int(k)) and count(v) for k, v in state['inventory'].items())
            and all(0 <= int(k) < len(BASE) and block(v) for k, v in state['edits'].items())):
        raise ValueError("Invalid world save")
    return state


def change_count(state, item, delta):
    inventory = state['inventory']
    key = str(item)
    amount = inventory.get(key, 0) + delta
    if amount < 0:
        raise ActionError("Collect more " + MATERIALS[item][0].lower() + " first.")
    inventory[key] = amount


def spend(state, price):
    if state['coins'] < price:
        raise ActionError("Earn more coins first.")
    state['coins'] -= price


def edit_block(state, action):
    x, y, z = (action.get(k) for k in 'xyz')
    if (not all(type(v) is int for v in (x, y, z))
            or not (0 <= x < SIZE and 0 < y < HEIGHT-2 and 0 <= z < SIZE)):
        raise ActionError("Out of bounds.")
    if state['words'] < region(x)['words']:
        raise ActionError("Spell more words to unlock this area.")
    key = index(x, y, z)
    edits = state['edits']
    old = edits.get(str(key), BASE[key])
    if action['type'] == 'mine':
        if old in (AIR, WATER):
            raise ActionError("Choose a solid block.")
        change_count(state, DIRT if old in (GRASS, PATH) else old, 1)
        new = AIR
    else:
        new = action.get('item')
        if type(new) is not int or new in (AIR, WATER) or not 0 < new < len(MATERIALS):
            raise ActionError("Choose a building block.")
        if old not in (AIR, WATER):
            raise ActionError("That spot is full.")
        change_count(state, new, -1)
    if new == BASE[key]:
        edits.pop(str(key), None)
    else:
        edits[str(key)] = new


def transact(state, action):
    kind, item = action.get('type'), action.get('item')
    if kind == 'word':
        if not isinstance(action.get('word'), str) or not re.fullmatch(r'[A-Za-z]{2,12}', action['word']):
            raise ActionError("Finish a word first.")
        state['words'] += 1
        state['coins'] += WORD_COINS
    elif kind in ('mine', 'build'):
        edit_block(state, action)
    elif kind == 'deliver' and isinstance(item, str) and item in ORDERS:
        order = ORDERS[item]
        if item in state['delivered'] or state['words'] < order['words']:
            raise ActionError("That order is not available.")
        for material, count in order['needs'].items():
            change_count(state, material, -count)
        state['delivered'].append(item)
        state['coins'] += order['reward']
    elif kind == 'upgrade' and isinstance(item, str) and item in GEAR:
        if item in state['gear'] or state['words'] < GEAR[item]['words']:
            raise ActionError("This upgrade is not available.")
        spend(state, GEAR[item]['price'])
        state['gear'].append(item)
    elif kind == 'craft' and type(item) is int:
        recipe = next((r for r in CRAFTS if r['item'] == item), None)
        if not recipe:
            raise ActionError("Unknown recipe.")
        for cost, count in recipe['needs'].items():
            change_count(state, cost, -count)
        change_count(state, item, recipe['count'])
    elif kind in ('buy', 'sell') and type(item) is int and item in PRICES:
        if kind == 'buy':
            if state['words'] < MARKET_UNLOCKS.get(item, 0):
                raise ActionError("Visit the new region first.")
            spend(state, PRICES[item] * 2 + 1)
            change_count(state, item, 1)
        else:
            change_count(state, item, -1)
            state['coins'] += PRICES[item]
    else:
        raise ActionError("Unknown action.")


def perform(path, action):
    # Re-read under the same lock as the write. A second device must never spend
    # the same block or coins from a stale copy of the island.
    with LOCK:
        state = load(path)
        if not isinstance(action, dict) or type(action.get('revision')) is not int:
            raise ActionError("Missing world revision.")
        if action['revision'] != state['revision']:
            return 409, state
        transact(state, action)
        state['revision'] += 1
        atomic_write(path, json.dumps(state, separators=(',', ':')) + '\n')
        return 200, state
