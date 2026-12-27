"""Run one headless AI-vs-AI match. Prints one JSON line: why = end | maxframe | called | stall | wall | exit<N>.
--stop "A1,A2|B1,B2" ends the game early once one side has at least twice the other's strength for two samples
in a row from frame 1500 (strength = living units + 3 x buildings standing).
--env BFME_EXACT_CAP=N with --max-frame N requires a runner built with exact cap support."""
import argparse,json,os,subprocess,time,pathlib,shutil,sys

def check_exact_cap(env, max_frame):
    caps = [kv for kv in env if kv.partition('=')[0].upper() == 'BFME_EXACT_CAP']
    if not caps:
        return False
    if caps != [f'BFME_EXACT_CAP={max_frame}'] or not 1 <= max_frame <= 2147483647:
        raise SystemExit('expected one --env BFME_EXACT_CAP=N matching --max-frame N (1..2147483647)')
    return True

def strength(sample,names):
    P={p['n']:p for p in sample['p']};return sum(P[n]['units']+3*(P[n]['bbuilt']-P[n]['blost']) for n in names)
def called(samples,sides,ratio=2.0,k=2,start=1500):
    """index of the sample at which the stop rule fires, or None"""
    run=0
    for i,s in enumerate(samples):
        if s['f']<start:continue
        x,y=strength(s,sides[0]),strength(s,sides[1]);run=run+1 if max(x,y)>=ratio*max(min(x,y),1) else 0
        if run>=k:return i
    return None
if __name__=='__main__':
    a=argparse.ArgumentParser();A=a.add_argument
    A('--game',required=True);A('--map',required=True);A('--seed',type=int,required=True);A('--slots',required=True);A('--out',required=True)
    A('--max-frame',type=int,default=9000);A('--wall',type=int,default=7200);A('--every',type=int,default=250);A('--mod');A('--prefix',required=True)
    A('--stall',type=int,default=240);A('--stop');A('--noobs',action='store_true');A('--env',action='append',default=[])
    o=a.parse_args()
    exact = check_exact_cap(o.env, o.max_frame)
    if o.mod and not os.path.exists(o.mod):raise SystemExit(f'no mod {o.mod}')
    out=pathlib.Path(o.out);out.parent.mkdir(parents=True,exist_ok=True);out.unlink(missing_ok=True)
    sides=[s.split(',') for s in o.stop.split('|')] if o.stop else None
    r,w=os.pipe()
    x=subprocess.Popen(['Xvfb','-displayfd',str(w),'-screen','0','800x600x24','-nolisten','tcp'],pass_fds=[w],stderr=subprocess.DEVNULL);os.close(w)
    disp=':'+os.read(r,16).decode().strip()
    prof=pathlib.Path(o.prefix)/'drive_c/users/bfme/AppData/Roaming/My Battle for Middle-earth Files';prof.mkdir(parents=True,exist_ok=True)
    shutil.copy(pathlib.Path(__file__).parent/'Options.ini',prof/'Options.ini')
    env=dict(os.environ,DISPLAY=disp,WINEPREFIX=o.prefix,WINEDEBUG='-all',WINEDLLOVERRIDES='mscoree,mshtml=',LP_NUM_THREADS='1',BFME_DELAY='20',
     BFME_MAP=f'maps\\{o.map}\\{o.map}.map',BFME_SEED=str(o.seed),BFME_SLOTS=o.slots,BFME_LOG='Z:'+str(out).replace('/','\\'),BFME_EVERY=str(o.every))
    # Only explicit --env is in the queue key. Wine variable names are case-insensitive.
    env = {k: v for k, v in env.items() if k.upper() != 'BFME_EXACT_CAP'}
    if o.noobs:env['BFME_NOOBS']='1'
    for kv in o.env:k,v=kv.split('=',1);env[k]=v
    subprocess.run(['wineserver','-k'],env=env)             # a game left behind in this prefix by a killed runner would share our wineserver
    g=subprocess.Popen(['nice','-n','15','wine',o.game+'/lotrbfme.exe','-win','-noshellmap','-noaudio',*(['-mod',o.mod] if o.mod else []),'-xres','800','-yres','600'],
                       cwd=o.game,env=env,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    t0=time.time();grew=t0;pos=0;buf=b'';samples=[];frame=-1;why='wall'
    try:
        while time.time()-t0<o.wall:
            time.sleep(2)
            if out.exists():
                with out.open('rb') as f:f.seek(pos);chunk=f.read()
                if chunk:pos+=len(chunk);grew=time.time();buf+=chunk
            *lines,buf=buf.split(b'\n')
            done=False
            for l in lines:
                if l.startswith((b'{"ev":"s"',b'{"ev":"end"')):
                    e=json.loads(l);samples.append(e);frame=e['f']
                    if exact and (e.get('exact_cap') != o.max_frame or frame > o.max_frame):
                        why='exact_cap_mismatch';done=True;break
                    if e['ev']=='end':why='end';done=True
                elif l.startswith(b'{"ev":"fatal"'):why='fatal';done=True
            if done:break
            if frame>=o.max_frame:why='maxframe';break
            if sides and called(samples,sides) is not None:why='called';break
            if g.poll() is not None:why=f'exit{g.returncode}';break
            if time.time()-grew>o.stall:why='stall';break
    finally:
        subprocess.run(['wineserver','-k'],env=env);g.wait(60);x.terminate()
    print(json.dumps(dict(out=str(out),why=why,wall=round(time.time()-t0,1),frame=frame)))
