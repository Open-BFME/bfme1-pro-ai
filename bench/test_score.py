"""Offline checks of bench/score: python3 -m unittest bench.test_score
Those that read the game's files need extract.py's game/ and are skipped without it."""
import collections, contextlib, gzip, io, json, pathlib, re, sys, tempfile, unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'bench/score')]
import cells, games, mods, score, stats, trace

GAME = (ROOT / 'game/libraries').is_dir()


class Cells(unittest.TestCase):
    def test_sizes_are_nested_and_every_part_appears(self):
        sets = {size: cells.cells(size) for size in cells.SIZES}
        ids = {size: [c['id'] for c in v] for size, v in sets.items()}
        self.assertEqual({k: len(set(v)) for k, v in ids.items()}, cells.SIZES)
        self.assertEqual(ids['full'][:256], ids['standard'])
        self.assertEqual(ids['standard'][:64], ids['quick'])
        for v in sets.values():
            duels = [c for c in v if len(c['us']) == 1]
            self.assertEqual({(c['us'][0], c['them'][0]) for c in duels}, {(a, b) for a in cells.FACTIONS for b in cells.FACTIONS})
            self.assertEqual({c['opponent'] for c in duels}, {*cells.LEVELS, *cells.STYLES, 'pro'})
            self.assertEqual({c['map'] for c in duels}, set(cells.DUEL))
            self.assertEqual({len(c['us']) for c in v}, {1, 2, 3})
            count = collections.Counter((c['us'][0], c['opponent']) for c in duels if c['opponent'] in cells.LEVELS)
            self.assertEqual(len(set(count.values())), 1)

    def test_standard_is_balanced(self):
        duels = [c for c in cells.cells('standard') if len(c['us']) == 1 and c['opponent'] in cells.LEVELS]
        for key, most in ((lambda c: (c['us'][0], c['map']), 4), (lambda c: (c['opponent'], c['map']), 4), (lambda c: (c['us'][0], c['our_places'][0]), 4)):
            count = collections.Counter(map(key, duels))
            self.assertLessEqual(max(count.values()) - min(count.values()), most)

    def test_blocks_share_no_game_and_seeds_stay_inside(self):
        a, b = cells.cells('quick', 0, 500, 120), cells.cells('quick', 1, 500, 120)
        self.assertFalse({c['id'] for c in a} & {c['id'] for c in b})
        self.assertEqual([(c['us'], c['them'], c['opponent'], c['map'], c['our_places']) for c in a], [(c['us'], c['them'], c['opponent'], c['map'], c['our_places']) for c in b])
        self.assertTrue(all(500 <= c['seed'] < 620 for c in a + b))

    def test_every_game_has_an_archive(self):
        for c in cells.cells('full'):
            kind = mods.kind_of(c['us'], c['them'])
            self.assertEqual(mods.KINDS[kind], c['us'] == c['them'])


class Archives(unittest.TestCase):
    def test_twins_only_in_mirrors(self):
        self.assertEqual(mods.kind_of(['Gondor'], ['Mordor']), 'GI-RM')
        self.assertEqual(mods.kind_of(['Gondor'], ['Isengard']), 'GR-IM')
        self.assertEqual(mods.their_number(['Gondor'], ['Gondor'], 'Gondor'), mods.NUMBER['Rohan'])
        self.assertEqual(mods.their_number(['Gondor'], ['Mordor'], 'Mordor'), mods.NUMBER['Mordor'])
        with self.assertRaises(ValueError):
            mods.kind_of(['Gondor', 'Mordor'], ['Rohan'])

    def test_two_insertions_are_merged_and_anything_else_is_refused(self):
        base = 'A\nEnd\n\nB\nEnd\n'
        a, b = 'A\nEnd\n\nX\nEnd\n\nB\nEnd\n', 'A\nEnd\n\nY\nEnd\n\nB\nEnd\n'
        both = mods.merge(base, a, b, 'x.ini')
        self.assertEqual(sorted(both.split('\n\n')), sorted(['A\nEnd', 'X\nEnd', 'Y\nEnd', 'B\nEnd\n']))
        self.assertEqual(mods.merge(base, a, a, 'x.ini'), a)
        self.assertEqual(mods.merge(base, None, b, 'x.ini'), b)
        with self.assertRaises(ValueError):
            mods.merge(base, 'A\nZ\n\nB\nEnd\n', b, 'x.ini')

    def test_a_twin_is_named_wherever_a_side_is(self):
        text = '  SidesAllowed = Gondor FROM_AI\n  CastleToUnpackForFaction  = Rohan  Camp_Rohan 2000\nFactionVictoryData Mordor\n  X = 1\nEnd\n\nOther = Gondor\n'
        self.assertEqual(mods.name_twins(text), '  SidesAllowed = Gondor FROM_AI\n  SidesAllowed = gondor FROM_AI\n  CastleToUnpackForFaction  = Rohan  Camp_Rohan 2000\n'
                         '  CastleToUnpackForFaction  = rohan  Camp_Rohan 2000\nFactionVictoryData Mordor\n  X = 1\nEnd\n\nFactionVictoryData mordor\n  X = 1\nEnd\n\nOther = Gondor\n')


@unittest.skipUnless(GAME, 'needs game/')
class Opponents(unittest.TestCase):
    def bonus(self, name):
        import rivals
        from core import ME
        c = rivals.assemble(name)
        ini = c.files['data/ini/attributemodifier.ini']
        read = lambda which: {k: float(v) for k, v in re.findall(r'Modifier\s*=\s*(\w+)\s+(-?[\d.]+)%', re.search(rf'^ModifierList {which}\b(.*?)^End', ini, re.M | re.S)[1])}
        ea, undo = read('HardAIMultiPlayer_Bonus'), read('ScoreGrade_Undo')
        gifts = {}
        for s in c.lib('ai_desires').scripts():
            if s.label().startswith('NX Fair - Gift '):
                gifts[int(s.label().split()[-1])] = sum(a[2] for a in c.lib('ai_desires').actions(s) if a[0] == 'PLAYER_GIVE_MONEY') - int(s.label().split()[-1])
        walls = {int(s.label().split()[-1]) for s in c.lib('ai_upgrade_execution').scripts() if s.label().startswith('NX Fair - Pay ')}
        return round(ea['DAMAGE_MULT'] * undo['DAMAGE_MULT'] / 100, 2), round(ea['ARMOR'] + undo['ARMOR'], 2), round(ea['PRODUCTION'] * undo['PRODUCTION'] / 100, 2), gifts, walls

    def test_every_part_of_the_bonus_scales(self):
        self.assertEqual(self.bonus('ea-0')[:3], (100, 0, 100))
        self.assertEqual(self.bonus('ea-33')[:3], (116.67, 16.67, 116.67))
        self.assertEqual(self.bonus('ea-67')[:3], (133.33, 33.33, 133.33))
        self.assertEqual(self.bonus('ea-check'), (150, 50, 150, {}, set()))
        self.assertEqual(set(self.bonus('ea-0')[3].values()), {0})
        self.assertTrue(all(left == round(whole / 3) for whole, left in self.bonus('ea-33')[3].items()))
        self.assertEqual(self.bonus('ea-0')[4], {75, 700, 775, 800, 1600})
        self.assertEqual(self.bonus('ea-67')[4], {25, 233, 258, 267, 533})

    def test_partners_attack_only_when_the_timer_allows(self):
        import core, rivals
        for name in rivals.STYLES:
            c = rivals.assemble(name)
            m = c.lib('ai_attack_execution')
            launch = core.need(m, 'Launch Attack ')
            self.assertEqual([[core.read(m, k) for k in g.kids] for g in core.groups(launch)], [[('TIMER_EXPIRED', ['nx_Again'])]])
            self.assertEqual(m.actions(launch)[-1], ('SET_MILLISECOND_TIMER', 'nx_Again', rivals.STYLES[name]['again']))


class Queue(unittest.TestCase):
    cell = dict(id='x', us=['Gondor'], them=['Gondor'], our_places=[1], their_places=[0], map='map mp a', opponent='ea-0', seed=7)
    arm = dict(variant='v-1', exe_sha256='e' * 64, brain='army,watch', mods={'ea-0': {'GI-GI': ['b', 'f' * 64]}, 'pro': {'GI-GI': ['p', 'd' * 64]}})

    def test_job(self):
        key, command, receipt = games.job(self.cell, self.arm, 'lane')
        self.assertIn('BFME_SLOTS=4,4,1,0;4,3,0,1', command)
        self.assertIn('BFME_BRAINPLAYERS=2', command)
        self.assertIn(f'BFME_EXACT_CAP={games.CAP}', receipt['env'])
        self.assertEqual(key, games.nxq.key(receipt))
        self.assertNotEqual(key, games.job(self.cell, self.arm, 'lane', 2)[0])
        same = games.job(dict(self.cell, opponent='pro'), dict(self.arm, same_brain=['pro']), 'lane')[1]
        self.assertIn('BFME_BRAINPLAYERS=21', same)
        second = games.job(dict(self.cell, opponent='pro'), dict(self.arm, rival_brain={'pro': 'army'}), 'lane')[1]
        self.assertTrue({'BFME_BRAINPLAYERS=2', 'BFME_RIVAL=army', 'BFME_RIVALPLAYERS=1'} <= set(second))
        maths = games.job(self.cell, dict(self.arm, game_maths=True), 'lane')
        self.assertNotEqual(key, maths[0])
        self.assertIn('WINEDLLOVERRIDES=mscoree,mshtml=;msvcr71,msvcp71=n', maths[1])
        self.assertIn('BFME_RIVAL=0', games.job(self.cell, dict(self.arm, rival_brain={'pro': 'army'}), 'lane')[1])

    def test_a_launch_that_stalls_is_tried_again_and_nothing_is_sent_twice(self):
        sent = []

        def server(deadline, what, *rest):
            if what == 'fetch-many':
                for key in rest[1:]:
                    (pathlib.Path(rest[0]) / f'{key}.jsonl').write_text('{}\n')
                return ''
            answers = []
            for key, command, _, _ in json.loads(rest[0])['requests']:
                receipt = next(r for a in (1, 2, 3) for k, _, r in [games.job(self.cell, self.arm, 'lane', a)] if k == key)
                if key not in sent:
                    sent.append(key)
                    answers.append(json.dumps(['submitted', key + ' new']))
                else:
                    first = sent.index(key) == 0
                    answers.append(json.dumps(['failed' if first else 'done', json.dumps(dict(receipt, key=key, why='stall' if first else 'end', frame=-1 if first else 4000, wall=1))]))
            return '\n'.join(answers)

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(games.series, 'nx', server), mock.patch.object(games.time, 'sleep'), contextlib.redirect_stdout(io.StringIO()):
            for _ in range(2):
                done = games.play([self.cell], self.arm, 'lane', pathlib.Path(tmp), 9, 60)
                self.assertEqual(done['x']['frame'], 4000)
        self.assertEqual(len(sent), 2)


class Numbers(unittest.TestCase):
    def test_level_for_half(self):
        def won(until):
            return [(g, float(g < until)) for g in (0, 1 / 3, 2 / 3, 1) for _ in range(12)]
        found = stats.level_for_half(dict(never=won(-1), low=won(0.2), high=won(0.9), always=won(2)))
        self.assertLess(found['never'][2], 0.1)
        self.assertTrue(0 < found['low'][1] < 0.34 and 0.66 < found['high'][1] < 1)
        self.assertGreater(found['always'][0], 0.9)
        self.assertTrue(all(a <= b <= c for a, b, c in found.values()))

    def test_sign_test_and_ranges(self):
        self.assertEqual(stats.sign_test(0, 0), 1)
        self.assertAlmostEqual(stats.sign_test(6, 0), 2 / 64)
        low, high = stats.share_range(5, 10)
        self.assertTrue(0.2 < low < 0.5 < high < 0.8)
        self.assertEqual(stats.quantile([1, 2, 3], 0.5), 2)

    def test_pairs(self):
        def side(name, results):
            return dict(cap=9000, arm=dict(name=name, opponents={o: 'h' for o in [*score.SHARE, *cells.STYLES]}),
                        games=[dict(id=str(i), us=['Gondor'], opponent='ea-0', outcome=o, frame=f) for i, (o, f) in enumerate(results)])
        a, b = side('a', [('L', 3000), ('L', 4000), ('C', 9000)]), side('b', [('W', 5000), ('L', 5000), ('L', 8000)])
        text, out = score.compare(a, b)
        self.assertEqual((out['all']['now'], out['all']['only_now'], out['all']['better'], out['all']['worse']), (1, 1, 2, 1))
        with self.assertRaises(ValueError):
            score.compare(a, dict(b, cap=6000))
        with self.assertRaises(ValueError):
            score.compare(a, dict(b, arm=dict(b['arm'], game_maths=True)))


    def test_noise_needs_the_same_games(self):
        def block(results, seed):
            rows = [dict(us=['Gondor'], them=['Rohan'], opponent='ea-0', map='m', our_places=[0], seed=seed, outcome=o, frame=9) for o in results]
            level = {f: [0, 0.1 * results.count('W'), 1] for f in [*cells.FACTIONS, 'all']}
            return dict(arm=dict(exe_sha256='e', tested_sha256='t'), games=rows, summary=dict(wins_half=level, holds_even=level))
        text = score.noise([block('WLCL', 1), block('LLCW', 2)])
        self.assertIn('0.71 (standard deviation)', text)
        with self.assertRaises(ValueError):
            score.noise([block('WLCL', 1), block('LLC', 2)])


class Reading(unittest.TestCase):
    """A made-up match: Gondor at (0, 0), Mordor at (3000, 0)."""
    cell = dict(id='x', us=['Gondor'], them=['Mordor'], our_places=[0], their_places=[1], map='map mp a', opponent='ea-0', kind='k', seed=7)
    maps = {'map mp a': dict(at=dict(CastleFlagNW=[[0, 0]], CastleFlagSE=[[3000, 0]]))}
    price = {'GondorKnightHorde': (800.0, False, 800.0), 'GondorFarm': (350.0, True, 350.0), 'GondorBoromir': (1500.0, False, 1500.0)}

    def read(self, frames, why='maxframe', dead=0, extra=(), still=True, orders=100):
        out = []
        for f in range(1, frames + 1):
            if f % 100 == 1:
                for i in range(6):
                    if i == 0 or f > 1000:                 # five battalions bought at 3:40
                        x = 100 + i if still else 300 * (f // 100 % 10)
                        out.append(dict(ev='unit', f=f, seen_by=4, id=10 + i, player=4, kind=258, name='GondorKnightHorde', at=[x, 50], order=0, fighting=0, target=0))
            if f % 250 == 0:
                p = [dict(i=i, n=n, side=s, money=1000, earned=5000 + f, dead=256 + (dead if i == 4 and f == frames else 0), base=b, killed=0, lost=0, bkilled=0, blost=0)
                     for i, n, s, b in ((4, 'Player_1', 'Gondor', [0, 0]), (5, 'Player_2', 'mordor', [3000, 0]))]
                out.append(dict(ev='census', f=f, names=['4:GondorFarm'] * min(f // 250, 4)))
                out.append(dict(ev='brain_cost', f=f, orders=[0] * 4 + [orders * f // 250], refused=[0] * 5))
                out.append(dict(ev='brain_cost', f=f, orders=[0] * 5, refused=[0] * 5))      # the second brain's
                out.append(dict(ev='end' if why == 'end' and f == frames else 's', f=f, p=[{}] * 4 + p))
        out += extra
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(trace, 'prices', lambda: self.price):
            path = pathlib.Path(tmp) / 'x.jsonl.gz'
            path.write_bytes(gzip.compress(''.join(json.dumps(z, separators=(',', ':')) + '\n' for z in out).encode()))
            return trace.read(self.cell, dict(key='k', why=why, frame=frames, wall=9), path, self.maps)

    def test_alive_at_the_limit_is_not_a_win(self):
        r = self.read(3000)
        self.assertEqual(r['outcome'], 'C')
        five = r['players'][0]['marks'][5]
        self.assertEqual((r['players'][0]['orders_most'], r['players'][0]['orders']), (100, 120))
        self.assertEqual((five['battalions'], five['farms'], five['mix']), (5, 4, {'cavalry': 1.0}))
        self.assertAlmostEqual(five['soldiers'], 4000 / 6500)
        self.assertAlmostEqual(five['upgrades'], 1 - (4000 + 1400) / 6500)

    def test_a_beaten_side_has_lost(self):
        self.assertEqual(self.read(3000, 'end', dead=1)['outcome'], 'L')
        with self.assertRaises(ValueError):
            self.read(3000, 'end')

    def test_faults(self):
        call = dict(ev='summon', f=2000, player=4, what='RohanRohirrimHorde_Summoned', x=2700, y=0)
        faults = ' '.join(self.read(3000, extra=[call], orders=160)['faults'])
        self.assertIn('called RohanRohirrimHorde_Summoned 300 from a base', faults)
        self.assertIn('did nothing from 3.3', faults)
        self.assertIn('160 orders in 50 seconds', faults)
        self.assertNotIn('did nothing', ' '.join(self.read(3000, still=False)['faults']))
        crash = self.read(2000, 'stall', extra=[dict(ev='fatal', why='brain: too many notes')])
        self.assertEqual((crash['outcome'], crash['faults'][0]), ('X', 'crash: stall; brain: too many notes'))
        self.assertEqual(trace.read(self.cell, dict(key='k', why='stall', frame=-1, wall=240), None, self.maps)['faults'], ['never started'])


if __name__ == '__main__':
    unittest.main()
