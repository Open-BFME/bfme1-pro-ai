"""python3 -m unittest bench.test_general: the general's core names no faction, unit or map, and the matchup table is the same whatever order the files come in."""
import importlib.util,pathlib,re,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class General(unittest.TestCase):
    def test_core_names_nobody(self):
        words='Gondor|Rohan|Isengard|Mordor|Uruk|Knight|Pippin|Gandalf|Saruman|Fords|Furnace"|Warg'
        for p in (ROOT/'native/general').glob('*.cpp'):
            code=re.sub(r'//.*','',p.read_text('utf-8'))
            if p.name=='general.cpp':code=re.sub(r'(?m)^\s*FACTION\(.*|^#include "\.\./factions.*','',code)
            self.assertEqual(re.findall(words,code),[],p.name)
    def test_world(self):
        with tempfile.TemporaryDirectory() as t:
            exe=pathlib.Path(t)/'test_general'
            subprocess.run(['g++','-std=c++17','-O1','-w','-ffunction-sections','-fdata-sections','-Wl,--gc-sections',ROOT/'bench/test_general.cpp','-o',exe],check=True)
            subprocess.run([exe],check=True,stdout=subprocess.DEVNULL)
    @unittest.skipUnless((ROOT/'game/data/ini').is_dir(),'no game files')
    def test_table(self):
        spec=importlib.util.spec_from_file_location('matchups',ROOT/'native/matchups.py');matchups=importlib.util.module_from_spec(spec);spec.loader.exec_module(matchups)
        a=matchups.table(ROOT/'game/data/ini');n=len(matchups.UNITS);self.assertEqual(len(a),8+4*n+n*n)
        glob=pathlib.Path.rglob
        try:pathlib.Path.rglob=lambda s,p:reversed(sorted(glob(s,p)));b=matchups.table(ROOT/'game/data/ini')
        finally:pathlib.Path.rglob=glob
        self.assertEqual(a,b)
        self.assertEqual([matchups.steps(x) for x in(.25,.5,1,1.5,4)],[-32,-16,0,9,32])
if __name__=='__main__':unittest.main()
