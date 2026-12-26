import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import games
import search


def study():
    return json.loads(Path(__file__).with_name('heroes.json').read_text())


DEFAULTS = {'good_heroes.early': 0, 'good_heroes.turn': 70}


class SearchTest(unittest.TestCase):
    def test_draw_reserves_controls_and_confirmation(self):
        config = study()
        plan = search.design(config, DEFAULTS)
        self.assertEqual(plan, search.design(config, DEFAULTS))
        self.assertEqual(len(plan), 4)
        self.assertEqual(len(set(tuple(p.items()) for p in plan.values())), 4)
        config['budget'] -= 1
        self.assertEqual(len(search.design(config, DEFAULTS)), 3)
        config['budget'] = 23
        with self.assertRaisesRegex(ValueError, 'budget'):
            search.design(config, DEFAULTS)

    def test_no_seed_reuse_even_if_map_or_seat_differs(self):
        config = study()
        for bad in (9001, 9099, config['train'][2][0], config['confirm'][1][0], 2147484):
            config['confirm'][0][0] = bad
            with self.assertRaisesRegex(ValueError, 'seed'):
                search.design(config, DEFAULTS)

    def test_reject_unseeded_or_invalid_jobs_before_queueing(self):
        for field, value in [('seed', None), ('variant', ''), ('confirm_frames', 249), ('budget', 32.5),
                             ('baseline_sha256', 'unverified')]:
            with self.assertRaises(ValueError):
                search.design({**study(), field: value}, DEFAULTS)
        config = study()
        config['train'][0][2] = 'Gondor'
        with self.assertRaisesRegex(ValueError, '1v1'):
            search.design(config, DEFAULTS)

    def test_preserve_sibling_parameter(self):
        base = {'combos': {'spears': 0}, 'mass': {}}
        self.assertEqual(games.render(base, {'combos.orcs': 4}), 'combos:spears=0,orcs=4\nmass\n')
        self.assertEqual(games.render(base, {}), 'combos:spears=0\nmass\n')

    def simulate(self, interrupt, holdout):
        config = study()
        arms = search.design(config, DEFAULTS)
        state = dict(plan=dict(config=config, arms=arms), jobs={})
        snapshot = None
        submitted = set()
        def save():
            nonlocal snapshot
            snapshot = json.dumps(state)
        def play(arm, case, limit, job):
            idx = (arm, case[0])
            if 'key' not in job:
                self.assertNotIn(idx, submitted)
                submitted.add(idx)
                job['key'] = str(idx)
                save()
                if len(submitted) == interrupt:
                    raise InterruptedError()
                return
            if limit == config['train_frames']:
                score = {'base': 0, 'c1': .05, 'c2': .4, 'c3': -.1}[arm]
                job['result'] = dict(outcome=0, score=score)
            else:
                self.assertEqual(state['finalist'], 'c2')
                self.assertIn(arm, ('base', 'c2'))
                value = 0 if arm == 'base' else holdout[config['confirm'].index(case)]
                job['result'] = dict(outcome=value, score=value)
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(20):
                try:
                    if search.advance(state, play, save):
                        break
                except InterruptedError:
                    state = json.loads(snapshot)
                self.assertLessEqual(sum('result' not in j for j in state['jobs'].values()), 4)
        self.assertEqual(len(submitted), 32)
        self.assertIn('decision', state)
        return state

    def test_interruption_at_train_and_confirm_resumes_same_result(self):
        observations = [1]*5 + [0]*3
        complete = self.simulate(None, observations)
        self.assertEqual(complete['decision'], 'review finalist')
        self.assertEqual(complete['confirmation']['sign_p'], 1/32)
        for interrupted in (1, 11, 17, 32):
            self.assertEqual(self.simulate(interrupted, observations), complete)

    def test_omitted_seed_never_selects_its_own_winner(self):
        pairs = {arm: [(dict(score=v), dict(score=0)) for v in scores]
                 for arm, scores in [('spike', [1, 0, 0, 0]), ('steady', [.1]*4)]}
        omitted = search.leave_one_out(pairs, study()['train'])
        self.assertEqual(omitted['8311'], dict(selected='steady', delta=.1))
        self.assertEqual(omitted['8312'], dict(selected='spike', delta=0))

    def test_training_winner_cannot_pass_on_timeouts_or_one_lucky_seed(self):
        for results in ([0]*8, [1]+[0]*7, [-1]*8):
            self.assertEqual(self.simulate(None, results)['decision'], 'retain baseline')


class GamesTest(unittest.TestCase):
    def sample(self, frame, end=False, dead=256):
        p = dict(killed=500, lost=2, earned=500, bkilled=12, blost=0, units=200, heroes=1)
        return json.dumps(dict(ev='end' if end else 's', f=frame, p=[
            dict(p, n='Player_1', side='Isengard', dead=256),
            dict(p, n='Player_2', side='Gondor', dead=dead)]), separators=(',', ':'))

    def test_censor_at_exact_cap_without_reading_a_later_loss(self):
        lines = [self.sample(250), self.sample(251, True, 257)]
        case = study()['confirm'][0]
        self.assertEqual(games.summarize(lines, case, 250)['outcome'], 0)
        self.assertEqual(games.summarize(lines, case, 500)['outcome'], -1)
        with self.assertRaisesRegex(ValueError, 'missing'):
            games.summarize(lines[1:], case, 250)
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            games.summarize([self.sample(250, True)], case, 500)
        with self.assertRaisesRegex(ValueError, 'seats'):
            games.summarize(lines, study()['train'][0], 500)

    def test_queue_preserves_key_when_poll_interrupted_and_checks_content(self):
        case = study()['train'][0]
        seed, side, enemy, mp, seat = case
        meta = games.nxq.one_v_one(mp, [(side, enemy)], [seed], max_frame=3750)[seat]
        meta.update(stop=None, every=250, env=[], variant='brain-m7', exe='test', mod='fixed.big')
        key = games.nxq.key(meta)
        state = {'plan': {'config': study(), 'base': {}, 'arms': {}, 'lane': 'test'},
                 'builds': {'base': {'remote': 'r7plain46a9', 'mods': {'All': 'fixed'}},
                            'c1': {'remote': 'challenger', 'mods': {side: 'duel'}}}}
        with TemporaryDirectory() as d, patch.object(games, 'nx') as nx, contextlib.redirect_stdout(io.StringIO()):
            runner = games.Runner(state, Path(d), lambda: None)
            job = {}
            nx.side_effect = [key+' cached', InterruptedError(), 'pending '+json.dumps(meta),
                              key+' cached', 'done '+json.dumps(meta), 'failed '+json.dumps(dict(why='stall'))]
            with self.assertRaises(InterruptedError):
                runner('base', case, 3750, job)
            self.assertIn('--all', nx.call_args_list[0].args)
            self.assertIn('brain-m7', nx.call_args_list[0].args)
            runner('base', case, 3750, job)
            self.assertEqual(nx.call_args.args, ('game', key))
            self.assertEqual(job['submitted'], 'cached')
            with self.assertRaisesRegex(ValueError, 'inconsistent'):
                runner('c1', case, 3750, {})
            self.assertNotIn('--all', nx.call_args_list[3].args)
            with self.assertRaisesRegex(RuntimeError, key+' r7plain46a9 failed: stall'):
                runner('base', case, 3750, job)

    def test_duel_must_not_change_enemy_or_global_files(self):
        ini = 'data/ini/playeraitypes.ini'
        files = {'base': [('libraries/nx_map', b'NX power'), (ini, b'NX_AI_GondorSkirmish NX_AI_MordorSkirmish')],
                 'duel': [('libraries/ny_map', b'NY power'), ('libraries/nx_map', b'new'),
                          (ini, b'NX_AI_GondorSkirmish NY_AI_MordorSkirmish')]}
        with patch.object(games.big, 'entries', side_effect=files.__getitem__):
            games.check_opponent('base', 'duel', 'Gondor')
            with self.assertRaisesRegex(ValueError, 'routing'):
                games.check_opponent('base', 'duel', 'Mordor')
            files['duel'].append(('data/ini/global.ini', b'new'))
            with self.assertRaisesRegex(ValueError, 'extra'):
                games.check_opponent('base', 'duel', 'Gondor')
            files['duel'].pop()
            files['duel'][0] = ('libraries/ny_map', b'different')
            with self.assertRaisesRegex(ValueError, 'opponent'):
                games.check_opponent('base', 'duel', 'Gondor')


if __name__ == '__main__':
    unittest.main()
