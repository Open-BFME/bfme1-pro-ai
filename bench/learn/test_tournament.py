import fcntl
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import tournament as t


def config():
    arms = {name: {name: high} for name, (_, _, high) in t.BOUNDS.items()}
    return dict(build='example', variant='example-native', exe_sha256='a'*64, mod_sha256='b'*64,
                screen_cap=6500, screen=[1, 2, 3, 4], holdout=[5, 6, 7, 8], arms=arms)


class TournamentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = t.design(config(), 'test')
        self.base, self.left, self.right = self.plan['arms']
        self.jobs = t.manifest(self.plan, 'screen', self.plan['arms'])

    def test_balanced_matched_plan_and_no_effects(self):
        path = self.root/'input.json'
        t.freeze(path, config())
        output = subprocess.check_output([sys.executable, '-B', t.__file__, path, self.root/'out',
                                          '--lane', 'test'], timeout=10)
        self.assertEqual(json.loads(output)['maximum_games'], 24)
        self.assertFalse((self.root/'out').exists())
        self.assertEqual([(j['seed'], j['seat']) for j in self.jobs],
                         [(i, (i-1)%2) for i in range(1, 5) for _ in range(3)])
        with self.assertRaisesRegex(ValueError, 'reserve'):
            t.run_study(self.plan, self.root/'out', 23, 120)
        self.assertFalse((self.root/'out').exists())

    def test_no_seed_leakage_or_default_aliases(self):
        for change in (dict(holdout=[4, 5, 6, 7]), dict(screen=[1, 2, 3, 1]), dict(screen=[1, 2, 3]),
                       dict(screen_cap=9000), dict(arms={'x': {}}), dict(arms={'base': {}}),
                       dict(arms={'x': {'bonus': 1}}), dict(extra='setting'), dict(build='stock'),
                       dict(arms={'x': {k: d for k, (_, d, _) in t.BOUNDS.items()}}),
                       dict(arms={'x': {self.left: t.BOUNDS[self.left][2]},
                                  'y': {self.left: t.BOUNDS[self.left][2], self.right: t.BOUNDS[self.right][1]}})):
            with self.assertRaises(ValueError):
                t.design(config() | change, 'test')
        with self.assertRaises(ValueError):
            json.loads('{"x":2,"x":1}', object_pairs_hook=t.unique)

    def results(self, run, jobs, left='LLLL'):
        run.mkdir(exist_ok=True)
        rows = []
        for i, job in enumerate(jobs):
            arm = job['id'].split('-')[0]
            trace = run/f'{i}.jsonl'
            events = [dict(ev='brain', do=arm)]
            if job['params']:
                events.insert(0, dict(ev='tune', params=job['params']))
            trace.write_text(''.join(json.dumps(e)+'\n' for e in events))
            outcome = left[i//3] if arm == self.left else 'C'
            rows.append(dict(id=job['id'], key=f'{i:020x}', outcome=outcome, trace=trace.name))
        (run/'results.json').write_text(json.dumps(rows))
        return rows

    def test_no_pruning_ties_or_uncertainty(self):
        for left in ('CCCC', 'LLLL', 'LLLC', 'LLLW'):
            self.results(self.root, self.jobs, left)
            expected = ['base', self.right] if left == 'LLLL' else list(self.plan['arms'])
            self.assertEqual(t.evaluate(self.jobs, self.root, True)['advance'], expected)
            self.assertNotIn('advance', t.evaluate(self.jobs, self.root, False))

    def test_same_seat_or_mixed_evidence_cannot_eliminate_an_arm(self):
        plan = t.design(config() | dict(screen=list(range(11, 19))), 'test')
        jobs = t.manifest(plan, 'screen', plan['arms'])
        self.results(self.root, jobs, 'LCLCLCLC')
        self.assertIn(self.left, t.evaluate(jobs, self.root, True)['advance'])
        rows = self.results(self.root, jobs, 'LLLLCCCC')
        rows[-3]['outcome'] = 'L'  # an avoided control loss offsets otherwise consistent harm
        (self.root/'results.json').write_text(json.dumps(rows))
        self.assertIn(self.left, t.evaluate(jobs, self.root, True)['advance'])

    def test_fail_closed_on_partial_x_duplicate_or_missing_ack(self):
        rows = self.results(self.root, self.jobs)
        for bad in (rows[:-1], rows[:1]+rows[:-1], [dict(rows[0], outcome='X')]+rows[1:],
                    [dict(rows[0], key=rows[1]['key'])]+rows[1:]):
            (self.root/'results.json').write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                t.evaluate(self.jobs, self.root, True)
        self.results(self.root, self.jobs)
        (self.root/'1.jsonl').write_text('{"ev":"brain"}\n')
        with self.assertRaisesRegex(ValueError, 'acknowledgement'):
            t.evaluate(self.jobs, self.root, True)

    def test_scheduling_limits_lock_and_timeout(self):
        self.assertEqual(self.plan['window'], 4)
        for options in (dict(window=13), dict(window=0), dict(background=True, window=5),
                        dict(background=True, reserve=0), dict(reserve=2)):
            with self.assertRaises(ValueError):
                t.design(config(), 'test', **options)
        plan = t.design(config(), 'test', window=12)
        with patch.object(t.subprocess, 'run', side_effect=subprocess.TimeoutExpired('series', 61)) as series:
            with (self.root/'lock').open('a') as lock, self.assertRaisesRegex(ValueError, 'already running'):
                fcntl.flock(lock, fcntl.LOCK_EX)
                t.run_study(plan, self.root, 24, 1)
            series.assert_not_called()
            with self.assertRaises(subprocess.TimeoutExpired):
                t.run_study(plan, self.root, 24, 1)
            cmd, = series.call_args.args
            self.assertEqual(cmd[cmd.index('--window')+1], '12')
            self.assertNotIn('--background', cmd)
            self.assertNotIn('--reserve', cmd)
            self.assertFalse((self.root/'screen-report.json').exists())
            self.assertFalse((self.root/'holdout.json').exists())

    def test_interrupt_resume_and_freeze(self):
        self.plan = t.design(config(), 'test', background=True, reserve=2)
        directory = self.root/'out'
        shutil.copytree(t.ROOT/'bench/learn', self.root/'bench/learn')
        for name in ('nx', 'series.py', 'nxq.py', 'match.py'):
            (self.root/'bench'/name).touch()
        calls = []

        def series(argv, **kwargs):
            self.assertTrue(kwargs['check'])
            self.assertIn('--background', argv)
            self.assertEqual(argv[argv.index('--reserve')+1], '2')
            self.assertEqual(argv[argv.index('--window')+1], '1')
            jobs, run = t.read(argv[3]), argv[4]
            self.assertEqual(int(argv[argv.index('--budget')+1]), len(jobs))
            calls.append(run.name)
            self.results(run, jobs)
            if len(calls) == 1:
                raise subprocess.CalledProcessError(1, argv)
            if run.name == 'holdout':
                self.assertEqual(t.read(directory/'screen-report.json')['advance'], ['base', self.right])
                self.assertEqual({j['seed'] for j in jobs}, {5, 6, 7, 8})
                self.assertEqual(len(jobs), 8)

        with patch.object(t, 'ROOT', self.root), patch.object(t.subprocess, 'run', series):
            with self.assertRaises(subprocess.CalledProcessError):
                t.run_study(self.plan, directory, 24, 120)
            self.assertFalse((directory/'screen-report.json').exists())
            self.assertFalse((directory/'holdout.json').exists())
            with self.assertRaisesRegex(ValueError, 'frozen'):
                t.run_study(dict(self.plan, reserve=1), directory, 24, 120)
            with self.assertRaisesRegex(ValueError, 'frozen'):
                t.run_study(dict(self.plan, lane='changed'), directory, 24, 120)
            t.run_study(self.plan, directory, 24, 120)
            self.assertEqual(calls, ['screen', 'screen', 'holdout'])
            self.assertTrue((directory/'holdout-report.json').exists())


if __name__ == '__main__':
    unittest.main()
