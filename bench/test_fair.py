"""Run from the repository root after extract.py: python3 -m unittest bench.test_fair"""
import re
import unittest

from build import assemble, parse
from core import ALWAYS, ME, need


def modifiers(text, name):
    body = re.search(rf'^ModifierList {name}\b(.*?)^End', text, re.M | re.S)[1]
    return {k: float(v) for k, v in re.findall(r'Modifier\s*=\s*(\w+)\s+(-?[\d.]+)%', body)}


class HardBonuses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ai = assemble(parse(['@pro-ai.txt']))

    def test_normal_combat_stock_production(self):
        ini = self.ai.files['data/ini/attributemodifier.ini']
        ea = modifiers(ini, 'HardAIMultiPlayer_Bonus')
        undo = modifiers(ini, 'ProAIFair_Undo')
        self.assertEqual(ea, {'DAMAGE_MULT': 150, 'ARMOR': 50, 'PRODUCTION': 150})
        self.assertAlmostEqual(ea['DAMAGE_MULT'] * undo['DAMAGE_MULT'] / 100, 100, places=4)
        self.assertEqual(ea['ARMOR'] + undo['ARMOR'], 0)
        self.assertEqual(ea['PRODUCTION'] * undo['PRODUCTION'] / 100, 150)

    def test_only_hard_pro_ai_gets_the_correction(self):
        objects = self.ai.files['data/ini/default/object.ini']
        module = objects.split('ModuleTag_ProAIFair', 1)[1].split('End', 1)[0]
        self.assertIn('TriggeredBy = Upgrade_HardAIMultiPlayer Upgrade_ProAIFair', module)
        self.assertIn('RequiresAllTriggers = Yes', module)
        self.assertIn('AttributeModifier = ProAIFair_Undo', module)
        desires = self.ai.lib('ai_desires')
        script = need(desires, 'NX - Fair')
        grant = [('GIVE_PLAYER_UPGRADE', ME, 'Upgrade_ProAIFair')]
        self.assertEqual(desires.actions(script), grant)
        expected = desires.make('NX - Fair', ALWAYS, grant, oneshot=True, hard_only=True)
        self.assertEqual(script.head, expected.head)
