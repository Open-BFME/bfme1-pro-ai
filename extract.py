"""extract.py GAME_DIR  ->  game/: the AI script libraries and ini files of an installed BFME 1 with Patch 2.22.
The builder edits these; they are EA's and the patch team's work, so they stay out of the repository."""
import sys,pathlib,shutil
from big import entries
game=pathlib.Path(sys.argv[1]);out=pathlib.Path(__file__).parent/'game'
if out.exists():shutil.rmtree(out)
n=0
for a in('ini.big','libraries.big','_patch222.big','_patch222libraries.big'):          # later archives override earlier ones, as in the game
    for name,b in entries(game/a):
        if name.startswith(('data/ini/','libraries/')):
            if ':' in name or any(part.rstrip(' .')=='' for part in name.split('/')):
                raise SystemExit(f'unsafe path in {a}: {name}')
            f=out/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b);n+=1
print(n,'files ->',out)
