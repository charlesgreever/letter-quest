"""World compatibility and progression through the new mines."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import adventure
import terrain as t


class FrontierTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "world.json"
        self.player = "a" * 64
        self.rev = 0

    def apply(self, kind, **args):
        code, state = adventure.perform(self.path, dict(type=kind, revision=self.rev, **args), self.player)
        self.assertEqual(code, 200)
        self.rev += 1
        return state

    def test_every_original_block_and_existing_edits_keep_their_coordinates(self):
        original = bytearray()
        for y in range(36):
            for z in range(96):
                i = t.index(0, y, z)
                original.extend(t.BASE[i:i+96])
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         'bafde5bb64aa931e7d1878ce0731db1941e5ea2f1b78bda9417d00e44d1db624')
        old = dict(revision=0, words=10, gear=['pick'], delivered=['bridge'], chest=None,
                   players={self.player: dict(coins=15, inventory={'4': 3})},
                   edits={str(48+96*(34+9*96)): t.BRICK, str(77+96*(44+8*96)): t.AIR})
        self.path.write_text(json.dumps(old))
        migrated = self.apply('word', word='hill')
        self.assertEqual(migrated['edits'], {str(t.index(48, 9, 34)): t.BRICK, str(t.index(77, 8, 44)): t.AIR})
        self.assertEqual(migrated['coins'], 21)
        self.assertEqual(migrated['inventory'], {'4': 3})
        result = self.apply('mine', x=48, y=9, z=34)
        self.assertEqual(result['inventory'][str(t.BRICK)], 1)
        self.assertEqual(result['edits'], {str(t.index(77, 8, 44)): t.AIR})

    def test_every_mine_has_a_walkable_route_to_its_ore_chamber(self):
        for r in t.REGIONS[3:]:
            y = 8
            for x in range(r['x'], r['x']+71):
                above = [j for j in range(y-1,y+2) if t.BASE[t.index(x,j,r['z'])] not in (t.WATER,t.AIR)]
                self.assertTrue(above, (r['name'],x))
                y = max(above)
                for j in (y+1,y+2):
                    self.assertEqual(t.BASE[t.index(x,j,r['z'])], t.AIR)
            self.assertLessEqual(y,-14)
            self.assertTrue(any(t.BASE[t.index(x,y+1,z)] == r['ore']
                                for x in range(r['x']+62,r['x']+77) for z in range(r['z']-8,r['z']+9)))

    def test_borders_and_deep_mining_obey_shared_words(self):
        for r in t.REGIONS[3:]:
            act = dict(x=r['x']+22, y=8, z=r['z']-3)
            while adventure.load(self.path)['words'] < r['words'] - 1:
                self.apply('word', word='gem')
            with self.assertRaises(adventure.ActionError):
                self.apply('mine', **act)
            self.apply('word', word='mine')
            bag = self.apply('mine', **act)
            self.assertEqual(bag['inventory'][str(r['ore'])], 1)
        self.apply('mine', x=48, y=-2, z=30)
        self.apply('build', x=48, y=-2, z=30, item=t.BOARD)
        with self.assertRaises(adventure.ActionError):
            self.apply('mine', x=48, y=t.BOTTOM, z=30)

    def test_craft_new_blocks_and_mine_a_deposit_in_one_action(self):
        state = adventure.load(self.path)
        state.update(words=18, players={self.player: dict(coins=30, inventory={
            str(t.COPPER): 4, str(t.CLAY): 4, str(t.JADE): 2, str(t.CRYSTAL): 1,
            str(t.OPAL): 1, str(t.BASALT): 2})})
        self.path.write_text(json.dumps(state))
        with self.assertRaises(adventure.ActionError):
            self.apply('upgrade', item='vein')
        for i in (t.PLATE,t.PLATE,t.MOSAIC,t.STAR):
            self.apply('craft', item=i)
        state = self.apply('upgrade', item='vein')
        self.assertEqual((state['coins'],state['gear']), (6,['vein']))
        self.assertEqual(state['inventory'][str(t.STAR)], 3)
        state = self.apply('mine', x=132, y=8, z=41)
        self.assertEqual(state['inventory'][str(t.COPPER)], 4)
        self.assertEqual(len(state['edits']), 4)
        self.assertEqual(adventure.view(adventure.load(self.path), 'b'*64)['gear'], ['vein'])
