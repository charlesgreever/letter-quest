"""Bag items. Only terrain materials can be placed as building blocks."""

from terrain import MATERIALS

WHEAT_SEED, CARROT_SEED, CORN_SEED, WHEAT, CARROT, CORN, WOOL, MILK, EGG = range(32, 41)
ITEMS = MATERIALS + [
    ("Wheat seed", "ddae61"),
    ("Carrot seed", "c78049"),
    ("Corn seed", "ffda76"),
    ("Wheat", "efb537"),
    ("Carrot", "ff7827"),
    ("Corn", "ffdf41"),
    ("Wool", "fff6dc"),
    ("Milk", "e1f4ff"),
    ("Egg", "ffdbb0"),
]


class ActionError(Exception):
    pass


def change_count(bag, item, delta):
    inventory = bag['inventory']
    key = str(item)
    amount = inventory.get(key, 0) + delta
    if amount < 0:
        raise ActionError("Collect more " + ITEMS[item][0].lower() + " first.")
    inventory[key] = amount


def spend(bag, price):
    if bag['coins'] < price:
        raise ActionError("Earn more coins first.")
    bag['coins'] -= price
