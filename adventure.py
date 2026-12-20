"""One atomic save for the shared island and all personal bags and wallets."""
import json
import os
import re
import tempfile
import threading
from pathlib import Path

import farming
from inventory import ActionError, ITEMS, change_count, spend
from terrain import (AIR, AMBER, BASE, BASALT, BOARD, BOTTOM, BRICK, CLAY, COPPER, CRYSTAL,
                     DIRT, GLASS, GRASS, HEIGHT, JADE, LOG, MATERIALS, MOSAIC, OPAL, PATH,
                     PLATE, REGIONS, ROCK, SIZE, STAR, TEAL, WATER, index, old_index, region)

LOCK = threading.Lock()
# Coins received for one block. Buying one always costs more than selling it.
PRICES = {DIRT: 1, LOG: 3, ROCK: 2, BOARD: 1, BRICK: 3, GLASS: 6, AMBER: 10, CRYSTAL: 15, TEAL: 5,
          COPPER: 9, PLATE: 6, JADE: 14, MOSAIC: 8, OPAL: 20, STAR: 15}
CRAFTS = [
    dict(item=BOARD, count=3, needs={LOG: 1}),
    dict(item=BRICK, count=2, needs={ROCK: 2, DIRT: 2}),
    dict(item=GLASS, count=2, needs={AMBER: 1, ROCK: 1}),
    dict(item=TEAL, count=4, needs={CRYSTAL: 1, BOARD: 1, ROCK: 2}),
    dict(item=PLATE, count=4, needs={COPPER: 2, CLAY: 2}),
    dict(item=MOSAIC, count=4, needs={JADE: 2, PLATE: 1}),
    dict(item=STAR, count=3, needs={OPAL: 1, MOSAIC: 1, BASALT: 2}),
]
GEAR = {
    "pick": dict(name="Long pick", words=2, price=12, description="Mine and build two blocks farther"),
    "boots": dict(name="Trail boots", words=5, price=22, description="Walk faster and jump higher"),
    "vein": dict(name="Vein pick", words=10, price=24, needs={PLATE: 4, CRYSTAL: 1},
                 description="Mine up to eight connected ore blocks at once"),
}
ORDERS = {
    "bridge": dict(name="Repair the bridge", words=0, needs={BOARD: 12, ROCK: 3}, reward=30),
    "lamps": dict(name="Light the village", words=3, needs={GLASS: 4, LOG: 3}, reward=50),
    "roof": dict(name="Supply the mountain lodge", words=7, needs={TEAL: 8, BRICK: 6}, reward=80),
    "foundry": dict(name="Line the mesa forge", words=10, needs={PLATE: 8, BRICK: 4}, reward=100),
    "garden": dict(name="Tile the garden pond", words=14, needs={MOSAIC: 8, JADE: 2}, reward=140),
    "beacon": dict(name="Light the Starfall beacon", words=18, needs={STAR: 6, PLATE: 4}, reward=200),
}
MARKET_UNLOCKS = {AMBER: 3, GLASS: 3, CRYSTAL: 7, TEAL: 7, COPPER: 10, PLATE: 10,
                  JADE: 14, MOSAIC: 14, OPAL: 18, STAR: 18}
WORD_COINS = 6
COLLECTIBLES = [i for i in range(len(ITEMS)) if i not in (AIR, WATER, GRASS, PATH)]
SHARED = ('revision', 'words', 'gear', 'delivered', 'edits', 'chest')
RULES = dict(collectibles=COLLECTIBLES, size=SIZE, height=HEIGHT, bottom=BOTTOM, materials=ITEMS,
             blockCount=len(MATERIALS), farm=farming.RULES, prices=PRICES, crafts=CRAFTS,
             gear=GEAR, regions=REGIONS, reward=WORD_COINS, orders=ORDERS, marketUnlocks=MARKET_UNLOCKS)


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


def starter():
    return dict(coins=0, inventory={str(DIRT): 8, str(BOARD): 8})


def count(n):
    return type(n) is int and n >= 0


def valid_bag(bag):
    return (isinstance(bag, dict) and count(bag.get('coins'))
            and isinstance(bag.get('inventory'), dict) and type(bag.get('seedsClaimed', False)) is bool
            and all(str(int(k)) == k and int(k) in COLLECTIBLES and count(v)
                    for k, v in bag['inventory'].items()))


def load(path):
    if not path.exists():
        return dict(layout=2, revision=0, words=0, gear=[], delivered=[], edits={}, players={}, chest=None, farm=farming.empty())
    state = json.loads(path.read_text(encoding='utf-8'))
    # Older islands had one shared bag. Convert in memory and persist on the next successful action.
    if isinstance(state, dict) and 'players' not in state and 'chest' not in state and valid_bag(state):
        state['chest'] = dict(coins=state.pop('coins'), inventory=state.pop('inventory'))
        state['players'] = {}
    if isinstance(state, dict) and 'layout' not in state and isinstance(state.get('edits'), dict):
        state['edits'] = {str(old_index(int(k))): v for k, v in state['edits'].items()}
        state['layout'] = 2
    if isinstance(state, dict) and 'farm' not in state:
        state['farm'] = farming.empty()
    if not (isinstance(state, dict) and state.get('layout') == 2 and count(state.get('revision')) and count(state.get('words'))
            and isinstance(state.get('players'), dict)
            and all(re.fullmatch('[0-9a-f]{64}', k) and valid_bag(v) for k, v in state['players'].items())
            and farming.valid(state['farm'], state['players'])
            and 'chest' in state and (state['chest'] is None or valid_bag(state['chest']))
            and isinstance(state.get('gear'), list) and all(g in GEAR for g in state['gear'])
            and isinstance(state.get('delivered'), list) and all(k in ORDERS for k in state['delivered'])
            and isinstance(state.get('edits'), dict)
            and all(0 <= int(k) < len(BASE) and count(v) and v < len(MATERIALS)
                    for k, v in state['edits'].items())):
        raise ValueError("Invalid world save")
    return state


def view(state, player):
    # Whitelist shared fields even when returning a stale-revision conflict.
    bag = state['players'].get(player, starter())
    return {**{k: state[k] for k in SHARED}, 'coins': bag['coins'], 'inventory': bag['inventory'],
            'farm': farming.view(state['farm'], player, bag)}


def save(path, state):
    state['revision'] += 1
    atomic_write(path, json.dumps(state, separators=(',', ':')) + '\n')


def mine_vein(state, bag, start, ore):
    # Follow only the original ore deposit so decorative ore walls stay intact.
    queue = [start]
    mined = set()
    edits = state['edits']
    for x, y, z in queue:
        if not (0 <= x < SIZE and 0 <= z < SIZE and BOTTOM < y < BOTTOM+HEIGHT-2):
            continue
        key = index(x, y, z)
        if key in mined or BASE[key] != ore or str(key) in edits or state['words'] < region(x, z)['words']:
            continue
        mined.add(key)
        edits[str(key)] = AIR
        if len(mined) == 8:
            break
        queue.extend(((x-1,y,z), (x+1,y,z), (x,y-1,z), (x,y+1,z), (x,y,z-1), (x,y,z+1)))
    change_count(bag, ore, len(mined))


def edit_block(state, action, bag):
    x, y, z = (action.get(k) for k in 'xyz')
    if (not all(type(v) is int for v in (x, y, z))
            or not (0 <= x < SIZE and BOTTOM < y < HEIGHT+BOTTOM-2 and 0 <= z < SIZE)):
        raise ActionError("Out of bounds.")
    if state['words'] < region(x, z)['words']:
        raise ActionError("Spell more words to unlock this area.")
    key = index(x, y, z)
    edits = state['edits']
    old = edits.get(str(key), BASE[key])
    plots = state['farm']['plots']
    if str(key) in plots or str(index(x, y-1, z)) in plots:
        raise ActionError("Harvest the crop before changing this block.")
    if action['type'] == 'mine':
        if old in (AIR, WATER):
            raise ActionError("Choose a solid block.")
        if ('vein' in state['gear'] and old in (AMBER, CRYSTAL, COPPER, JADE, OPAL)
                and str(key) not in edits):
            mine_vein(state, bag, (x, y, z), old)
            return
        change_count(bag, DIRT if old in (GRASS, PATH) else old, 1)
        new = AIR
    else:
        new = action.get('item')
        if type(new) is not int or new in (AIR, WATER) or not 0 < new < len(MATERIALS):
            raise ActionError("Choose a building block.")
        if old not in (AIR, WATER):
            raise ActionError("That spot is full.")
        change_count(bag, new, -1)
    if new == BASE[key]:
        edits.pop(str(key), None)
    else:
        edits[str(key)] = new


def transact(state, action, bag):
    kind, item = action.get('type'), action.get('item')
    if kind == 'word':
        if not isinstance(action.get('word'), str) or not re.fullmatch(r'[A-Za-z]{2,12}', action['word']):
            raise ActionError("Finish a word first.")
        state['words'] += 1
        bag['coins'] += WORD_COINS
    elif kind in ('mine', 'build'):
        edit_block(state, action, bag)
    elif kind == 'withdraw':
        chest = state['chest']
        if not chest:
            raise ActionError("The shared chest is empty.")
        transfer(chest, bag, resource(action))
        if not chest['coins'] and not any(chest['inventory'].values()):
            state['chest'] = None
    elif kind == 'deliver' and isinstance(item, str) and item in ORDERS:
        order = ORDERS[item]
        if item in state['delivered'] or state['words'] < order['words']:
            raise ActionError("That order is not available.")
        for material, count in order['needs'].items():
            change_count(bag, material, -count)
        state['delivered'].append(item)
        bag['coins'] += order['reward']
    elif kind == 'upgrade' and isinstance(item, str) and item in GEAR:
        if item in state['gear'] or state['words'] < GEAR[item]['words']:
            raise ActionError("This upgrade is not available.")
        for material, count in GEAR[item].get('needs', {}).items():
            change_count(bag, material, -count)
        spend(bag, GEAR[item]['price'])
        state['gear'].append(item)
    elif kind == 'craft' and type(item) is int:
        recipe = next((r for r in CRAFTS if r['item'] == item), None)
        if not recipe:
            raise ActionError("Unknown recipe.")
        for cost, count in recipe['needs'].items():
            change_count(bag, cost, -count)
        change_count(bag, item, recipe['count'])
    elif kind in ('buy', 'sell') and type(item) is int and item in PRICES:
        if kind == 'buy':
            if state['words'] < MARKET_UNLOCKS.get(item, 0):
                raise ActionError("Visit the new region first.")
            spend(bag, PRICES[item] * 2 + 1)
            change_count(bag, item, 1)
        else:
            change_count(bag, item, -1)
            bag['coins'] += PRICES[item]
    else:
        raise ActionError("Unknown action.")


def perform(path, action, player, pose=None):
    with LOCK:
        state = load(path)
        if not isinstance(action, dict) or type(action.get('revision')) is not int:
            raise ActionError("Missing world revision.")
        if action['revision'] != state['revision']:
            return 409, view(state, player)
        bag = state['players'].setdefault(player, starter())
        if action.get('type') == 'farm':
            farming.perform(state, player, bag, action, pose)
        else:
            transact(state, action, bag)
        save(path, state)
        return 200, view(state, player)


def resource(raw):
    if not isinstance(raw, dict):
        raise ActionError("Choose an item and amount.")
    item, amount = raw.get('item'), raw.get('amount')
    if item != 'coins' and (type(item) is not int or item not in COLLECTIBLES):
        raise ActionError("Choose coins or an item.")
    if type(amount) is not int or not 1 <= amount <= 9999:
        raise ActionError("Choose an amount from 1 to 9999.")
    return dict(item=item, amount=amount)


def check_balance(bag, term):
    item = term['item']
    available = bag['coins'] if item == 'coins' else bag['inventory'].get(str(item), 0)
    if available < term['amount']:
        raise ActionError("There are no longer enough coins or items for that exchange.")


def transfer(source, target, term):
    check_balance(source, term)
    item, amount = term['item'], term['amount']
    if item == 'coins':
        spend(source, amount)
        target['coins'] += amount
    else:
        change_count(source, item, -amount)
        change_count(target, item, amount)


def exchange(path, sender, recipient, offer):
    # Check both original balances before moving anything. A pending offer reserves nothing.
    if sender == recipient:
        raise ActionError("Choose another player.")
    with LOCK:
        state = load(path)
        first = state['players'].setdefault(sender, starter())
        second = state['players'].setdefault(recipient, starter())
        if offer['want']:
            check_balance(second, offer['want'])
        transfer(first, second, offer['give'])
        if offer['want']:
            transfer(second, first, offer['want'])
        save(path, state)
        return state['revision']
