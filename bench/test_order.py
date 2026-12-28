"""python3 -m unittest bench.test_order: two players with the same game files get the same mod, whatever order their disks list files in. Needs extract.py's files."""
import pathlib
import unittest

import mapedit


@unittest.skipUnless(mapedit.CORPUS.is_dir(), 'no game files')
class Order(unittest.TestCase):
    def test_signatures_do_not_depend_on_the_disk(self):
        glob = pathlib.Path.glob
        found = []
        for turned in (False, True):
            pathlib.Path.glob = lambda self, pattern: iter(sorted(glob(self, pattern), reverse=turned))
            try:
                found.append(mapedit._signatures.__wrapped__())
            finally:
                pathlib.Path.glob = glob
        self.assertEqual(*found)
