"""Offline series tests, including the Python side of the SSH batch (no network)."""
import contextlib
import fcntl
import io
import os
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bench import series
from bench.series import nx as series_nx


def spec(seed=11, seat=0, **changes):
    return dict(id=f'arm-{seed}-{seat}', build='arm-g', variant='arm-v', exe_sha256='a'*64,
                mod_sha256='b'*64, seed=seed, seat=seat, cap=501, params='') | changes


def fixture(s, outcome='C'):
    seat = s['seat']
    rows = [dict(ev='templates', sides='Civilian Neutral Observer Rohan Gondor Isengard Mordor'.split()),
            dict(ev='launch', seed=s['seed']*1000, mapmask=899),
            dict(ev='slots', when='post', d=[[5, 0, -1, -2, -1], [4, 1, seat, 4, 0], [4, 2, 1-seat, 5, 1]]
                 + [[1, -1, -1, -1, -1]] * 5),
            dict(ev='nx', player=4), dict(ev='brain', player=4, by='army', do='move')]
    for f in (250, 500, 501):
        terminal = f == 501 and outcome != 'C'
        rows.append(dict(ev='h', f=f, h=f*3))
        g = dict(i=4, side='Gondor', n=f'Player_{seat+1}', dead=int(terminal and outcome == 'L'),
                 money=10, lost=3, blost=0, bkilled=2)
        e = dict(i=5, side='Isengard', n=f'Player_{2-seat}', dead=int(terminal and outcome == 'W'))
        rows.append(dict(ev='end' if terminal else 's', f=f, vcend=f-1 if terminal else 0,
                         p=[{}]*4+[g, e], exact_cap=501))
        if f != 501:
            rows.append(dict(ev='brain_cost', f=f, orders=[0]*4+[1, 0], refused=[0]*6))
    return rows


class Series(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir='.')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run_dir = self.root/'study'
        self.manifest = self.root/'manifest.json'
        self.args = [str(self.manifest), str(self.run_dir), '--lane', 'test']
        self.jobs = {}
        self.windows = []
        self.submitted = []
        self.write([spec()])
        for name in ('pending', 'running', 'done', 'failed'):
            (self.root/name).mkdir()
        (self.root/'workers').write_text('w1 w2 w3')
        self.remote = SimpleNamespace(Q=self.root, ROOT=self.root, SAME={},
                                      build=lambda _: {'Gondor': str(self.root/'mods'/('b'*64+'.big'))},
                                      sha_cached=lambda p: ('b' if p.suffix == '.big' else 'a')*64)
        self.script = Path('bench/nx').read_text().split("<<'PY'\n")[1].split('\nPY\n')[0]
        self.context = contextlib.ExitStack()
        self.addCleanup(self.context.close)
        self.context.enter_context(contextlib.redirect_stdout(io.StringIO()))
        self.context.enter_context(patch('bench.series.time.sleep'))
        self.context.enter_context(patch('bench.series.nx', side_effect=self.nx))

    def write(self, specs):
        self.manifest.write_text(json.dumps(specs))
        self.jobs = {j['expected']['key']: j for j in series.plan(specs, 'test')}

    def start(self, *args):
        series.main(self.args + ['--run', '--budget', '20', *args])

    def submit(self, cmd, **kwargs):
        key, = [k for k, j in self.jobs.items() if j['cmd'] == cmd[3:]]
        self.submitted.append(key)
        (self.root/'pending'/f'{key}.json').write_text(json.dumps(self.jobs[key]['expected']))
        return key + ' new label'

    def transport(self, packet):
        with patch.dict(sys.modules, nxq=self.remote), patch.object(sys, 'argv', ['-', packet]), \
                patch('subprocess.check_output', side_effect=self.submit), contextlib.redirect_stdout(io.StringIO()) as out:
            exec(self.script, {})
        return out.getvalue()

    def finish(self, key, why='maxframe'):
        path = self.root/'pending'/f'{key}.json'
        j = dict(self.jobs[key]['expected'], why=why, frame=501, wall=5.6,
                 tele=str(series.nxq.Q/'tele'/f'{key}.jsonl'))
        (self.root/('done' if why == 'maxframe' else 'failed')/path.name).write_text(json.dumps(j))
        path.unlink()

    def nx(self, deadline, operation, data, *keys):
        if operation == 'fetch-many':
            for key in keys:
                rows = fixture(self.jobs[key]['spec'])
                (Path(data)/f'{key}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            return
        self.assertEqual(operation, 'series')
        self.windows.append(len(json.loads(data)['requests']))
        for path in list((self.root/'pending').glob('*.json')):
            self.finish(path.stem)
        return self.transport(data)

    def test_dry_run_budget_and_validation(self):
        series.main(self.args)
        for args in (['--run'], ['--run', '--budget', '0'], ['--window', '13'], ['--reserve', '2'],
                     ['--background', '--window', '5']):
            with self.assertRaises(ValueError):
                series.main(self.args + args)
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(self.windows, [])
        for change in (dict(id='../x'), dict(variant='/x'), dict(cap=True), dict(seed=0), dict(seat=2),
                       dict(watch='watch'), dict(params='x;rm'), dict(env='BFME_ALL'), dict(exe_sha256='X'*64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                series.plan([spec(**change)], 'test')
        for second in (spec(12, id=spec()['id']), spec(id='alias', cap=500, variant='alias')):
            with self.assertRaises(ValueError):
                series.plan([spec(), second], 'test')
        with self.assertRaises(ValueError):
            json.loads('{"cap":1,"cap":2}', object_pairs_hook=series.unique_fields)

    def test_exact_key_and_env(self):
        a, b = series.plan([spec(), spec(seat=1, params='size=4', watch=series.watch_policy())], 'test')
        self.assertEqual(a['expected']['env'], ['BFME_BRAINPLAYERS=1', 'BFME_EXACT_CAP=501'])
        self.assertNotEqual(a['expected']['key'], series.plan([spec(params='x=2')], 'test')[0]['expected']['key'])
        for arg in ('--census', '--counters', 'BFME_BRAINPLAYERS=2', 'BFME_TUNE=size=4', 'BFME_EXACT_CAP=501'):
            self.assertIn(arg, b['cmd'])
        self.assertEqual(b['expected']['slots'], '4,4,1,0;4,5,0,1')

    def test_elimination_and_bad_receipts(self):
        for outcome in 'WLC':
            for seat in (0, 1):
                s = spec(seat=seat)
                why = 'maxframe' if outcome == 'C' else 'end'
                self.assertEqual(series.validate(s, dict(frame=501, why=why), fixture(s, outcome))[0], outcome)
        for index, field, value in ((-1, 'vcend', 10), (-1, 'f', 502), (6, 'exact_cap', 502),
                                    (3, 'player', 5), (1, 'mapmask', 900), (2, 'd', []), (7, 'orders', [1]*6)):
            rows = fixture(spec())
            rows[index][field] = value
            with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                series.validate(spec(), dict(frame=501, why='maxframe'), rows)

    def test_invalid_death_byte_is_not_a_cap(self):
        rows = fixture(spec())
        rows[-1]['p'][4]['dead'] = 258
        with self.assertRaisesRegex(ValueError, 'death flag'):
            series.validate(spec(), dict(frame=501, why='maxframe'), rows)

    def test_lock_and_interrupted_plan_publication(self):
        self.run_dir.mkdir()
        fd = os.open(self.run_dir, os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            with self.assertRaisesRegex(ValueError, 'already running'):
                self.start()
        finally:
            os.close(fd)
        with patch('bench.series.os.link', side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.start()
        self.assertEqual(self.windows, [])
        self.assertTrue((self.run_dir/'plan.tmp').is_file())
        self.start()
        self.assertEqual(self.submitted, list(self.jobs))

    def test_foreground_arrival_idle_reserve_and_no_preemption(self):
        self.write([spec(), spec(12)])
        requests = [[key, j['cmd'], 'a'*64, 'b'*64] for key, j in self.jobs.items()]
        packet = dict(requests=requests, background=[], reserve=1)
        def poll():
            return [json.loads(line)[0] for line in self.transport(json.dumps(packet)).splitlines()]
        self.assertEqual(poll(), ['submitted', 'deferred'])
        first, = self.submitted
        packet['background'].append(first)
        path = self.root/'pending'/f'{first}.json'
        path.rename(self.root/'running'/path.name)
        fg = self.root/'pending'/'foreground.json'
        fg.touch()
        self.assertEqual(poll(), ['running', 'deferred'])
        fg = fg.rename(self.root/'running'/fg.name)
        self.assertEqual(poll(), ['running', 'deferred'])
        fg.unlink()
        packet['reserve'] = 2
        self.assertEqual(poll(), ['running', 'deferred'])
        packet['reserve'] = 1
        self.assertEqual(poll(), ['running', 'submitted'])
        self.assertEqual(self.submitted, list(self.jobs))

    def test_resume_after_lost_reply_and_immutable_evidence(self):
        def interrupt(*args):
            self.nx(*args)
            raise TimeoutError('lost reply')
        with patch('bench.series.nx', side_effect=interrupt), self.assertRaises(TimeoutError):
            self.start()
        self.start()
        rows = (self.run_dir/'results.json').read_text()
        self.assertEqual(json.loads(rows)[0]['outcome'], 'C')
        with patch('bench.series.nx', side_effect=AssertionError):
            self.start()
        self.assertEqual((self.run_dir/'results.json').read_text(), rows)
        self.assertIn('excludes queue', (self.run_dir/'report.txt').read_text())
        self.write([spec(params='changed=1')])
        with self.assertRaisesRegex(ValueError, 'study changed'):
            self.start()
        self.write([spec()])
        (self.run_dir/json.loads(rows)[0]['trace']).unlink()
        with self.assertRaisesRegex(ValueError, 'failed games'):
            self.start()
        self.assertEqual(json.loads((self.run_dir/'results.json').read_text())[0]['outcome'], 'X')
        self.assertEqual(self.submitted, list(self.jobs))

    def test_stall_is_not_a_loss_or_retried(self):
        key, = self.jobs
        self.submit(['python', '-B', 'nxq.py', *self.jobs[key]['cmd']])
        self.finish(key, 'stall')
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, 'failed games'):
                self.start()
        row, = json.loads((self.run_dir/'results.json').read_text())
        self.assertEqual(row['outcome'], 'X')
        self.assertIn('stall', row['error'])
        self.assertTrue((self.run_dir/row['job']).is_file())
        self.assertEqual(self.submitted, [key])

    def test_foreground_twelve_then_tail_and_cache(self):
        self.write([spec(seed) for seed in range(1, 15)])
        self.start('--window', '12')
        self.assertEqual(self.windows, [12, 12, 2, 2])
        self.assertEqual(len(json.loads((self.run_dir/'results.json').read_text())), 14)
        self.args[1] = str(self.root/'cache')
        self.start()
        self.assertEqual(self.submitted, list(self.jobs))

    def test_budgeted_idle_sleep_reaches_deadline_without_submitting(self):
        (self.root/'pending'/'other.json').touch()
        now = [10]
        def tick(seconds):
            now[0] += seconds
        with patch('bench.series.time.monotonic', side_effect=lambda: now[0]), \
                patch('bench.series.time.sleep', side_effect=tick), \
                patch('bench.series.nx', series_nx), \
                patch('subprocess.check_output', side_effect=lambda cmd, **kwargs: self.transport(cmd[2])), \
                self.assertRaisesRegex(TimeoutError, 'deadline'):
            self.start('--background', '--seconds', '23')
        self.assertEqual(now, [33])
        self.assertEqual(self.submitted, [])
        self.assertEqual(json.loads((self.run_dir/'results.json').read_text()), [])
        self.assertEqual(len((self.run_dir/'events.jsonl').read_text().splitlines()), 2)

    def test_reject_changed_registration_before_submission(self):
        self.remote.sha_cached = lambda p: 'b'*64
        with self.assertRaisesRegex(ValueError, 'executable mismatch'):
            self.start()
        self.assertEqual(self.submitted, [])

    def test_receipt_configuration_and_preserving_failure(self):
        key, = self.jobs
        self.submit(['python', '-B', 'nxq.py', *self.jobs[key]['cmd']])
        self.finish(key)
        path = self.root/'done'/f'{key}.json'
        raw = json.loads(path.read_text())
        raw['env'].append('BFME_BRAINPLAYERS=2')
        path.write_text(json.dumps(raw))
        with self.assertRaisesRegex(ValueError, 'failed games'):
            self.start()
        row, = json.loads((self.run_dir/'results.json').read_text())
        self.assertIn('wrong receipt env', row['error'])
        self.assertEqual((self.run_dir/row['job']).read_bytes(), path.read_bytes())
        self.assertTrue((self.run_dir/f'{key}.jsonl').is_file())

    def test_watch_measurements_and_opponent_guard(self):
        s = spec(watch=series.watch_policy())
        rows = fixture(s)
        events = [dict(ev='brain', f=300, player=4, by='realm', do='raze')]
        for f in (101, 401):
            events += [dict(ev='unit', f=f, seen_by=4, player=4, name='GondorKnightHorde', target=9, fighting=3),
                       dict(ev='unit', f=f, seen_by=4, player=5, name='LumberMill', id=9, kind=64)]
        for f in (250, 500, 501):
            events += [dict(ev='c', f=f, c={'Player_1|nx_Brain': 1}),
                       dict(ev='census', f=f, names=['5:LumberMill', '4:GondorFarmMultiplayer'])]
        rows[-1:-1] = events
        receipt = dict(frame=501, why='maxframe')
        outcome, grouped = series.validate(s, receipt, rows)
        self.assertEqual(outcome, 'C')
        obs = series.observations(grouped)
        self.assertEqual((obs['first_knight'], obs['engagement'], obs['contact'], obs['second_contact']),
                         (101, 101, 101, 401))
        self.assertEqual((obs['farms'], obs['mills'], obs['since_raze'], obs['lost']), (1, 1, 0, 3))
        grouped['c'][1]['c']['Player_2|nx_AllyJoin'] = 1
        with self.assertRaisesRegex(ValueError, 'Isengard NX'):
            series.validate(s, receipt, rows)

    def test_background_drains_and_publishes_partial_before_readmission(self):
        self.write([spec(), spec(12)])
        foreground = self.root/'pending'/'foreground.json'
        calls = 0

        def schedule(deadline, operation, data, *keys):
            nonlocal calls
            if operation == 'fetch-many':
                return self.nx(deadline, operation, data, *keys)
            calls += 1
            if calls == 2:
                foreground.touch()
            elif calls == 3:
                self.assertEqual(len(self.submitted), 1)
                self.assertIn('1/2', (self.run_dir/'report.txt').read_text())
            elif calls == 4:
                self.assertEqual(len(self.submitted), 1)
                foreground.unlink()
            for path in list((self.root/'pending').glob('*.json')):
                if path != foreground:
                    self.finish(path.stem)
            return self.transport(data)

        with patch('bench.series.nx', side_effect=schedule):
            self.start('--background', '--window', '2')
        self.assertEqual(calls, 5)
        self.assertEqual(self.submitted, list(self.jobs))
        self.assertIn('2/2', (self.run_dir/'report.txt').read_text())
