import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import arena


class ArenaTest(unittest.TestCase):
    def test_deploy(self):
        line = arena.deploy('troll:3/drum:2', 0, 20)
        self.assertEqual(line, arena.deploy('troll:3/drum:2', 0, 20))
        self.assertEqual([u.price for u, x, y in line], [1200] * 3 + [1300] * 2)
        self.assertEqual(arena.faction(line), 'Mordor')
        self.assertGreater(line[-1][1], line[0][1])
        self.assertNotEqual(line, arena.deploy('troll:3/drum:2', 0, 21))

    def test_bad_force_and_policy(self):
        for force in ('horse', 'troll:0', 'pike:4,bow', 'elf//elf', 'elf,rider,pike'):
            with self.subTest(force=force), self.assertRaises(ValueError):
                arena.faction(arena.deploy(force, 0, 1))
        for names in ('', 'not_registered', 'pikes,pikes'):
            with self.assertRaises(ValueError):
                arena.policy(names)

    def test_run_pairs_only_the_requested_policy(self):
        args = argparse.Namespace(lane='example', variant='example-v1', build='mod', scenario='cavalry',
                                  force_a='knight:2', force_b='pike,uruk/bow', control='0', test='cavalry',
                                  opponent='pikes', seeds=[20], rounds=3, repeat=False, dry_run=False)
        with patch.object(arena, 'nx', return_value='key queued') as nx, contextlib.redirect_stdout(io.StringIO()):
            arena.run(args)
        a, b = [c.args for c in nx.call_args_list]
        self.assertIn('Gondor,Isengard', a)
        self.assertIn('BFME_POLICY_B=pikes', a)
        self.assertIn('750', a)
        self.assertEqual(set(a) ^ set(b), {'BFME_POLICY_A=0', 'BFME_POLICY_A=cavalry'})

    def setUp(self):
        self.rosters = [arena.deploy('troll', 0, 1), arena.deploy('fire', 1, 1)]
        self.trace = [dict(ev='launch', seed=1000)]
        for s in range(2):
            self.trace.append(dict(ev='force', f=35, side=s, policy='0', player=s + 4))
        for f in range(45, 246, 5):
            for s, ((u, x, y),) in enumerate(self.rosters):
                if s == 1 and f == 245:
                    continue
                hp = 1000 if f == 245 else u.hp
                self.trace.append(dict(ev='fighter', f=f, side=s, slot=0, id=100+s, player=s+4,
                                       name=u.name, hp=hp, men=u.men, upgrades=u.upgraded * 2 * u.men, at=[x, y]))
            self.trace.append(dict(ev='arena', f=f, outsiders=0, alive=1 if f == 245 else 2, orders=[0, 0]))
        self.trace.append(dict(ev='h', f=250, h=987))

    def fight(self):
        return arena.fight(self.rosters, ('0', '0'), self.trace, 0)[1]

    def test_value_and_elimination(self):
        result = self.fight()
        self.assertEqual((result['lost'], result['inflicted'], result['net']), (600, 1300, 700))
        self.assertEqual(result['destroyed_cost'], [0, 1300])
        self.assertEqual(result['outcome'], 'win')

    def test_stage_integrity(self):
        for index, field, bad in [(4, 'upgrades', 9), (3, 'men', 2), (3, 'hp', 1), (-2, 'outsiders', 1),
                                  (-2, 'alive', 2), (-3, 'id', 900), (5, 'orders', [7, 0])]:
            with self.subTest(field=field), patch.dict(self.trace[index], {field: bad}), self.assertRaises(ValueError):
                self.fight()
        self.trace.pop(-2)
        with self.assertRaisesRegex(ValueError, 'combat seconds'):
            self.fight()

    def test_round_reset(self):
        again = [dict(e, f=e['f'] + 250) for e in self.trace if 'f' in e]
        start, result = arena.fight(self.rosters, ('0', '0'), again, 250)
        self.assertEqual(result['first_hit_s'], 40)
        self.assertEqual(len(start), 2)
        with patch.dict(again[4], orders=[2, 0]), self.assertRaisesRegex(ValueError, 'budget not reset'):
            arena.fight(self.rosters, ('0', '0'), again, 250)

    def test_independent_repeat(self):
        self.trace.insert(-1, dict(ev='s', f=250, p=[dict(n='Player_1', i=4, side='Mordor'),
                                                       dict(n='Player_2', i=5, side='Rohan')]))

        def fetch(key):
            env = arena.environment(self.rosters, 1, '0', '0', key == 'b')
            job = dict(key=key, seed=1000, variant='fixture', mod='mod', exe='exe', map='map', slots='slots',
                       why='maxframe', max_frame=250, frame=250, wall=5, env=env)
            return job, self.trace if key == 'a' else other

        other = [e.copy() for e in self.trace]
        rows = [dict(key=k, seed=1, build='example', variant='fixture', arm=i, policy='0', enemy='0', rounds=1,
                     forces=['troll', 'fire']) for i, k in enumerate('ab')]
        with tempfile.TemporaryDirectory() as tmp, patch.object(arena, 'fetch', fetch), contextlib.redirect_stdout(io.StringIO()) as out:
            manifest = Path(tmp) / 'pair.jsonl'
            manifest.write_text('\n'.join(map(json.dumps, rows)))
            arena.score([manifest])
            with patch.dict(rows[0], build='r7plain46a9'), self.assertRaisesRegex(ValueError, 'wrong no-bonus'):
                arena.measure(rows[0], *fetch('a'), False)
            self.assertEqual(json.loads(out.getvalue().splitlines()[-1])['delta'], 0)
            with self.assertRaisesRegex(ValueError, 'duplicate pair'):
                arena.score([manifest, manifest])
            with patch.dict(other[1], player=5), self.assertRaisesRegex(ValueError, 'wrong side'):
                arena.score([manifest])
            other[-1]['h'] += 1
            with self.assertRaisesRegex(ValueError, 'repeat diverged'):
                arena.score([manifest])
            other[3]['at'] = [0, 0]
            with self.assertRaisesRegex(ValueError, 'start states differ'):
                arena.score([manifest])
