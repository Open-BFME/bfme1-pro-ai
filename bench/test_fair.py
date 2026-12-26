"""Run from the repository root after extract.py: python3 -m unittest bench.test_fair"""
import re
import unittest

from build import assemble, parse
from core import ALWAYS, ME, groups, need, read


def modifiers(text, name):
    body = re.search(rf'^ModifierList {name}\b(.*?)^End', text, re.M | re.S)[1]
    return {k: float(v) for k, v in re.findall(r'Modifier\s*=\s*(\w+)\s+(-?[\d.]+)%', body)}


class HardBonuses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ai = assemble(parse(['@pro-ai.txt']))

    def test_normal_combat_and_production(self):
        ini = self.ai.files['data/ini/attributemodifier.ini']
        ea = modifiers(ini, 'HardAIMultiPlayer_Bonus')
        undo = modifiers(ini, 'ProAIFair_Undo')
        self.assertEqual(ea, {'DAMAGE_MULT': 150, 'ARMOR': 50, 'PRODUCTION': 150})
        self.assertAlmostEqual(ea['DAMAGE_MULT'] * undo['DAMAGE_MULT'] / 100, 100, places=4)
        self.assertEqual(ea['ARMOR'] + undo['ARMOR'], 0)
        self.assertAlmostEqual(ea['PRODUCTION'] * undo['PRODUCTION'] / 100, 100, places=4)

    def test_only_hard_pro_ai_gets_the_correction(self):
        objects = self.ai.files['data/ini/default/object.ini']
        module = objects.split('ModuleTag_ProAIFair', 1)[1].split('End', 1)[0]
        self.assertIn('TriggeredBy = Upgrade_HardAIMultiPlayer Upgrade_ProAIFair', module)
        self.assertIn('RequiresAllTriggers = Yes', module)
        self.assertIn('AttributeModifier = ProAIFair_Undo', module)
        desires = self.ai.lib('ai_desires')
        script = need(desires, 'NX - Fair')
        grant = [('GIVE_PLAYER_UPGRADE', ME, 'Upgrade_ProAIFair'), ('SET_FLAG', 'nx_Fair', 1)]
        self.assertEqual(desires.actions(script), grant)
        expected = desires.make('NX - Fair', ALWAYS, grant, oneshot=True, hard_only=True)
        self.assertEqual(script.head, expected.head)

    def test_every_money_gift_is_preserved_only_for_lower_difficulties(self):
        original = assemble(parse(['@pro-ai.txt', 'fair:production=150,gifts=100']))
        desires = self.ai.lib('ai_desires')
        sites = 0
        for name, lib in original.M.items():
            if name == 'multiplayer_human':
                continue
            for script in lib.scripts():
                for i, node in enumerate(script.kids):
                    if not node.name.startswith('ScriptAction'):
                        continue
                    action, params = read(lib, node)
                    if action != 'PLAYER_GIVE_MONEY':
                        continue
                    sites += 1
                    current = self.ai.lib(name)
                    replacement = need(current, script.label())
                    self.assertEqual(replacement.head, script.head)
                    self.assertEqual(replacement.kids[i].name, node.name)
                    call, (target,) = read(current, replacement.kids[i])
                    self.assertEqual(call, 'CALL_SUBROUTINE')
                    sub = need(desires, target)
                    expected = desires.make(target, [[('FLAG', 'nx_Fair', 0)]], [(action, *params)], sub=True)
                    self.assertEqual(sub.head, expected.head)
                    (condition,) = groups(sub)
                    self.assertEqual([read(desires, k) for k in condition.kids], [('FLAG', ['nx_Fair', 0])])
                    self.assertEqual([(k.name, read(desires, k)) for k in sub.kids if k.name.startswith('ScriptAction')],
                                     [('ScriptAction', (action, params))])
        self.assertEqual(sites, 33)

    def test_hard_pays_for_castle_walls(self):
        upgrades = self.ai.lib('ai_upgrade_execution')
        walls = [s for s in upgrades.scripts() if any(a[0] == 'UPGRADE_NEAREST_WALL' for a in upgrades.actions(s))]
        self.assertEqual(len(walls), 12)
        prices = set()
        for script in walls:
            [pay] = [a[1] for a in upgrades.actions(script) if a[0] == 'CALL_SUBROUTINE']
            self.assertEqual(upgrades.actions(need(upgrades, pay)), [('PLAYER_GIVE_MONEY', ME, -int(pay.split()[-1]))])
            prices.add(int(pay.split()[-1]))
            for group in groups(script):
                conditions = [(q[0], *q[1]) for q in (read(upgrades, k) for k in group.kids)]
                fair = [q[2] for q in conditions if q[:2] == ('FLAG', 'nx_Fair')]
                self.assertEqual(len(fair), 1)
                self.assertEqual(fair[0], int(any(q[0] == 'PLAYER_HAS_CREDITS' for q in conditions)))
        self.assertEqual(prices, {75, 700, 775, 800, 1600})
