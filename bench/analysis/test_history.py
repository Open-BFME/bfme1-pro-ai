import json
import re
import tempfile
import unittest
from pathlib import Path

from bench.analysis.history import exclusion, game, read, samples, unique


def job(**changes):
    j = dict(key='1'*20, variant='main', map='map', seed=2000, finished=100, why='end', frame=2501,
             stop=None, noobs=False, slots='4,4,1,0;4,5,0,1', max_frame=9000, every=250, mod=None)
    return j | changes


def event(f, units=(90, 10), defeated=()):
    def player(index, side):
        return dict(n=f'Player_{index}', side=side, dead=256 + int(index in defeated), units=units[index-1],
                    bbuilt=1, blost=0, killed=2, lost=3, bkilled=1, heroes=1, earned=500, i=index, near=[0, 7, 2])
    return dict(ev='end' if defeated else 's', f=f, vcend=f-1 if defeated else 0,
                p=[player(1, 'Isengard'), player(2, 'Gondor')])


def events():
    return [event(f) for f in range(250, 2501, 250)] + [event(2501, defeated=(1,))]


class HistoryTest(unittest.TestCase):
    def test_winner_is_elimination_not_strength_or_seat(self):
        g = game(job(), events(), 'dev')
        self.assertEqual(g.winner, 1)
        self.assertEqual(g.call, (1750, -1))
        self.assertEqual(g.live[1500][0][0].pressure, 7)
        self.assertNotIn(2501, g.live)
        self.assertTrue(g.eligible(2000))
        self.assertFalse(g.eligible(2250))
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            game(job(), [event(1, defeated=(1, 2))], 'dev')

    def test_one_ally_eliminated_is_not_a_team_loss(self):
        j = job(slots='4,4,1,0;4,3,3,0;4,5,0,1;4,6,2,1')
        rows = events()
        for s in rows:
            players = s['p']
            for p in players:
                p['near'] += [11, 4]
            players.extend([players[0] | dict(n='Player_3', side='Mordor', i=3),
                            players[1] | dict(n='Player_4', side='Rohan', i=4, dead=257)])
        g = game(j, rows, 'dev')
        self.assertEqual(g.winner, 1)
        self.assertFalse(g.eligible(1500))
        self.assertEqual(g.live[1500][0][0].pressure, 11)
        rows[-1]['p'][2]['dead'] = 256
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            game(j, rows, 'dev')

    def test_censoring(self):
        for why in ['called', 'maxframe']:
            g = game(job(why=why, frame=2500, stop='p|q'), events()[:-1], 'dev')
            self.assertIsNone(g.winner)
            self.assertFalse(g.eligible(1500))

    def test_overrides(self):
        j = job(env=['BFME_SLOTS=4,5,0,0;4,4,1,1'])
        self.assertEqual(game(j, events(), 'dev').winner, -1)
        with self.assertRaisesRegex(ValueError, 'slots'):
            game(job(slots='4,4,0,0;4,5,1,1'), events(), 'dev')
        for value in ['BFME_BRAIN=archers,arena', 'BFME_ARENA_ROUNDS=2', 'BFME_DUEL=1', 'BFME_PINGS=1', 'BFME_SLOTS=5,4,1,0;4,5,0,1']:
            self.assertIsNotNone(exclusion(job(env=[value]), re.compile('main')))
        self.assertEqual(exclusion(job(), re.compile('other')), 'unreviewed variant')

    def test_deduplication_does_not_look_forward(self):
        early = game(job(), events(), 'dev')
        repeat = game(job(key='2'*20), events(), 'later')
        short = game(job(key='3'*20, frame=1750, stop='p|q', why='called'), events()[:7], 'dev')
        other = game(job(key='4'*20, seed=3000), events(), 'dev')
        audit = {g.key: {} for g in [early, repeat, short, other]}
        self.assertEqual(list(unique([repeat, short, other, early], audit)), [early, other])
        self.assertEqual(audit[repeat.key], audit[short.key])

    def test_ingestion_and_missing_telemetry(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            j = job()
            (root / (j['key']+'.json')).write_text(json.dumps(j))
            path = root / (j['key']+'.jsonl')
            for rows, error in [([], 'missing trace'), (events()[:-1], 'final frame'), (events()[1:], 'irregular'), (events(), 'ok')]:
                if rows:
                    path.write_text('T 1 other\n' + ''.join(json.dumps(s, separators=(',', ':'))+'\n' for s in rows))
                games, audit = read(root, root, re.compile('main'), {2000}, 101, {})
                self.assertIn(error, audit[j['key']]['trace'])
                self.assertEqual(len(games), int(error == 'ok'))
            self.assertEqual(games[0].split, 'holdout')
            with self.assertRaisesRegex(ValueError, 'end reason'):
                samples(path, job(why='maxframe'))


class ForecastTest(unittest.TestCase):
    def test_forecast_needs_same_direction_and_uses_only_prefix(self):
        from bench.analysis.victory import balance_call, signals
        rows = events()
        rows[6] = event(1750, units=(10, 90))
        g = game(job(), rows, 'dev')
        self.assertEqual(g.call, (1750, 1))  # match.called does not reset on a sign change
        self.assertEqual(balance_call(g.live), (2250, -1))
        self.assertEqual(balance_call({f: s for f, s in g.live.items() if f <= 2250}), (2250, -1))
        state = g.live[1500]
        self.assertEqual(signals(state), {k: -v for k, v in signals(state[::-1]).items()})
        self.assertAlmostEqual(signals(state)['balance'], -80/106 - 1/6)

    def test_no_open_result_is_a_win(self):
        from bench.analysis.victory import evaluate
        g = game(job(), events(), 'dev')
        open_rows = [event(f) for f in range(250, 9001, 250)]
        censored = game(job(frame=9000, why='maxframe'), open_rows, 'dev')
        stats = evaluate([g, censored])
        self.assertEqual(stats['checkpoints'][1500]['ends'], 1)
        self.assertEqual(stats['checkpoints'][1500]['censored'], 1)
        self.assertEqual(stats['head_call']['wrong'], [g.key])
        self.assertEqual(stats['head_call']['censored_calls'], 1)
        self.assertEqual(stats['finishing']['other']['won_by_30m'], 0)

    def test_finish_uses_actual_defender_and_fixed_deadline(self):
        from bench.analysis.victory import finishing
        rows = events()
        rows[3]['p'][1]['bbuilt'] = 4
        rows[-1] = event(2501, defeated=(2,))
        g = game(job(), rows, 'dev')
        self.assertEqual(finishing([g])['down_3_or_more'], {'calls': 1, 'won_in_10m': 1, 'won_by_30m': 1})
        self.assertFalse(finishing([game(job(max_frame=3000), rows, 'dev')]))

    def test_cap_beats_same_frame_call(self):
        from bench.analysis.victory import evaluate
        g = game(job(max_frame=1750, frame=1750, why='maxframe'), events()[:7], 'dev')
        self.assertEqual(g.call, (1750, -1))
        stats = evaluate([g])
        for k in ['head_call', 'balance_call']:
            self.assertEqual(stats[k]['censored_calls'], 0)

    def test_matched_deadline_and_invalid_pairs(self):
        from bench.analysis.victory import paired
        a = game(job(), events(), 'dev')
        b = game(job(key='2'*20, frame=2000, max_frame=2000, why='maxframe'), events()[:8], 'dev')
        trial = dict(study='siege', base=a.key, test=b.key, team='1')
        row = paired([a, b], [trial])['siege']
        self.assertEqual(row['base_losses'], 0)  # real loss at 2501, outside common window
        self.assertEqual(row['base_head_leads'], 1)
        self.assertEqual(row['test_balance_leads'], 1)
        with self.assertRaisesRegex(ValueError, 'unique'):
            paired([a, b], [trial, trial])
        for change in [dict(seed=5000), dict(stop='p|q'), dict(noobs=True)]:
            b.job.update(change)
            with self.assertRaisesRegex(ValueError, 'same-scenario'):
                paired([a, b], [trial])
            b.job.update(seed=2000, stop=None, noobs=False)
