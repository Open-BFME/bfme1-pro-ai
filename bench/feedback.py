"""feedback.py FILE...: combos, trolls, heroes and buildings over time, from the telemetry of games run with --census."""
import sys,json,re,collections
HERO='Pippin Boromir Faramir Gandalf Merry Eomer Theoden Legolas Aragorn Gimli Eowyn Lurtz Sharku Saruman Gollum Gothmog WitchKing Nazgul'.split()
short=lambda n:re.sub('^(Gondor|Rohan|Isengard|Mordor)','',n)
def hero(n):
    if re.search(r'Horde|Projectile|Weapon|Arrow|Hit|Bow|Staff',n):return None
    m=re.match(r'(Gondor|Rohan|Isengard|Mordor)?('+'|'.join(HERO)+')',n);return m[2] if m else None
for f in sys.argv[1:]:
    P={};C=[];summons=[]
    for l in open(f,errors='replace'):
        try:e=json.loads(l)
        except ValueError:continue
        if e['ev'] in('s','end'):S=e;P.update({p['i']:p for p in e['p'] if p['n'].startswith('Player_')})
        elif e['ev']=='census':C.append(e)
        elif e['ev']=='summon':summons.append(e)
    print('=====',f.split('/')[-1],'frames',S['f'],'| summons',len(summons),json.dumps(summons[0])[:300] if summons else '')
    for i,p in sorted(P.items()):
        print(f"--- {p['n']} {p['side']}  killed {p['killed']} lost {p['lost']} money {p['money']} rank {p['rank']}")
        for e in C:
            if e['f']%500:continue
            n=collections.Counter(x.split(':',1)[1] for x in e['names'] if x.startswith(f'{i}:'))
            if not n:continue
            combo=sum(v for k,v in n.items() if 'Combo' in k and k.endswith('Horde'));single=sum(v for k,v in n.items() if k.endswith('Horde') and 'Combo' not in k)
            troll=sum(v for k,v in n.items() if 'Troll' in k and 'Cage' not in k and not re.search('Weapon|Rock|Tree|Hulk|Projectile',k))
            hs=[h for h in (hero(k) for k in n) if h]
            b={short(k):v for k,v in n.items() if re.search(r'(Farm|Forge|Stable|Barracks|ArcherRange|Armory|Furnace|SlaughterHouse|Slaughterhouse|UrukPit|WargPit|OrcPit|Palace|TrollCage|MumakilPen|SiegeWorks|EntMoot|Outpost|Moot|LumberMill|Workshop|Well|Statue|MarketPlace)$',k)}
            print(f"  {e['f']/300:4.1f}m combo {combo:2} single {single:2} trolls {troll:2} heroes {','.join(sorted(set(hs))) or '-':34} {' '.join(f'{k}{v}' for k,v in sorted(b.items()))}")
