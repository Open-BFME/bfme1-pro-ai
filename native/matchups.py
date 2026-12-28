"""matchups.py [INI_DIR]: how the same gold fares in one sort of battalion against another, worked out from the player's own ini files (cost,
men, hit points, weapon, reload time, range, armour, riding over). patch.py writes the table into the exe it makes, so the repository holds
none of the game's numbers. Only exact arithmetic decides, so every machine with the same game files gets the same bytes.
A fight of n against m is judged by Lanchester's square law: strength = blows a second x hit points, both for the same gold."""
import math,pathlib,re,struct,sys
from fractions import Fraction
HERE=pathlib.Path(__file__).resolve().parent;MAGIC=b'MATCHUPS'
UNITS=re.findall(r'"(\w+)"',re.search(r'SORT_NAMES\[SORTS_KNOWN\] = \{(.*?)\};',(HERE/'general/sorts.h').read_text('utf-8'),re.S)[1])   # one list of names, the code's own
PASS=4.0                                  # seconds from one ride over a man to the next
FIGHT=12.0                                # seconds a fight between two battalions lasts, for what the first free shots are worth
class Ini:
    def __init__(s,root):
        s.root=pathlib.Path(root);s.defines={};s.blocks={}
        for p in [s.root/'gamedata.ini',*sorted(s.root.rglob('*.ini'),key=lambda p:p.as_posix().lower())]:
            t=re.sub(r'(;|//)[^\n]*','',p.read_text('latin1').replace('\r',''))
            for k,v in re.findall(r'^\s*#define\s+(\S+)\s+([^\n]+)',t,re.M):s.defines.setdefault(k,v.strip())
            for m in re.finditer(r'^(Object|ChildObject|Weapon|Armor|CommandButton)[ \t]+(\S+)(?:[ \t]+([A-Za-z]\w*))?[^\n]*\n(.*?)(?=^(?:Object|ChildObject|Weapon|Armor|CommandButton|Locomotor)[ \t]+\S|\Z)',t,re.M|re.S):
                key=(m[1].replace('Child',''),m[2].lower());new=(m[4],m[3] if m[1]=='ChildObject' else None)
                if key not in s.blocks or len(new[0])>len(s.blocks[key][0]):s.blocks[key]=new      # stubs of the same name stand beside some real ones
    def number(s,v):
        v=v.strip().split()[0]
        for _ in range(5):
            try:return float(v.rstrip('%f'))
            except ValueError:v=s.defines[v].split()[0]
    def get(s,kind,name):
        if (kind,name.lower()) not in s.blocks:raise SystemExit(f'no {kind} {name}')
        text,parent=s.blocks[kind,name.lower()];return text+('\n'+s.get(kind,parent) if parent else '')
    def field(s,text,key,default=None):
        m=re.search(rf'^\s*{key}\s*=\s*(\S[^\n]*)',text,re.M|re.I)
        if m is None and default is None:raise SystemExit(f'no {key}')
        return m[1].strip() if m else default
    def armor(s,name):
        d={k.upper():s.number(v)/100 for k,v in re.findall(r'^\s*Armor\s*=\s*(\w+)\s+(\S+)',s.get('Armor',name),re.M)};d.setdefault('DEFAULT',1);return d
    def nuggets(s,weapon,depth=0):
        """[(damage, type, [(factor, kinds)])] of a weapon without upgrades, arrows followed to what they do on landing"""
        t=s.get('Weapon',weapon);out=[]
        for kind,body in re.findall(r'^\s*(\w*Nugget)\s*\n(.*?)^\s*End\b',t,re.M|re.S):
            if re.search(r'RequiredUpgradeNames',body):continue
            if kind=='ProjectileNugget' and depth==0:
                w=s.field(body,'WarheadTemplateName','')
                if w:out+=s.nuggets(w,1)
            elif kind=='DamageNugget':
                scale=[(s.number(a)/100,b,c.split()) for a,b,c in re.findall(r'DamageScalar\s*=\s*(\S+)\s+(ANY|NONE|ALL)\s+([^\n]*)',body)]
                out.append((s.number(s.field(body,'Damage')),s.field(body,'DamageType').upper(),scale))
        return out
class Man:
    def __init__(s,ini,horde):
        h=ini.get('Object',horde);pay=re.search(r'InitialPayload\s*=\s*(\S+)\s+(\d+)',h);s.name=horde;s.men=int(pay[2]) if pay else 1
        o=ini.get('Object',pay[1]) if pay else h;s.who=pay[1] if pay else horde
        looks=re.search(r'BuildVariations\s*=\s*(\S+)',o);o=ini.get('Object',looks[1]) if looks else o
        s.cost=ini.number(ini.field(h,'BuildCost'));s.hp=ini.number(ini.field(o,'MaxHealth'));s.kinds=set(ini.field(o,'KindOf').split())
        s.armor=ini.armor(ini.field(re.search(r'ArmorSet\b.*?End',o,re.S)[0],'Armor'))
        guns=[re.search(r'\bWeapon\s*=\s*PRIMARY\s+(\S+)',w)[1] for w in re.findall(r'^\s*WeaponSet\b.*?^\s*End',o,re.M|re.S) if re.search(r'PRIMARY\s+(?!None\b)\S',w)]
        s.weapon=guns[0] if guns else None;s.blows=[];s.every=1;s.range=0
        if s.weapon:
            w=ini.get('Weapon',s.weapon);s.blows=ini.nuggets(s.weapon);s.range=ini.number(ini.field(w,'AttackRange'))
            reload=re.search(r'ClipReloadTime\s*=\s*(?:Min:\s*(\S+)\s+Max:\s*(\S+)|(\S+))',w);wait=sum(ini.number(x) for x in reload.groups() if x)/(2 if reload[1] else 1) if reload else 0
            delay=ini.field(w,'DelayBetweenShots','0');pair=re.search(r'Min:\s*(\S+)\s+Max:\s*(\S+)',delay);delay=sum(map(ini.number,pair.groups()))/2 if pair else ini.number(delay)
            s.every=max(.4,(max(wait,delay)+ini.number(ini.field(w,'PreAttackDelay','0'))+ini.number(ini.field(w,'FiringDuration','0')))/1000)
        g=lambda k:ini.field(o,k,'');s.level,s.crusher=int(float(g('CrushableLevel') or 9)),int(float(g('CrusherLevel') or 0))
        s.crush=ini.nuggets(g('CrushWeapon')) if g('CrushWeapon') else [];s.revenge=ini.nuggets(g('CrushRevengeWeapon')) if g('CrushRevengeWeapon') else []
        s.speed={True:85,False:45}['CAVALRY' in s.kinds]
    def hurt(s,blows,e):                                      # what one blow takes from one man of e
        total=0
        for damage,kind,scale in blows:
            for f,how,what in scale:
                hit=any(w[1:]==e.who or w[1:] in e.kinds for w in what if w[0]=='+')
                if hit:damage*=f                               # "NONE +X" also means: only these
            total+=damage*e.armor.get(kind,e.armor['DEFAULT'])
        return min(total,e.hp)
def strength(a,b):
    """blows a second of 1000 gold of a on b, in b's lives, and the same for what b's spears do to riders of a"""
    n=a.men*1000/a.cost;kills=n*a.hurt(a.blows,b)/b.hp/a.every;loss=0
    if a.crusher>b.level and a.crush:
        ride=n*a.hurt(a.crush,b)/b.hp/PASS
        if ride>kills:kills=ride;loss=n*b.hurt(b.revenge,a)/a.hp/PASS
    free=max(0,a.range-max(b.range,20))/b.speed
    return kills*(1+min(1,free/FIGHT)),loss
def advantage(a,b):
    x,back=strength(a,b);y,_=strength(b,a);y+=back;na,nb=a.men*1000/a.cost,b.men*1000/b.cost
    # x kills men of b a second out of nb; the side whose men last longer relative to the other wins
    if x==0 or y==0:return 4 if x>y else .25 if y>x else 1
    return min(4,max(.25,math.sqrt((x/nb)/(y/na))))
def steps(r):
    """16 x log2(r) as a whole number, rounded down, without a logarithm: machines may differ in its last digit"""
    x=Fraction(r)**16;k=-32
    while k<32 and x>=Fraction(2)**(k+1):k+=1
    return k
def table(root):
    """The bytes of match_table (general/sorts.h): magic, cost and men of each sort, then the matrix"""
    ini=Ini(root);M=[Man(ini,u) for u in UNITS];n=len(M)
    return MAGIC+struct.pack(f'<{n}h{n}h',*(int(m.cost) for m in M),*(m.men for m in M))+struct.pack(f'{n*n}b',*(steps(advantage(a,b)) for a in M for b in M))
if __name__=='__main__':
    root=sys.argv[1] if len(sys.argv)>1 else HERE.parent/'game/data/ini';ini=Ini(root);M=[Man(ini,u) for u in UNITS]
    for m in M:print(f'{m.name:30} {m.cost:5.0f} men {m.men:2} hp {m.hp:5.0f} weapon {m.weapon} every {m.every:.1f} range {m.range:.0f} blow {[(round(b[0]),b[1]) for b in m.blows]} crush {[round(b[0]) for b in m.crush]} revenge {[round(b[0]) for b in m.revenge]}')
    short=[m.name.replace('Horde','').replace('Gondor','G.').replace('Isengard','I.').replace('Rohan','R.').replace('Mordor','M.')[:6] for m in M]
    print(' '*8+' '.join(f'{x:>6}' for x in short))
    for a,x in zip(M,short):print(f'{x:8}'+' '.join(f'{advantage(a,b):6.2f}' for b in M))
