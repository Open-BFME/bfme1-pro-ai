"""Shared game queue on the VPS. Every AI-vs-AI game anyone needs goes through here: results are cached by content
(same exe, mod bytes, map, seed, slots => the same game, byte for byte), and workers are shared fairly between lanes.

  nxq.py register NAME                       file NAME.<Group>.big from q/incoming as a build
  nxq.py bench LANE NAME SUITE [--base B]    queue a suite: NAME's side against the same games with base B (default stock)
  nxq.py score LANE NAME SUITE [--base B] [-v]   paired result so far
  nxq.py drop LANE NAME SUITE [--base B]     cancel LANE's pending games of that comparison (running ones finish)
  nxq.py status                              queue and worker state
  nxq.py suites                              what each suite contains
  nxq.py game KEY                            the stored result and telemetry path of one game
  nxq.py run LANE NAME 1v1|2v2|4v4 [--pair A,B] [--group Good|Evil] [--seed N] [--seat 0|1] [--all] [--counters] [--census] [--max-frame N]
                                             one extra game for looking at behaviour; prints its KEY (--all: every faction runs NAME)
  nxq.py serve                               the runner (systemd unit nxq)
Options: --variant V runs every game of the comparison on the exe in /srv/nextbfme/v/V (default EXE);
--env K=V sets an environment variable for the tested build's games only (not the base games).
--rel: NAME and the base B are both duel builds against the same opponent; compares NAME's side with B's side in
the same seats (the direct A-against-B comparison of two candidates that each played the champion).
--base-env K=V: the same for the base games. {A} in --env becomes the start positions of the tested side. To measure the native brain with
one build on all sides: bench LANE pro 2v2-mix --base pro --variant BRAINEXE --env BFME_BRAIN=mine --env BFME_BRAINPLAYERS={A} --base-env BFME_BRAIN=0
Lane weights: q/weights (JSON lane -> weight, default 1); a lane's cost is (games running + 1) / weight.

share = the tested side's army and buildings as a fraction of both sides' (0.5 is level). The paired difference is
share with NAME on that side minus share with the base build on that side, same map, seed and seats."""
import sys,json,hashlib,pathlib,subprocess,threading,time,os,statistics as st,collections,argparse,shutil
ROOT=pathlib.Path('/srv/nextbfme');Q=ROOT/'q'
sys.path.insert(0,str(Q));
G,Ro,I,Mo=4,3,5,6;FACT={'Rohan':Ro,'Gondor':G,'Isengard':I,'Mordor':Mo}
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def one_v_one(mp,pairs,seeds,max_frame=9000,stop=False):
    out=[]
    for seed in seeds:
        for a,b in pairs:
            for seat in(0,1):                                  # which start position the tested faction gets
                pa,pb=(0,1) if seat==0 else (1,0)
                out.append(dict(mode='1v1',map=mp,seed=seed*1000,slots=f'4,{FACT[a]},{pa},0;4,{FACT[b]},{pb},1',noobs=False,max_frame=max_frame,stop=stop,
                                group=a,a=[f'Player_{pa+1}'],b=[f'Player_{pb+1}'],label=f'{a}>{b} seat{seat} s{seed}'))
    return out
def teams(mode,mp,sides,good,evil,seeds,max_frame,noobs,stop=False):
    out=[]
    for seed in seeds:
        for seat in(0,1):                                      # which side of the map Good starts on
            slots=';'.join(','.join(map(str,s)) for s in [(4,t,p,0) for t,p in zip(good,sides[seat])]+[(4,t,p,1) for t,p in zip(evil,sides[1-seat])])
            gn=[f'Player_{p+1}' for p in sides[seat]];en=[f'Player_{p+1}' for p in sides[1-seat]]
            for group,x,y in(('Good',gn,en),('Evil',en,gn)):
                out.append(dict(mode=mode,map=mp,seed=seed*1000,slots=slots,noobs=noobs,max_frame=max_frame,stop=stop,group=group,a=x,b=y,label=f'{group} seat{seat} s{seed}'))
    return out
RING=[('Rohan','Isengard'),('Gondor','Mordor'),('Isengard','Gondor'),('Mordor','Rohan')]
EVERY=[(a,b) for a in FACT for b in FACT if a!=b]
V2=lambda mp,sides,seeds,stop=False:teams('2v2',mp,sides,[G,Ro],[Mo,I],seeds,9000,False,stop)
V4=lambda seeds,stop=False:teams('4v4','map mp rhun',[(0,1,2,7),(3,4,5,6)],[G,Ro,G,Ro],[Mo,I,Mo,I],seeds,6750,True,stop)
GROUPS={'Rohan','Gondor','Isengard','Mordor','Good','Evil','GI','GM','RI','RM','All'}
def mixed(mp,sides,seeds,stop=True):
    """Good and Evil factions on both teams: each of the four mixed pairs is the tested side once per seed and seat."""
    L=dict(G=G,R=Ro,I=I,M=Mo);out=[]
    for x,y in(('GM','RI'),('GI','RM')):
        for g in teams('2v2',mp,sides,[L[c] for c in x],[L[c] for c in y],seeds,9000,False,stop):
            n=x if g['group']=='Good' else y;out.append({**g,'group':n,'label':g['label'].replace(g['group'],n)})
    return out
SUITES={
 '1v1-quick':lambda:one_v_one('map mp fords of isen',RING,[1,2],stop=True),                       # 16 games
 '1v1-full':lambda:one_v_one('map mp fords of isen',EVERY,[1,2,3]),                                # 72
 '1v1-maps':lambda:one_v_one('map mp rohan',RING,[1,2])+one_v_one('map mp westfold',RING,[1,2]),   # 32
 '2v2-quick':lambda:V2('map mp anorien',[(0,1),(2,3)],[1,2,3,4],stop=True),                        # 16
 '2v2-full':lambda:V2('map mp anorien',[(0,1),(2,3)],range(1,11)),                                 # 40
 '2v2-maps':lambda:V2('map mp osgiliath',[(0,2),(1,3)],[1,2,3])+V2('map mp mirkwood',[(0,2),(1,3)],[1,2,3]),  # 24
 '1v1-mid':lambda:one_v_one('map mp fords of isen',RING,[1,2,3],stop=True),                    # 24, contains 1v1-quick
 '2v2-mid':lambda:V2('map mp anorien',[(0,1),(2,3)],range(1,9),stop=True),                         # 32, contains 2v2-quick
 '2v2-mix':lambda:mixed('map mp anorien',[(0,1),(2,3)],range(1,5)),                                # 32
 '2v2-mixfull':lambda:mixed('map mp anorien',[(0,1),(2,3)],range(1,5),stop=False),                 # 32
 '4v4-quick':lambda:V4([1,2],stop=True),                                                           # 8
 '4v4-full':lambda:V4(range(1,6)),                                                                 # 20
}
def build(name):
    if name=='stock':return None
    p=Q/'builds'/f'{name}.json'
    if not p.exists():raise SystemExit(f'no build {name}: nx push {name} first')
    return json.loads(p.read_text())
EXE='r5-speed-v13'
# the faster exe plays the same games as `team`, position by position, so games already played on `team` stay valid
SAME={'54c53eec9442b7b58b674dd4840629c83930a2234399043a28c6b0bdbfea4d20':'b9bbd7a14a8414bd03b79c34fcc1efba83aa2a26b08cf18357b25744407760ba'}
def job(g,mod,variant=EXE,env=()):
    exe=sha_cached(ROOT/'v'/variant/'lotrbfme.exe')
    j=dict(exe=SAME.get(exe,exe),variant=variant,mod=mod,map=g['map'],seed=g['seed'],slots=g['slots'],noobs=g['noobs'],max_frame=g['max_frame'],every=250,
           stop='|'.join(sorted(','.join(s) for s in (g['a'],g['b']))) if g['stop'] else None,   # the rule is symmetric: one key per game
           env=sorted(env))
    return j
_sha={}
def sha_cached(p):
    k=(str(p),p.stat().st_mtime_ns)
    if k not in _sha:_sha[k]=sha(p)
    return _sha[k]
def key(j):return hashlib.sha1(json.dumps({k:j[k] for k in('exe','mod','map','seed','slots','noobs','max_frame','every','stop') if True}|({'env':j['env']} if j.get('env') else {}),sort_keys=True).encode()).hexdigest()[:20]
def lookup(j):
    """A finished game that answers this job: the job itself, or the same game played to the end."""
    for jj in(j,{**j,'stop':None}):
        p=Q/'done'/f'{key(jj)}.json'
        if p.exists():return json.loads(p.read_text())
    return None
def submit(j,lane):
    if lookup(j):return 'cached'
    k=key(j)
    for d in('pending','running'):
        p=Q/d/f'{k}.json'
        if p.exists():
            if d=='pending':
                x=json.loads(p.read_text())
                if lane not in x['lanes']:x['lanes'].append(lane);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x));tmp.rename(p)
            return 'queued'
    if (Q/'failed'/f'{k}.json').exists():return 'failed'
    tmp=Q/'pending'/f'{k}.tmp';tmp.write_text(json.dumps({**j,'key':k,'lanes':[lane],'t':time.time()}));tmp.rename(Q/'pending'/f'{k}.json');return 'new'
def plan(name,suite,base,variant,env=(),rel=False,base_env=()):
    """(game, job with NAME on the tested side, job with the base build everywhere). env applies to the first only."""
    B,S=build(name),build(base);out=[]
    for g in SUITES[suite]():
        own=B['All' if name==base else g['group']] if B else None       # the same build on both sides: only the environment differs
        side=''.join(n[-1] for n in g['a']);e=[x.replace('{A}',side) for x in env]
        out.append((g,job(g,own,variant,e),job(g,(S[g['group']] if rel else S['All']) if S else None,variant,base_env)))   # rel: the base is itself a duel build, on the same side
    return out
def samples(res):
    return [json.loads(l) for l in open(res['tele'],errors='replace') if l.startswith(('{"ev":"s"','{"ev":"end"'))]
def outcome(res,g):
    """(share of side a, 'won'|'lost'|'undecided', frame) under this game's rules"""
    import match
    S=samples(res)
    if not S:raise SystemExit(f"no samples in {res['tele']}")
    i=match.called(S,[g['a'],g['b']]) if g['stop'] else None
    s=S[i] if i is not None else S[-1];x,y=match.strength(s,g['a']),match.strength(s,g['b'])
    decided=i is not None or s['ev']=='end'
    return (x/(x+y) if x+y else 0.5),('undecided' if not decided else 'won' if x>y else 'lost'),s['f']
def cmd_bench(a):
    c=collections.Counter()
    for g,ja,jb in plan(a.name,a.suite,a.base,a.variant,a.env,a.rel,a.base_env):c[submit(ja,a.lane)]+=1;c['base '+submit(jb,a.lane)]+=1
    print(f'{a.name} {a.suite} vs {a.base}:',dict(c));cmd_score(a)
def cmd_drop(a):
    """Take LANE's name off the pending games of this comparison; a game no other lane wants leaves the queue."""
    n=0
    for g,ja,jb in plan(a.name,a.suite,a.base,a.variant,a.env,a.rel,a.base_env):
        for j in(ja,jb):
            p=Q/'pending'/f'{key(j)}.json'
            if not p.exists():continue
            x=json.loads(p.read_text())
            if a.lane not in x['lanes']:continue
            x['lanes'].remove(a.lane);n+=1
            if x['lanes']:p.write_text(json.dumps(x))
            else:p.unlink()
    print('dropped',n)
def cmd_score(a):
    by=collections.defaultdict(list);d=[];ab=[];w=collections.Counter();bw=collections.Counter();P=plan(a.name,a.suite,a.base,a.variant,a.env,a.rel,a.base_env);fail=0;rows=[]
    for g,ja,jb in P:
        if (Q/'failed'/f'{key(ja)}.json').exists() or (Q/'failed'/f'{key(jb)}.json').exists():fail+=1;continue
        ra,rb=lookup(ja),lookup(jb)
        if not(ra and rb):continue
        (sa,wa,fa),(sb,wb,fb)=outcome(ra,g),outcome(rb,g);d.append(sa-sb);w[wa]+=1;bw[wb]+=1;ab.append((sa,sb));by[g['group']].append((sa-sb,wa,wb))
        rows.append(f"  {g['mode']} {g['map'][7:]:14} {g['label']:28} {a.name} {sa:.2f} {wa:9} f{fa:<5} | {a.base} {sb:.2f} {wb:9} f{fb:<5} | {key(ja)} {key(jb)}")
    if a.v:print(*rows,sep='\n')
    head=f'{a.name} vs {a.base}, {a.suite}: {len(d)}/{len(P)} pairs done'+(f', {fail} FAILED (see nxq.py status)' if fail else '')
    if len(d)<2:print(head);return
    m=st.mean(d);sd=st.stdev(d);t=m/(sd/len(d)**.5) if sd else float('inf')
    print(f"{head}: share {m:+.3f} (sd {sd:.2f}, t {t:.1f}; absolute {st.mean(x for x,_ in ab):.3f} against {st.mean(y for _,y in ab):.3f}), better/worse {sum(x>0 for x in d)}/{sum(x<0 for x in d)}; {a.name} {dict(w)}; {a.base} on the same side {dict(bw)}")
    for grp,r in sorted(by.items()):                          # the tested side by faction group: effects often differ in sign
        x=[q[0] for q in r];sd=st.stdev(x) if len(x)>1 else 0;wn=lambda k,res:sum(q[k]==res for q in r)
        print(f"    {grp:9} n {len(x):2} share {st.mean(x):+.3f} (t {st.mean(x)/(sd/len(x)**.5) if sd else 0:.1f}) won/lost {wn(1,'won')}/{wn(1,'lost')}, {a.base} {wn(2,'won')}/{wn(2,'lost')}")
def cmd_register(a):
    """Unpack NAME.nx.tgz (libraries once + the seven AI-type tables) and pack the seven group mods."""
    import tarfile,tempfile,big
    src=Q/'incoming'/f'{a.name}.nx.tgz';out={}
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(src) as tf:tf.extractall(tmp,filter='data')
        root=pathlib.Path(tmp)/a.name;inis=json.loads((root/'groups.json').read_text());(root/'groups.json').unlink()
        if set(inis)!=GROUPS:raise SystemExit(f'{a.name}: expected {sorted(GROUPS)}, got {sorted(inis)}')
        for g,t in inis.items():
            (root/'data/ini/playeraitypes.ini').write_text(t,'latin1');p=pathlib.Path(tmp)/f'{g}.big';big.pack(root,p)
            h=sha(p);dst=Q/'mods'/f'{h}.big'
            if not dst.exists():shutil.copy(p,dst);os.chmod(dst,0o644)
            out[g]=str(dst)
    src.unlink();(Q/'builds'/f'{a.name}.json').write_text(json.dumps(out));print('registered',a.name,pathlib.Path(out['All']).stem[:12])
def cmd_status(a):
    pend=[json.loads(p.read_text()) for p in (Q/'pending').glob('*.json')];run=[json.loads(p.read_text()) for p in (Q/'running').glob('*.json')]
    lanes=collections.Counter(l for j in pend for l in j['lanes']);rl=collections.Counter(j['lane'] for j in run)
    print('workers',(Q/'workers').read_text().split(),'| running',dict(rl),'| pending',dict(lanes),'| done',len(list((Q/'done').glob('*.json'))),'| failed',len(list((Q/'failed').glob('*.json'))))
    for p in sorted((Q/'failed').glob('*.json'),key=lambda p:p.stat().st_mtime)[-5:]:
        f=json.loads(p.read_text());print('  failed',f['key'],f['why'],f['map'],f['seed'],f['slots'],'mod',pathlib.Path(f['mod']).stem[:12] if f['mod'] else None)
def cmd_run(a):
    """One game outside the suites, for looking at behaviour: optional script-counter and object-census dumps."""
    if a.mode=='1v1':
        x,y=a.pair.split(',');G_=one_v_one(a.map or 'map mp fords of isen',[(x,y)],[a.seed],max_frame=a.max_frame)
    elif a.mode=='2v2':G_=[g for g in V2(a.map or 'map mp anorien',[(0,1),(2,3)],[a.seed]) if g['group']==a.group]
    else:G_=[g for g in V4([a.seed]) if g['group']==a.group]
    g=G_[a.seat];g['max_frame']=a.max_frame;B=build(a.name)
    env=[e for e,on in(('BFME_COUNTERS=1',a.counters),('BFME_CENSUS=1',a.census)) if on]+a.env
    mod=None if B is None else B['All'] if a.all else B[g['group']]
    j=job(g,mod,a.variant,env);print(key(j),submit(j,a.lane),g['label'],'tested side',g['a'],'other side',g['b'])
def cmd_suites(a):
    for n,f in SUITES.items():
        g=f();print(f"{n:10} {len(g):3} games  {sorted({x['map'] for x in g})}  frames {g[0]['max_frame']}{'  early stop' if g[0]['stop'] else ''}")
def cmd_game(a):
    for d in('done','failed','running','pending'):
        p=Q/d/f'{a.key}.json'
        if p.exists():print(d,p.read_text());return
    raise SystemExit('unknown key')
def run_one(j,prefix,lane):
    tele=Q/'tele'/f"{j['key']}.jsonl"
    cmd=['runuser','-u','bfme','--','env','HOME=/srv/nextbfme/home','python3',str(Q/'match.py'),'--prefix',str(ROOT/prefix),'--game',str(ROOT/'v'/j['variant']),'--map',j['map'],
         '--seed',str(j['seed']),'--slots',j['slots'],'--out',str(tele),'--max-frame',str(j['max_frame']),'--every',str(j['every'])]
    if j['mod']:cmd+=['--mod',j['mod']]
    if j['noobs']:cmd+=['--noobs']
    if j['stop']:cmd+=['--stop',j['stop']]
    for kv in j.get('env',()):cmd+=['--env',kv]
    r=subprocess.run(cmd,capture_output=True,text=True)
    try:res=json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError,ValueError):res=dict(why='crash',wall=0,frame=-1,err=(r.stderr or r.stdout)[-1500:])
    ok=res['why'] in('end','maxframe','called')
    out={**j,**res,'tele':str(tele),'lane':lane,'prefix':prefix,'finished':time.time()}
    (Q/('done' if ok else 'failed')/f"{j['key']}.json").write_text(json.dumps(out));(Q/'running'/f"{j['key']}.json").unlink()
    print(time.strftime('%H:%M:%S'),lane,prefix,j['key'],res['why'],res['frame'],res['wall'],flush=True)
def cmd_serve(a):
    busy={};served={}                                              # prefix -> (thread, lane); lane -> when it last got a worker
    for p in (Q/'running').glob('*.json'):p.rename(Q/'pending'/p.name)   # interrupted games go back in the queue
    while True:
        busy={k:v for k,v in busy.items() if v[0].is_alive()}
        free=[w for w in (Q/'workers').read_text().split() if w not in busy]
        if free:
            pend=sorted((json.loads(p.read_text()) for p in (Q/'pending').glob('*.json')),key=lambda j:j['t'])
            load=collections.Counter(l for _,l in busy.values());wt=json.loads((Q/'weights').read_text())
            for w in free:
                if not pend:break
                lanes=sorted({l for j in pend for l in j['lanes']},key=lambda l:((load[l]+1)/wt.get(l,1),served.get(l,0)))   # the cheapest lane goes next; ties to the one that waited longest (by name, the last lane starved)
                lane=lanes[0];j=next(x for x in pend if lane in x['lanes']);pend.remove(j)
                (Q/'pending'/f"{j['key']}.json").rename(Q/'running'/f"{j['key']}.json")
                (Q/'running'/f"{j['key']}.json").write_text(json.dumps({**j,'lane':lane,'prefix':w}))
                t=threading.Thread(target=run_one,args=(j,w,lane),daemon=True);t.start();busy[w]=(t,lane);load[lane]+=1;served[lane]=time.time()
        time.sleep(3)
if __name__=='__main__':
    ap=argparse.ArgumentParser();sub=ap.add_subparsers(dest='cmd',required=True)
    for n in('bench','score','drop'):
        s=sub.add_parser(n);s.add_argument('lane');s.add_argument('name');s.add_argument('suite',choices=sorted(SUITES));s.add_argument('--base',default='stock');s.add_argument('--variant',default=EXE);s.add_argument('-v',action='store_true');s.add_argument('--env',action='append',default=[]);s.add_argument('--rel',action='store_true');s.add_argument('--base-env',action='append',default=[])
    s=sub.add_parser('run');s.add_argument('lane');s.add_argument('name');s.add_argument('mode',choices=['1v1','2v2','4v4']);s.add_argument('--pair',default='Gondor,Mordor')
    s.add_argument('--group',default='Good');s.add_argument('--seed',type=int,default=1);s.add_argument('--seat',type=int,default=0);s.add_argument('--map');s.add_argument('--max-frame',type=int,default=6000)
    s.add_argument('--all',action='store_true');s.add_argument('--counters',action='store_true');s.add_argument('--census',action='store_true');s.add_argument('--variant',default=EXE);s.add_argument('--env',action='append',default=[])
    sub.add_parser('register').add_argument('name');sub.add_parser('status');sub.add_parser('suites');sub.add_parser('serve');sub.add_parser('game').add_argument('key')
    a=ap.parse_args();globals()['cmd_'+a.cmd](a)
