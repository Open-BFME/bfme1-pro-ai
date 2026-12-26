"""build.py NAME spec... [--vs spec...]  ->  build/NAME.<Group>.big, loaded with the game's own -mod switch.
spec is a feature name, name:key=value,key=value, or @file (one spec per line, # comments).
Groups: Rohan Gondor Isengard Mordor, Good (Gondor+Rohan), Evil (Isengard+Mordor), All. In NAME.<Group>.big the
group's factions run the first spec list; the others run the --vs list, or the stock AI when there is none.
`build.py --list` prints the features."""
import sys,re,struct,pathlib,importlib.util,hashlib
import core,big
from core import e,FAC,HERE,INI
FDIR=pathlib.Path(__file__).parent/'features'
def feature(name):
    p=FDIR/f'{name}.py'
    if not p.exists():raise SystemExit(f'unknown feature {name}; known: {sorted(q.stem for q in FDIR.glob("*.py"))}')
    spec=importlib.util.spec_from_file_location('nxf_'+name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    for a in('DOC','ORDER','apply'):
        if not hasattr(m,a):raise SystemExit(f'{p.name}: no {a}')
    return m
MIXED=[(a[0]+b[0],[a,b]) for a in('Gondor','Rohan') for b in('Isengard','Mordor')]   # GI GM RI RM: mixed teams, because in a Good against Evil mirror Evil always wins
def value(v):
    for t in(int,float):
        try:return t(v)
        except ValueError:pass
    return v
def parse(specs):
    out={}
    for s in specs:
        if s.startswith('@'):
            out.update(parse([l.split('#')[0].strip() for l in pathlib.Path(s[1:]).read_text('utf-8').splitlines() if l.split('#')[0].strip()]));continue
        name,_,ps=s.partition(':')
        out[name]={k:value(v) for k,v in (p.split('=',1) for p in ps.split(',') if p)}
    return out
def assemble(spec):
    F={n:feature(n) for n in spec}         # only the named files are loaded, so one lane's half-edited feature cannot break another lane's build
    for n in spec:
        for d in getattr(F[n],'NEEDS',()):
            if d not in spec:raise SystemExit(f'{n} needs {d}')
    c=core.Ctx(spec);c.files={};c.human=False   # more files for the mod (path -> text); whether human players run this build's script library
    for n in sorted(spec,key=lambda n:(F[n].ORDER,n)):F[n].apply(c,**spec[n])
    return c
def emit(c,prefix,out):
    """Write this build's libraries as a parallel set named <prefix>_<library>."""
    if c.markers:
        t=c.M['ai_initialize'].teams();seq=next(d for d in t if d['teamName'][1]=='AI Sequencer')
        c.M['ai_initialize'].set_teams(t+[{**seq,'teamName':(3,n)} for n in sorted(set(c.markers.values()))])
    for n,m in c.M.items():
        for k in m.kids:
            if k.name=='LibraryMapLists':
                for q in k.kids:
                    r=e.m.R(q.head);L=[r.s() for _ in range(r.u('I'))]
                    L=[re.sub(r'^Libraries\\(.+)\\(.+)$',lambda x:rf'Libraries\{prefix}_{x[1]}\{prefix}_{x[2]}',x) for x in L]
                    q.head=struct.pack('<I',len(L))+b''.join(struct.pack('<H',len(x))+x.encode('latin1') for x in L)
        def sets(nm,p):                    # attack-priority sets are engine-global names
            if nm in('SET_ATTACK_PRIORITY_THING','TEAM_APPLY_ATTACK_PRIORITY_SET'):
                i=0 if nm.startswith('SET') else 1;p=list(p);p[i]=prefix+' '+p[i];return (nm,*p)
        core.edit_actions(m,sets)
        m.save(out/'Libraries'/f'{prefix}_{n}'/f'{prefix}_{n}.map')
def main(argv):
    if argv==['--list']:
        for p in sorted(FDIR.glob('*.py')):
            m=feature(p.stem);print(f'{p.stem:16}{m.DOC}')
        return
    name=argv[0];a=argv[1:];b=None
    if '--vs' in a:i=a.index('--vs');a,b=a[:i],a[i+1:]
    out=HERE/'build'/name
    if out.exists():
        import shutil;shutil.rmtree(out)
    ca=assemble(parse(a));emit(ca,'NX',out);print(*ca.log,sep='\n')
    cb=None
    if b is not None:cb=assemble(parse(b));emit(cb,'NY',out)
    markers=sorted(set(ca.markers)|set(cb.markers if cb else ()))
    if markers:
        obj=re.search(r'^Object ThreatFinder\b.*?^End',(INI/'object/system/ai.ini').read_text('latin1'),re.M|re.S)[0]
        p=out/'data/ini/object/system/nxmarkers.ini';p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(('\n\n'.join(obj.replace('Object ThreatFinder','Object '+o,1) for o in markers)+'\n').encode('latin1'))
    for x in filter(None,(ca,cb)):
        for path,text in x.files.items():
            p=out/path;p.parent.mkdir(parents=True,exist_ok=True)
            if p.exists() and p.read_text('latin1')!=text:raise SystemExit(f'both builds write {path}, differently')
            p.write_bytes(text.encode('latin1'))
    ty=(INI/'playeraitypes.ini').read_text('latin1');ini=out/'data/ini/playeraitypes.ini';ini.parent.mkdir(parents=True,exist_ok=True)
    def use(t,f,prefix):
        old=rf'"Libraries\AI_{f}Skirmish\AI_{f}Skirmish.map"'
        if t.count(old)!=1:raise SystemExit(f'{f}: AI type not found')
        return t.replace(old,rf'"Libraries\{prefix}_AI_{f}Skirmish\{prefix}_AI_{f}Skirmish.map"')
    for x,prefix in((ca,'NX'),(cb,'NY')):
        old=r'"Libraries\Multiplayer_Human\Multiplayer_Human.map"'
        if x and x.human and ty.count(old):ty=ty.replace(old,rf'"Libraries\{prefix}_Multiplayer_Human\{prefix}_Multiplayer_Human.map"')
    inis={}
    for g,fs in [*((f,[f]) for f in FAC),('Good',['Gondor','Rohan']),('Evil',['Isengard','Mordor']),*MIXED,('All',FAC)]:
        t=ty
        for f in FAC:
            if f in fs:t=use(t,f,'NX')
            elif cb:t=use(t,f,'NY')
        inis[g]=t;ini.write_bytes(t.encode('latin1'));big.pack(out,out.with_name(f'{name}.{g}.big'))
    # one small upload for the queue: the libraries once, plus the seven AI-type tables; the VPS packs the same seven mods
    import tarfile,json
    ini.unlink();(out/'groups.json').write_text(json.dumps(inis))
    with tarfile.open(out.with_name(f'{name}.nx.tgz'),'w:gz') as tf:tf.add(out,arcname=name)
    (out/'groups.json').unlink();ini.write_bytes(inis['All'].encode('latin1'))
    print(name,'->',hashlib.sha256(out.with_name(f'{name}.All.big').read_bytes()).hexdigest()[:12])
if __name__=='__main__':main(sys.argv[1:])
