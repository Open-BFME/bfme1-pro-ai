import json
from pathlib import Path
import tempfile
import unittest

from bench.checkpoint import guard


def gate(frame, value, yes):
    return dict(ev='gate', f=frame, player=4, value=value, yes=yes)


class TestGuard(unittest.TestCase):
    def setUp(self):
        self.rows = [gate(6, -1, -1), gate(11, 2, 0), dict(ev='brain', f=11, do='hold'),
                     gate(16, 5, 1), gate(21, 6, 1), dict(ev='s', f=22, exact_cap=22)]

    def test_first_changed_predicate(self):
        first = guard.classify(self.rows, 5)
        self.assertEqual(first, {0: 1, 1: 1, 2: 1, 6: 3, 7: 3, 8: 3, 9: 3})
        self.assertEqual(guard.classify(self.rows, 3), first)
        other = [*self.rows[:3], gate(16, 5, 0), dict(ev='end', f=17)]
        guard.compare(self.rows, other, first[7])
        for n in (0, 2, 3):
            with self.subTest(n=n), self.assertRaises(ValueError):
                guard.compare(self.rows, [*other[:n], dict(other[n], value=10), *other[n+1:]], first[7])

    def test_no_op_requires_full_trace_and_terminal(self):
        guard.compare(self.rows, self.rows.copy(), None)
        for other in (self.rows[:-1], self.rows + self.rows[-1:],
                      self.rows[:-1] + [dict(ev='end', f=22)],
                      [*self.rows[:2], dict(ev='brain', f=11, do='move'), *self.rows[3:]]):
            with self.assertRaises(ValueError):
                guard.compare(self.rows, other, None)

    def test_guard_rejects_incomplete_reordered_or_wrong_decisions(self):
        for bad in (self.rows[1:], self.rows[:-2] + self.rows[-1:], [self.rows[0], *self.rows],
                    [*self.rows[:2], self.rows[3], self.rows[2], *self.rows[4:]],
                    [gate(6, -1, 0), *self.rows[1:]], [gate(6, 5, 0), *self.rows[1:]],
                    [dict(gate(6, 5, 1), player=5), *self.rows[1:]]):
            with self.assertRaises(ValueError):
                guard.classify(bad, 5)

    def test_timing_exclusions_are_narrow(self):
        rows = [dict(ev='t', f=1), dict(ev='brain_cost', f=1, orders=[7], kcycles_a_frame=8, most=10),
                dict(ev='other', most=2)]
        self.assertEqual(list(guard.ordered(rows)), [dict(ev='brain_cost', f=1, orders=[7]),
                                                     dict(ev='other', most=2)])

    def test_single_digit_only(self):
        for bad in ('x=0', 'threshold=-1', 'threshold=00', 'threshold=1,threshold=2', 'threshold=１'):
            with self.assertRaises(ValueError):
                guard.threshold({'params': bad}, 6)
        self.assertEqual(guard.threshold({'params': ''}, 6), 6)
        self.assertEqual(guard.threshold({'params': 'threshold=0'}, 6), 0)


class TestMatch(unittest.TestCase):
    def setUp(self):
        self.case = dict(id='base', variant='test-gate', exe_sha256='a'*64, mod_sha256='b'*64,
                         seed=12, seat=0, cap=251, params='', watch='test,watch')
        self.job = dict(exe='a'*64, variant='test-gate', mod=str(guard.nxq.Q/'mods'/('b'*64+'.big')),
                        map='map mp fords of isen', slots='4,4,0,0;4,5,1,1', seed=12000, noobs=False,
                        every=250, max_frame=251, stop=None, frame=251, why='maxframe',
                        env=['BFME_BRAIN=test,watch', 'BFME_BRAINPLAYERS=1', 'BFME_CENSUS=1',
                             'BFME_COUNTERS=1', 'BFME_EXACT_CAP=251'])
        self.job['key'] = guard.nxq.key(self.job)
        self.result = dict(id='base', key=self.job['key'], frame=251, outcome='C')
        slots = [[5, 0, -1, -2, -1], [4, 1, 0, 4, 0], [4, 2, 1, 5, 1]] + [[1, -1, -1, -1, -1]]*5
        players = [{}]*4 + [dict(i=4, n='Player_1', side='Gondor', dead=0),
                            dict(i=5, n='Player_2', side='Isengard', dead=0)]
        self.rows = [dict(ev='h', f=-1, h=1), dict(ev='templates', sides='Civilian Neutral Observer Rohan Gondor Isengard Mordor'.split()),
                     dict(ev='launch', seed=12000, mapmask=899), dict(ev='slots', when='pre', d=slots),
                     dict(ev='slots', when='post', d=slots), dict(ev='h', f=-2, h=1), dict(ev='brain', player=4),
                     dict(ev='nx', player=4), dict(ev='unit', seen_by=4),
                     dict(ev='brain_cost', f=250, orders=[0,0,0,0,1,0], refused=[0]*6)]
        for frame in (250, 251):
            self.rows += [dict(ev='h', f=frame, h=1), dict(ev='census', f=frame),
                          dict(ev='c', f=frame, c={'Player_1|nx_Brain': 1}),
                          dict(ev='s', f=frame, p=players, vcend=0, exact_cap=251)]

    def test_reject_changed_series_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = dict(self.result, job='job.json', trace='trace.jsonl', trace_sha256='a'*64)
            (root/'results.json').write_text(json.dumps([row]))
            (root/'job.json').write_text(json.dumps(self.job))
            (root/'trace.jsonl').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'changed trace receipt'):
                guard.load([self.case], root, 'base', 6)

    def test_reject_wrong_game_or_failed_attempt(self):
        guard.validate_match(self.case, self.result, self.job, self.rows)
        for override in [dict(stop='early'), dict(slots='4,4,1,0;4,5,0,1'), dict(exe='c'*64),
                         dict(env=self.job['env']+['BFME_BRAINPLAYERS=2']), dict(why='stall')]:
            with self.assertRaises(ValueError):
                guard.validate_match(self.case, self.result, dict(self.job, **override), self.rows)
        for rows in [self.rows[:-1], self.rows[:-1]+[dict(self.rows[-1], exact_cap=252)],
                     self.rows[:-1]+[dict(ev='nx', player=5), self.rows[-1]]]:
            with self.assertRaises(ValueError):
                guard.validate_match(self.case, self.result, self.job, rows)
