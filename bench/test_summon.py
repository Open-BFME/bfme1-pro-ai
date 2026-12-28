"""Run after extract.py: python3 -m unittest bench.test_summon"""
import unittest

from build import assemble, parse


class SummonField(unittest.TestCase):
    def test_every_base_and_outpost_keeps_summons_away(self):
        lists = assemble(parse(['@pro-ai.txt'])).lib('lib_object_lists')
        centres = {a[2] for s in lists.scripts() for a in lists.actions(s)
                   if a[:2] == ('OBJECTLIST_ADDOBJECTTYPE', 'NX Base Centres')}
        flags = {f'{kind}Flag{side}' for kind in ('Castle', 'Camp') for side in ('', 'NE', 'NW', 'SE', 'SW')}
        keeps = {f'{side}{kind}Keep' for side in ('Gondor', 'Rohan', 'Isengard', 'Mordor') for kind in ('Camp', 'CastleBase')}
        self.assertEqual(centres, flags | keeps | {'OutpostFlag', 'ExpansionFlag'})
