"""Run after extract.py: python3 -m unittest bench.test_paid_openings"""
import unittest

from build import assemble, parse
from core import EQ, GE, GT, groups, need, read


class HomeWell(unittest.TestCase):
    def test_opening_and_rebuild_share_one_home_well(self):
        ai = assemble(parse(['@pro-ai.txt']))
        for faction in ('Gondor', 'Rohan'):
            with self.subTest(faction=faction):
                opening, home = ai.SK[faction], ai.faction(faction)
                buy = need(opening, f'NX Opening 5 {faction}Well')
                (guard,) = groups(buy)
                conditions = [read(opening, k) for k in guard.kids]
                skip = need(opening, 'NX Opening Well Ordered')
                for counter in ('nx_WellBuilt', 'nx_Built_FarmToWell'):
                    self.assertIn(('COUNTER', [counter, EQ, 0]), conditions)
                    self.assertIn([('FLAG', ['AI_On', 1]), ('COUNTER', ['nx_Open', EQ, 5]),
                                   ('COUNTER', [counter, GT, 0])],
                                  [[read(opening, k) for k in g.kids] for g in groups(skip)])
                self.assertIn(('COUNTER', ['nx_Swap', EQ, 0]), conditions)
                self.assertEqual(opening.actions(skip), [('INCREMENT_COUNTER', 1, 'nx_Open'),
                                                        ('SET_COUNTER', 'nx_OpenSave', 0)])
                full = need(opening, 'NX Opening Well Full')
                for group in groups(full):
                    conditions = [read(opening, k) for k in group.kids]
                    self.assertIn(('COUNTER', ['nx_PlotFree', EQ, 0]), conditions)
                    self.assertIn(('COUNTER', ['nx_Open', GE, 4]), conditions)
                self.assertEqual(opening.actions(full), [('SET_COUNTER', 'nx_Open', 7),
                                                        ('SET_COUNTER', 'nx_OpenSave', 0)])
                rebuild = need(home, f'NX Well Build {faction}')
                self.assertEqual(opening.actions(buy)[1:3], home.actions(rebuild)[1:])
                self.assertIn(('TIMER_EXPIRED', ['nx_WellDue']), [read(home, k) for k in groups(rebuild)[0].kids])
