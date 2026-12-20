"""Persistent gardens, livestock and fixed village offers. Times are server seconds."""

import math
import re
import time

import terrain as land
from inventory import (
    CARROT,
    CARROT_SEED,
    CORN,
    CORN_SEED,
    EGG,
    MILK,
    WHEAT,
    WHEAT_SEED,
    WOOL,
    ActionError,
    change_count,
    spend,
)

CROPS = {
    'wheat': {'seed': WHEAT_SEED, 'food': WHEAT, 'seconds': 40},
    'carrot': {'seed': CARROT_SEED, 'food': CARROT, 'seconds': 50},
    'corn': {'seed': CORN_SEED, 'food': CORN, 'seconds': 60},
}
SPECIES = {
    'sheep': {'name': 'Sheep', 'baby': 'Lamb', 'food': WHEAT, 'product': WOOL, 'verb': 'Shear'},
    'cow': {'name': 'Cow', 'baby': 'Calf', 'food': CARROT, 'product': MILK, 'verb': 'Milk'},
    'hen': {'name': 'Hen', 'baby': 'Chick', 'food': CORN, 'product': EGG, 'verb': 'Gather'},
}
WILD = [
    {'kind': 'sheep', 'x': 45, 'z': 35},
    {'kind': 'sheep', 'x': 52, 'z': 34},
    {'kind': 'cow', 'x': 44, 'z': 36},
    {'kind': 'cow', 'x': 52, 'z': 36},
    {'kind': 'hen', 'x': 44, 'z': 32},
    {'kind': 'hen', 'x': 51, 'z': 31},
    {'kind': 'sheep', 'x': 19, 'z': 42},
    {'kind': 'sheep', 'x': 77, 'z': 45},
    {'kind': 'hen', 'x': 109, 'z': 46},
    {'kind': 'cow', 'x': 13, 'z': 142},
]
VILLAGES = [
    {'name': 'Willow Market', 'x': 48, 'z': 41, 'words': 0, 'traders': ['pip', 'bea']},
    {'name': 'Copper Crossing', 'x': 110, 'z': 44, 'words': 10, 'traders': ['sol', 'kit']},
    {'name': 'Orchard Row', 'x': 14, 'z': 140, 'words': 14, 'traders': ['mei', 'ash']},
]


def deal(cost, price, reward, amount):
    return {'cost': cost, 'price': price, 'reward': reward, 'amount': amount}


TRADERS = {
    'pip': {
        'name': 'Poppy',
        'role': 'Farmer',
        'x': 51,
        'z': 44,
        'color': 'e59127',
        'greeting': 'I sell seeds and buy fresh crops. Water your plants to grow them faster!',
        'deals': [deal('coins', 2, crop['seed'], 2) for crop in CROPS.values()]
        + [deal(crop['food'], 2, 'coins', n) for crop, n in zip(CROPS.values(), (5, 6, 7))],
    },
    'bea': {
        'name': 'Bea',
        'role': 'Rancher',
        'x': 45,
        'z': 44,
        'color': '308370',
        'greeting': 'Wheat for sheep, carrots for cows and corn for hens. I buy what they make.',
        'deals': [
            deal(WOOL, 1, 'coins', 8),
            deal(MILK, 1, 'coins', 9),
            deal(EGG, 1, 'coins', 6),
            deal('coins', 4, WHEAT, 1),
            deal('coins', 5, CARROT, 1),
            deal('coins', 5, CORN, 1),
        ],
    },
    'sol': {
        'name': 'Sol',
        'role': 'Smith',
        'x': 113,
        'z': 41,
        'color': 'bf4726',
        'greeting': 'We feed the miners here. Bring eggs or corn for metal.',
        'deals': [deal(EGG, 2, land.COPPER, 2), deal(CORN, 4, land.PLATE, 3)],
    },
    'kit': {
        'name': 'Kit',
        'role': 'Weaver',
        'x': 113,
        'z': 47,
        'color': '3b749c',
        'greeting': 'I need wool for warm blankets. Take some lanterns for your mine.',
        'deals': [deal(WOOL, 2, land.GLASS, 4), deal(WOOL, 3, 'coins', 32)],
    },
    'mei': {
        'name': 'Mei',
        'role': 'Gardener',
        'x': 17,
        'z': 137,
        'color': 'b54888',
        'greeting': 'My jade garden grows beside the pink trees. Trade with me for a little sparkle!',
        'deals': [deal(CARROT, 4, land.JADE, 1), deal(MILK, 2, land.MOSAIC, 3)],
    },
    'ash': {
        'name': 'Ash',
        'role': 'Baker',
        'x': 17,
        'z': 143,
        'color': '6855bb',
        'greeting': 'I bake for the whole village. My kitchen always needs wheat and eggs.',
        'deals': [deal(WHEAT, 6, 'coins', 22), deal(EGG, 3, 'coins', 26)],
    },
}
RANGE = 7
LIMIT = 12
PLOTS = 32
GROW_UP = 90
PRODUCE = 45
BREED = 120
RULES = {
    'crops': CROPS,
    'species': SPECIES,
    'wild': WILD,
    'villages': VILLAGES,
    'traders': TRADERS,
    'reach': RANGE,
    'pets': LIMIT,
    'plots': PLOTS,
    'growUp': GROW_UP,
    'produce': PRODUCE,
    'yieldCount': 4,
}


def empty():
    return {'plots': {}, 'animals': {}, 'respawn': {}, 'serial': 0}


def valid(farm, players):
    def count(n):
        return type(n) is int and n >= 0

    def entry(row):
        return (
            isinstance(row, dict)
            and row.get('owner') in players
            and all(count(row.get(k)) and row[k] < land.SIZE for k in ('x', 'z'))
        )

    if not (
        isinstance(farm, dict)
        and count(farm.get('serial'))
        and all(isinstance(farm.get(k), dict) for k in ('plots', 'animals', 'respawn'))
    ):
        return False
    for key, p in farm['plots'].items():
        if not (
            entry(p)
            and p.get('kind') in CROPS
            and type(p.get('y')) is int
            and land.BOTTOM < p['y'] < land.BOTTOM + land.HEIGHT - 2
            and str(land.index(p['x'], p['y'], p['z'])) == key
            and type(p.get('watered')) is bool
            and count(p.get('planted'))
            and count(p.get('ready'))
            and p['ready'] >= p['planted']
        ):
            return False
    for key, pet in farm['animals'].items():
        if not (
            entry(pet)
            and pet.get('kind') in SPECIES
            and re.fullmatch('[1-9][0-9]*', key)
            and int(key) <= farm['serial']
            and all(count(pet.get(k)) for k in ('grown', 'breed', 'collect'))
        ):
            return False
    return all(k in {str(i) for i in range(len(WILD))} and count(v) for k, v in farm['respawn'].items())


def view(farm, player, bag):
    def visible(rows):
        return {
            key: {**{k: v for k, v in row.items() if k != 'owner'}, 'mine': row['owner'] == player}
            for key, row in rows.items()
        }

    return {
        'plots': visible(farm['plots']),
        'animals': visible(farm['animals']),
        'respawn': farm['respawn'],
        'starter': not bag.get('seedsClaimed', False),
    }


def block(state, x, y, z):
    k = land.index(x, y, z)
    return state['edits'].get(str(k), land.BASE[k])


def surface(state, x, z):
    for y in range(land.HEIGHT + land.BOTTOM - 1, land.BOTTOM - 1, -1):
        if block(state, x, y, z) != land.AIR:
            return y
    return land.BOTTOM


def near(state, pose, place):
    x, z = place['x'], place['z']
    if land.region(x, z)['words'] > state['words']:
        raise ActionError("Spell more words to unlock this area.")
    y = place['y'] if 'y' in place else surface(state, x, z)
    if math.dist((pose['x'], pose['y'], pose['z']), (x + 0.5, y + 1, z + 0.5)) > RANGE:
        raise ActionError("Walk closer first.")


def plant(state, player, bag, action, pose, now):
    plots = state['farm']['plots']
    kind = action.get('kind')
    x, y, z = (action.get(k) for k in 'xyz')
    if not (
        isinstance(kind, str)
        and kind in CROPS
        and all(type(n) is int for n in (x, y, z))
        and 0 <= x < land.SIZE
        and 0 <= z < land.SIZE
        and land.BOTTOM < y < land.HEIGHT + land.BOTTOM - 2
    ):
        raise ActionError("Choose a crop and soil.")
    key = str(land.index(x, y, z))
    if key in plots or block(state, x, y, z) not in (land.DIRT, land.GRASS) or surface(state, x, z) != y:
        raise ActionError("Choose open grass or dirt.")
    if sum(p['owner'] == player for p in plots.values()) >= PLOTS:
        raise ActionError("Harvest a crop before planting more.")
    plot = {
        'x': x,
        'y': y,
        'z': z,
        'owner': player,
        'kind': kind,
        'watered': False,
        'planted': now,
        'ready': now + CROPS[kind]['seconds'],
    }
    near(state, pose, plot)
    change_count(bag, CROPS[kind]['seed'], -1)
    plots[key] = plot


def tend(state, player, bag, action, pose, now):
    plots = state['farm']['plots']
    key = action.get('id')
    plot = plots.get(key) if isinstance(key, str) else None
    if not plot:
        raise ActionError("That plot is empty.")
    near(state, pose, plot)
    if action['task'] == 'water':
        if plot['watered'] or now >= plot['ready']:
            raise ActionError("This plant needs no more water.")
        plot['watered'] = True
        plot['ready'] = now + (plot['ready'] - now + 1) // 2
        return
    if plot['owner'] != player or now < plot['ready']:
        raise ActionError("Only the grower can pick a ripe crop.")
    crop = CROPS[plot['kind']]
    change_count(bag, crop['food'], RULES['yieldCount'])
    change_count(bag, crop['seed'], 1)
    del plots[key]


def pasture(state, pose, home):
    # Keep arrivals within reach and clear of crops, villagers and other animals.
    occupied = {
        (a['x'], a['z'])
        for group in (
            WILD,
            TRADERS.values(),
            state['farm']['plots'].values(),
            state['farm']['animals'].values(),
        )
        for a in group
    }
    for r in range(1, 5):
        for dx, dz in ((-r, 0), (r, 0), (0, r), (0, -r), (-r, r), (r, -r), (r, r), (-r, -r)):
            x, z = home['x'] + dx, home['z'] + dz
            if not (0 <= x < land.SIZE and 0 <= z < land.SIZE):
                continue
            y = surface(state, x, z)
            if (
                land.region(x, z)['words'] > state['words']
                or abs(y + 1 - pose['y']) > 2
                or block(state, x, y, z)
                not in (
                    land.GRASS,
                    land.DIRT,
                    land.SNOW,
                    land.CLAY,
                    land.SAND,
                    land.BASALT,
                    land.BOARD,
                    land.PATH,
                )
            ):
                continue
            if (x, z) in occupied or math.dist(
                (pose['x'], pose['y'], pose['z']), (x + 0.5, y + 1, z + 0.5)
            ) > RANGE:
                continue
            return {'x': x, 'z': z}
    raise ActionError("Find more open ground for your animals.")


def livestock(state, player, bag, action, pose, now):
    farm = state['farm']
    animals = farm['animals']
    task, key = action['task'], action.get('id')
    if task in ('breed', 'tame') and sum(p['owner'] == player for p in animals.values()) >= LIMIT:
        raise ActionError("Your herd is full. Release an animal first.")
    if task == 'tame':
        if type(key) is not int or not 0 <= key < len(WILD) or farm['respawn'].get(str(key), 0) > now:
            raise ActionError("Wait for another wild animal.")
        pet = WILD[key]
        near(state, pose, pet)
        change_count(bag, SPECIES[pet['kind']]['food'], -1)
        farm['respawn'][str(key)] = now + 60
        grown = now
    else:
        pet = animals.get(key) if isinstance(key, str) else None
        if not pet or pet['owner'] != player:
            raise ActionError("Choose one of your own animals.")
        if task == 'call':
            pet.update(pasture(state, pose, {'x': int(pose['x']), 'z': int(pose['z'])}))
            return
        near(state, pose, pet)
        if task == 'release':
            del animals[key]
            return
        species = SPECIES[pet['kind']]
        if task == 'collect':
            if now < max(pet['grown'], pet['collect']):
                raise ActionError("Your animal needs more time.")
            change_count(bag, species['product'], 1)
            pet['collect'] = now + PRODUCE
            return
        partner = action.get('mate')
        mate = animals.get(partner) if isinstance(partner, str) else None
        if (
            not mate
            or mate is pet
            or mate['owner'] != player
            or pet['kind'] != mate['kind']
            or any(now < max(a['grown'], a['breed']) for a in (pet, mate))
        ):
            raise ActionError("Choose two ready adults of the same kind.")
        near(state, pose, mate)
        change_count(bag, species['food'], -2)
        pet['breed'] = mate['breed'] = now + BREED
        grown = now + GROW_UP
    home = pasture(state, pose, pet)
    farm['serial'] += 1
    animals[str(farm['serial'])] = dict(
        **home, owner=player, kind=pet['kind'], grown=grown, breed=grown, collect=grown + PRODUCE
    )


def barter(state, bag, action, pose):
    name, slot = action.get('trader'), action.get('deal')
    person = TRADERS.get(name) if isinstance(name, str) else None
    if not person or type(slot) is not int or not 0 <= slot < len(person['deals']):
        raise ActionError("Choose an offer from a villager.")
    near(state, pose, person)
    offer = person['deals'][slot]
    if offer['cost'] == 'coins':
        spend(bag, offer['price'])
    else:
        change_count(bag, offer['cost'], -offer['price'])
    if offer['reward'] == 'coins':
        bag['coins'] += offer['amount']
    else:
        change_count(bag, offer['reward'], offer['amount'])


def perform(state, player, bag, action, pose):
    if not pose:
        raise ActionError("Join the island first.")
    task = action.get('task')
    now = int(time.time())
    if task == 'starter' and not bag.get('seedsClaimed'):
        for crop in CROPS.values():
            change_count(bag, crop['seed'], 2)
        change_count(bag, WHEAT, 2)
        bag['seedsClaimed'] = True
    elif task == 'plant':
        plant(state, player, bag, action, pose, now)
    elif task in ('water', 'harvest'):
        tend(state, player, bag, action, pose, now)
    elif task in ('tame', 'breed', 'call', 'collect', 'release'):
        livestock(state, player, bag, action, pose, now)
    elif task == 'barter':
        barter(state, bag, action, pose)
    else:
        raise ActionError("Choose a farm action.")
