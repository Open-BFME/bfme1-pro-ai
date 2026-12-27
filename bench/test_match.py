"""Offline parent regression tests: python3 -m unittest bench.test_match"""
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

from bench import match


class ExactCap(unittest.TestCase):
    def test_explicit_single_matching_cap(self):
        self.assertFalse(match.check_exact_cap(['BFME_BRAIN=0'], 250))
        self.assertTrue(match.check_exact_cap(['BFME_EXACT_CAP=37'], 37))
        for caps, limit in [(['37'], 38), (['37'], 36), (['37', '37'], 37), ([''], 1),
                            (['0'], 0), (['-1'], -1), (['01'], 1), (['2147483648'], 2147483648)]:
            with self.subTest(caps=caps, limit=limit), self.assertRaisesRegex(SystemExit, 'BFME_EXACT_CAP'):
                match.check_exact_cap(['BFME_EXACT_CAP=' + cap for cap in caps], limit)

    def poll(self, trace, exact=True):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'trace'
            args = [match.__file__, '--game', 'unused', '--map', 'unused', '--seed', '1', '--slots', 'unused',
                    '--prefix', tmp, '--out', str(out), '--max-frame', '37']
            if exact:
                args += ['--env', 'BFME_EXACT_CAP=37']
            with patch.object(sys, 'argv', args), patch.dict(os.environ, BFME_EXACT_CAP='99'), \
                 patch('subprocess.Popen') as launch, patch('subprocess.run'), \
                 patch('time.sleep', side_effect=lambda _: out.write_text(trace)), \
                 contextlib.redirect_stdout(io.StringIO()) as stdout:
                runpy.run_path(match.__file__, run_name='__main__')
            self.assertEqual(launch.call_args.kwargs['env'].get('BFME_EXACT_CAP'), '37' if exact else None)
            result = json.loads(stdout.getvalue())
            return result['why'], result['frame']

    def test_exact_sample_and_elimination(self):
        self.assertEqual(self.poll('{"ev":"s","f":37,"exact_cap":37}\n'), ('maxframe', 37))
        for frame in (36, 37):
            self.assertEqual(self.poll('{"ev":"end","f":%d,"exact_cap":37}\n' % frame), ('end', frame))

    def test_no_clamping_or_silent_legacy_runner(self):
        self.assertEqual(self.poll('{"ev":"s","f":37}\n'), ('exact_cap_mismatch', 37))
        self.assertEqual(self.poll('{"ev":"s","f":38,"exact_cap":37}\n'), ('exact_cap_mismatch', 38))
        self.assertEqual(self.poll('{"ev":"s","f":37}\n{"ev":"s","f":38}\n', exact=False), ('maxframe', 38))
