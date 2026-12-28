"""python3 -m unittest bench.test_fixes: the repairs of the game's crashes in a made-up world, and the reader of the consistency check."""
import pathlib, subprocess, tempfile, unittest
from bench import lists

ROOT = pathlib.Path(__file__).resolve().parents[1]
COUNT = '{"ev":"lists","f":245,"frames":250,"battalions":7,"empty":0,"men":31}\n'


class Fixes(unittest.TestCase):
    def test_world(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = pathlib.Path(tmp) / 'test_fixes'
            (pathlib.Path(tmp) / 'empty.cpp').write_text('#include <vector>\nint main() {}\n')
            if subprocess.run(['g++', '-m32', pathlib.Path(tmp) / 'empty.cpp', '-o', exe], capture_output=True).returncode:
                self.skipTest('g++ cannot build 32-bit programs here')
            subprocess.run(['g++', '-m32', '-std=c++17', '-w', ROOT / 'bench/test_fixes.cpp', '-o', exe], check=True)
            subprocess.run([exe], check=True, stdout=subprocess.DEVNULL)

    def test_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            trace = pathlib.Path(tmp) / 'a.jsonl'
            trace.write_text(COUNT + '{"ev":"lists","f":196,"why":"nested","id":732}\n')
            self.assertEqual(lists.read(trace), ({}, {'nested': 1}, 250))
            trace.write_text(COUNT + '{"ev":"lists","f":268,"why":"deleted","id":1}\n{"ev":"lists","f":269,"why":"dele')      # the game stopped in the middle of a line
            self.assertEqual(lists.read(trace), ({'deleted': 1}, {}, 250))


if __name__ == '__main__':
    unittest.main()
