"""Farm actions use the same save and balances as mining and player trades."""

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import adventure
import farming
import terrain
from inventory import CARROT, CORN, EGG, MILK, WHEAT, WHEAT_SEED, WOOL, ActionError

A, B = "a" * 64, "b" * 64
START = {"x": 48.5, "y": 9, "z": 32.5}
FIELD = {"x": 48, "y": 8, "z": 33}
MARKET = {"x": 48, "y": 9, "z": 42}
KEY = str(terrain.index(**FIELD))


class FarmTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'world.json'
        self.now = 100
        clock = patch.object(farming.time, "time", side_effect=lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)

    def world(self, who=A):
        return adventure.view(adventure.load(self.path), who)

    def act(self, task, who=A, pose=START, **payload):
        data = dict(type="farm", task=task, revision=self.world()['revision'], **payload)
        code, state = adventure.perform(self.path, data, who, pose)
        self.assertEqual(code, 200)
        return state

    def deny(self, *args, **kwargs):
        before = self.path.read_bytes() if self.path.exists() else None
        with self.assertRaises(ActionError):
            self.act(*args, **kwargs)
        self.assertEqual(before, self.path.read_bytes() if self.path.exists() else None)

    def test_starter_and_shared_watering_survive_an_old_save_upgrade(self):
        old = adventure.load(self.path)
        del old['farm']
        old['players'][A] = {"coins": 17, "inventory": {'8': 4}}
        self.path.write_text(json.dumps(old))
        self.assertTrue(self.world()['farm']['starter'])
        self.act('starter')
        self.deny('starter')
        started = self.act('plant', kind='wheat', **FIELD)
        self.assertEqual(started['farm']['plots'][KEY]['ready'], 140)
        self.assertEqual(started['inventory'][str(WHEAT_SEED)], 1)
        self.assertFalse(self.world(B)['farm']['plots'][KEY]['mine'])
        self.assertNotIn(A, json.dumps(self.world(B)))
        self.assertTrue(self.world(B)['farm']['starter'])
        self.deny('plant', kind='wheat', **FIELD)
        self.deny('harvest', id=KEY)
        self.now = 110
        helped = self.act('water', B, id=KEY)
        self.assertEqual(helped['farm']['plots'][KEY]['ready'], 125)
        self.deny('water', id=KEY)
        self.now = 126
        self.deny('harvest', B, id=KEY)
        self.deny('harvest', id=KEY, pose=MARKET)
        crop = self.act('harvest', id=KEY)
        self.assertEqual(crop['inventory'], {'8': 4, '32': 2, '33': 2, '34': 2, '35': 6})
        self.assertEqual(crop['coins'], 17)
        self.assertEqual(crop['farm']['plots'], {})
        self.deny('harvest', id=KEY)

    def test_soil_and_growing_plants_are_protected_from_other_actions(self):
        self.act('starter')
        for fields in (dict(FIELD, x=-1), dict(FIELD, y=True), dict(FIELD, z=34), dict(FIELD, y=9)):
            self.deny('plant', kind='carrot', **fields)
        self.deny('plant', kind=[], **FIELD)
        self.deny('plant', kind='wheat', pose=MARKET, **FIELD)
        self.act('plant', kind='corn', **FIELD)
        for action in [
            dict(type='mine', **FIELD),
            {"type": 'build', "item": 2, "x": 48, "y": 9, "z": 33},
            {"type": 'build', "item": WHEAT, "x": 48, "y": 9, "z": 34},
        ]:
            with self.assertRaises(ActionError):
                adventure.perform(self.path, dict(action, revision=2), A)
        self.now += 600
        result = self.act('harvest', id=KEY)
        self.assertEqual(result['inventory'][str(CORN)], 4)

    def test_last_harvest_cannot_double_pay(self):
        self.act('starter')
        self.act('plant', kind='wheat', **FIELD)
        self.now += 1000
        data = {"type": 'farm', "task": 'harvest', "id": KEY, "revision": 2}
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: adventure.perform(self.path, data, A, START), range(2)))
        self.assertEqual(sorted(r[0] for r in results), [200, 409])
        self.assertEqual(self.world()['inventory'][str(WHEAT)], 6)

    def test_taming_breeding_and_products_for_every_species(self):
        for n, (kind, food, product) in enumerate(
            [('sheep', WHEAT, WOOL), ('cow', CARROT, MILK), ('hen', CORN, EGG)]
        ):
            with self.subTest(kind=kind):
                self.path = self.path.with_name(kind + '.json')
                initial = adventure.load(self.path)
                initial['players'][A] = {"coins": 0, "inventory": {str(food): 10}}
                self.path.write_text(json.dumps(initial))
                self.deny('tame', id=n * 2, pose={"x": 48, "y": 9, "z": 52})
                self.act('tame', id=n * 2)
                self.deny('tame', id=n * 2)
                self.act('tame', id=n * 2 + 1)
                self.deny('breed', id='1', mate='1')
                self.deny('breed', B, id='1', mate='2')
                baby = self.act('breed', id='1', mate='2')
                self.assertEqual(baby['inventory'][str(food)], 6)
                self.assertTrue(baby['farm']['animals']['3']['mine'])
                self.assertFalse(self.world(B)['farm']['animals']['3']['mine'])
                self.assertEqual(baby['farm']['animals']['3']['grown'], self.now + 90)
                self.deny('breed', id='1', mate='2')
                self.deny('collect', id='1')
                self.deny('release', B, id='1')
                self.deny('call', B, id='1')
                self.now += 46
                self.deny('collect', B, id='1')
                self.act('collect', id='2')
                self.deny('collect', id='2')
                self.deny('collect', id='3')
                self.now += 100
                adult = self.act('collect', id='3')
                self.assertEqual(adult['inventory'][str(product)], 2)
                self.act('breed', id='1', mate='3')
                self.act('call', id='3', pose=MARKET)
                self.deny('release', id='3')
                result = self.act('release', id='3', pose=MARKET)
                self.assertNotIn('3', result['farm']['animals'])

    def test_villagers_control_prices_location_locks_and_payment(self):
        self.act('starter')
        self.deny('barter', trader='pip', deal=3)
        self.deny('barter', pose=MARKET, trader='pip', deal=True)
        self.deny('barter', pose=MARKET, trader='pip', deal=-1)
        self.deny('barter', pose=MARKET, trader='pip', deal=0)
        sold = self.act('barter', pose=MARKET, trader='pip', deal=3, price=-10, amount=1000)
        self.assertEqual(sold['coins'], 5)
        bought = self.act('barter', pose=MARKET, trader='pip', deal=0)
        self.assertEqual(bought['inventory'][str(WHEAT_SEED)], 4)
        self.assertEqual(bought['coins'], 3)
        self.assertEqual(self.world(B)['coins'], 0)
        self.deny('barter', trader='sol', deal=0, pose={"x": 110, "y": 9, "z": 44})

    def test_incompatible_pairs_and_malformed_requests_never_deduct_food(self):
        self.act('starter')
        self.deny('tame', id=3)
        self.deny('tame', id=-1)
        self.deny('tame', id=True)
        self.act('plant', kind='carrot', **FIELD)
        self.now += 60
        self.act('harvest', id=KEY)
        self.act('tame', id=2)
        self.act('tame', id=0)
        self.deny('breed', id='1', mate='2')
        self.deny('breed', id='1', mate=[])
        self.deny('call', id=0)
        self.assertEqual(self.world()['inventory'][str(CARROT)], 3)

    def test_farm_goods_can_be_gifted_to_another_player(self):
        self.act('starter')
        adventure.exchange(self.path, A, B, {"give": {"item": WHEAT, "amount": 1}, "want": None})
        self.assertEqual(self.world(A)['inventory'][str(WHEAT)], 1)
        self.assertEqual(self.world(B)['inventory'][str(WHEAT)], 1)
        self.act('tame', B, id=0)
        self.deny('call', A, id='1')
