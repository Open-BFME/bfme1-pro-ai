"""Editable tree over BFME1 script libraries: load, change scripts/teams, write back.
Action/condition signatures are learned from the shipped libraries, so an unknown name or
wrong argument count raises instead of writing a script the engine would misread."""
import struct,pathlib,functools
import mapscript as m
LEAF={'Condition','ScriptAction','ScriptActionFalse'}
class C:
    def __init__(s,name,ver,head=b'',kids=None):s.name,s.ver,s.head,s.kids=name,ver,head,kids
    def find(s,name):
        for k in s.kids or []:
            if k.name==name:yield k
            yield from k.find(name)
    def label(s):return m.R(s.head).s()
class Map:
    def __init__(s,path):
        b=m.raw(path);t,p=m.toc(b);s.toc=t;s.ids={v:k for k,v in t.items()};s.kids=s._read(b,p,len(b))
    def _read(s,b,p,e):
        out=[]
        for nm,v,a,x in m.chunks(b,p,e,s.toc):
            if nm in('PlayerScriptsList','ScriptList','OrCondition','LibraryMapLists'):h=a
            elif nm=='ScriptGroup':r=m.R(b,a);r.s();r.p+=2 if v>=2 else 1;h=r.p
            elif nm=='Script':
                r=m.R(b,a);[r.s() for _ in range(4)];r.p+=6+(4 if v>=2 else 0);h=r.p
            else:out.append(C(nm,v,b[a:x]));continue
            out.append(C(nm,v,b[a:h],s._read(b,h,x)))
        return out
    def key(s,name):
        if name not in s.ids:i=max(s.toc)+1;s.toc[i]=name;s.ids[name]=i
        return s.ids[name]
    def _w(s,c):
        b=c.head+b''.join(map(s._w,c.kids or []));return struct.pack('<IHI',s.key(c.name),c.ver,len(b))+b
    def save(s,path):
        body=b''.join(map(s._w,s.kids))
        t=b''.join(bytes([len(n)])+n.encode()+struct.pack('<I',i) for i,n in sorted(s.toc.items(),reverse=True))
        p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'CkMp'+struct.pack('<I',len(s.toc))+t+body)
    # --- scripts
    def find(s,name):
        return next((k for k in s.scripts() if k.label()==name),None)
    def actions(s,script):
        out=[]
        for k in script.kids:
            if k.name in('ScriptAction','ScriptActionFalse'):
                r=m.R(k.head);r.u('I');n=s.toc[r.u('I')>>8];out.append((n,*[m.parm(r)[1] for _ in range(r.u('I'))]))
        return out
    def scripts(s):
        for k in s.kids:
            if k.name=='Script':yield k
            yield from k.find('Script')
    def script(s,name):
        r=[k for k in s.scripts() if k.label()==name]
        if not r:raise KeyError(name)
        return r
    def _leaf(s,kind,spec):
        name,*args=spec;neg=False
        if name.startswith('!'):raise ValueError('BFME1 conditions carry no inverted flag')
        ver,ty,sig,extra=signature(kind,name)
        if len(args)!=len(sig):raise ValueError(f'{name} wants {len(sig)} args {sig}, got {args}')
        b=struct.pack('<III',ty,s.key(name)<<8|3,len(sig))
        for (pt,use),a in zip(sig,args):
            if use=='s' and a==0:a=''          # an empty string parameter decodes as 0
            if use=='s'or isinstance(a,str):v=a.encode('latin1');b+=struct.pack('<IifH',pt,0,0,len(v))+v
            elif use=='c':b+=struct.pack('<Ifff',pt,*a)
            else:b+=struct.pack('<IifH',pt,int(a) if use=='i' else 0,float(a) if use=='f' else 0,0)
        if neg:extra=extra[:4]+struct.pack('<i',1)+extra[8:]
        return C(kind,ver,b+extra)
    def make(s,name,when,do,els=(),oneshot=False,active=True,sub=False,every=0,hard_only=False):
        """when = list of OR groups, each a list of condition tuples"""
        q=lambda x:struct.pack('<H',len(x))+x.encode('latin1')
        h=q(name)+q('')*3+bytes([active,oneshot,not hard_only,not hard_only,1,sub])+struct.pack('<i',every)
        return C('Script',2,h,[C('OrCondition',1,b'',[s._leaf('Condition',c) for c in g]) for g in when]+[s._leaf('ScriptAction',a) for a in do]+[s._leaf('ScriptActionFalse',a) for a in els])
    def add(s,*scripts):
        lists=[k for k in s.kids if k.name=='PlayerScriptsList'][0].kids
        lists[-1].kids+=scripts
    def replace(s,name,new):
        n=0
        def walk(ks):
            nonlocal n
            for i,k in enumerate(ks):
                if k.name=='Script' and k.label()==name:ks[i]=new;n+=1
                elif k.kids:walk(k.kids)
        walk(s.kids)
        if not n:raise KeyError(name)
    # --- raw dict patching for teams: same-type value replacement
    def teams(s):
        t=[k for k in s.kids if k.name=='Teams'][0];r=m.R(t.head);n=r.u('I');out=[]
        assert t.ver==1,t.ver
        for _ in range(n):out.append(s._dict(r))
        assert r.p==len(t.head);return out
    def _dict(s,r):
        d={}
        for _ in range(r.u('H')):
            k=r.u('I');ty=k&255;d[s.toc[k>>8]]=(ty,r.u('B') if ty==0 else r.u('i') if ty==1 else r.u('f') if ty==2 else r.s() if ty==3 else m.ustr(r))
        return d
    def set_teams(s,teams):
        b=struct.pack('<I',len(teams))
        for d in teams:
            b+=struct.pack('<H',len(d))
            for k,(ty,v) in d.items():
                b+=struct.pack('<I',s.key(k)<<8|ty)
                b+=bytes([v]) if ty==0 else struct.pack('<i',v) if ty==1 else struct.pack('<f',v) if ty==2 else struct.pack('<H',len(v))+(v.encode('latin1') if ty==3 else v.encode('utf-16le'))
        [k for k in s.kids if k.name=='Teams'][0].head=b
def hooks(d):return [d[f'teamGenericScriptHook{i}'][1] for i in range(16) if d.get(f'teamGenericScriptHook{i}',(3,''))[1]]
def set_hooks(d,h):
    if len(h)>16:raise ValueError(f"{d['teamName'][1]}: {len(h)} hooks, engine keeps 16")
    for i in range(16):d.pop(f'teamGenericScriptHook{i}',None)
    for i,x in enumerate(h):d[f'teamGenericScriptHook{i}']=(3,x)
CORPUS=pathlib.Path(__file__).resolve().parent/'game/libraries'
@functools.lru_cache(None)
def _signatures():
    sig={}
    for f in sorted(CORPUS.glob('*/*.map'),key=lambda p:p.as_posix()):      # the first map that uses a script action decides how we write it: the same on every disk
        b=m.raw(f);t,p=m.toc(b)
        def walk(p,e):
            for nm,v,a,x in m.chunks(b,p,e,t):
                if nm in LEAF:
                    r=m.R(b,a,x);ty=r.u('I');name=t[r.u('I')>>8];n=r.u('I');s=[]
                    for _ in range(n):
                        pt=r.u('I')
                        if pt==16:r.p+=12;s.append((pt,'c'));continue
                        i=r.u('i');fl=r.u('f');st=r.s();s.append((pt,'s' if st else 'i' if i else 'f' if fl else '?'))
                    kind='Condition' if nm=='Condition' else 'ScriptAction';k=(kind,name)
                    if k in sig:s=[(q,w if w!='?' else o) for (q,w),(_,o) in zip(s,sig[k][2])]
                    sig[k]=(v,ty,s,b[r.p:x])
                elif nm in('PlayerScriptsList','ScriptList','OrCondition'):walk(a,x)
                elif nm=='ScriptGroup':r=m.R(b,a);r.s();walk(r.p+(2 if v>=2 else 1),x)
                elif nm=='Script':r=m.R(b,a);[r.s() for _ in range(4)];walk(r.p+6+(4 if v>=2 else 0),x)
        walk(p,len(b))
    return sig
def signature(kind,name):
    v,ty,s,extra=_signatures()['Condition' if kind=='Condition' else 'ScriptAction',name]
    return v,ty,[(p,'i' if w=='?' else w) for p,w in s],extra
