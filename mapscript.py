"""Decode BFME1 .map script libraries (EAR refpack + CkMp chunks) to readable text."""
import struct,sys,pathlib
def unref(b):
    assert b[:4]==b'EAR\0'; size=struct.unpack('<I',b[4:8])[0]; d=b[8:]
    fl=d[0]; assert d[1]==0xfb
    p=2; n=4 if fl&0x80 else 3
    if fl&1:p+=n
    p+=n; o=bytearray()
    while 1:
        c=d[p]
        if c<0x80:
            e=d[p+1];p+=2;l=c&3;o+=d[p:p+l];p+=l;off=((c&0x60)<<3)+e+1;m=((c&0x1c)>>2)+3
        elif c<0xc0:
            e,f=d[p+1],d[p+2];p+=3;l=e>>6;o+=d[p:p+l];p+=l;off=((e&0x3f)<<8)+f+1;m=(c&0x3f)+4
        elif c<0xe0:
            e,f,g=d[p+1:p+4];p+=4;l=c&3;o+=d[p:p+l];p+=l;off=((c&0x10)<<12)+(e<<8)+f+1;m=((c&0xc)<<6)+g+5
        elif c<0xfc:
            l=((c&0x1f)+1)*4;p+=1;o+=d[p:p+l];p+=l;continue
        else:
            l=c&3;p+=1;o+=d[p:p+l];break
        for _ in range(m):o.append(o[-off])
    assert len(o)==size,(len(o),size)
    return bytes(o)
def raw(path):
    b=pathlib.Path(path).read_bytes()
    return unref(b) if b[:4]==b'EAR\0' else b
class R:
    def __init__(s,b,p=0,e=None):s.b=b;s.p=p;s.e=len(b) if e is None else e
    def u(s,f):
        n=struct.calcsize('<'+f);v=struct.unpack_from('<'+f,s.b,s.p);s.p+=n;return v[0]
    def s(s_):
        n=s_.u('H');v=s_.b[s_.p:s_.p+n].decode('latin1');s_.p+=n;return v
def toc(b):
    assert b[:4]==b'CkMp';n=struct.unpack('<I',b[4:8])[0];p=8;t={}
    for _ in range(n):
        l=b[p];nm=b[p+1:p+1+l].decode();p+=1+l;t[struct.unpack_from('<I',b,p)[0]]=nm;p+=4
    return t,p
def chunks(b,p,e,t):
    while p<e:
        i,v,sz=struct.unpack_from('<IHI',b,p);yield t[i],v,p+10,p+10+sz;p+=10+sz
def parm(r):
    ty=r.u('I')
    if ty==16: # coord
        return ty,(r.u('f'),r.u('f'),r.u('f'))
    i=r.u('i');f=r.u('f');s=r.s()
    return ty,(s if s else (f if f else i))
def node(b,t,p,e,cls,ver):
    r=R(b,p,e);ty=r.u('I');k=r.u('I');name=t[k>>8] ;n=r.u('I');ps=[parm(r) for _ in range(n)]
    extra=b[r.p:e]
    return name,ps,extra
def dump(b,t,p,e,ind,out):
    for nm,v,s,x in chunks(b,p,e,t):
        r=R(b,s,x);I='  '*ind
        if nm=='PlayerScriptsList':dump(b,t,s,x,ind,out)
        elif nm=='ScriptList':
            out.append(f'{I}ScriptList');dump(b,t,s,x,ind+1,out)
        elif nm=='ScriptGroup':
            g=r.s();a=r.u('B');sub=r.u('B') if v>=2 else 0
            out.append(f'{I}GROUP "{g}" active={a} sub={sub}');dump(b,t,r.p,x,ind+1,out)
        elif nm=='Script':
            g=r.s();c=[r.s() for _ in range(3)];fl=[r.u('B') for _ in range(6)];d=r.u('i') if v>=2 else 0
            out.append(f'{I}SCRIPT "{g}" active={fl[0]} oneshot={fl[1]} E/N/H={fl[2]}{fl[3]}{fl[4]} sub={fl[5]} every={d}s'+(''.join(f' //{q}' for q in c if q)))
            dump(b,t,r.p,x,ind+1,out)
        elif nm=='OrCondition':
            out.append(f'{I}IF');dump(b,t,s,x,ind+1,out)
        elif nm in('Condition','ScriptAction','ScriptActionFalse'):
            a,ps,ex=node(b,t,s,x,nm,v)
            tag={'Condition':'','ScriptAction':'DO ','ScriptActionFalse':'ELSE '}[nm]
            en=''
            if len(ex)>=4:
                q=struct.unpack('<'+'i'*(len(ex)//4),ex[:len(ex)//4*4])
                if q[0]==0:en=' [DISABLED]'
                if len(q)>1 and q[1]:en+=' [NOT]'
            out.append(f'{I}{tag}{a}({", ".join(str(z[1]) for z in ps)}){en}')
        else:out.append(f'{I}<{nm} v{v} {x-s}b>')
if __name__=='__main__':
    for f in sys.argv[1:]:
        b=raw(f);t,p=toc(b);out=[]
        dump(b,t,p,len(b),0,out);print(f'=== {f}');print('\n'.join(out))
def dic(r,t):
    n=r.u('H');d={}
    for _ in range(n):
        k=r.u('I');ty=k&0xff;name=t[k>>8]
        d[name]=r.u('B') if ty==0 else r.u('i') if ty==1 else r.u('f') if ty==2 else r.s() if ty==3 else (lambda n:r.b[r.p-0:r.p] or 0)(0) if ty>4 else ustr(r)
    return d
def ustr(r):
    n=r.u('H');v=r.b[r.p:r.p+2*n].decode('utf-16le');r.p+=2*n;return v
def teams(path):
    b=raw(path);t,p=toc(b)
    for nm,v,s,x in chunks(b,p,len(b),t):
        if nm=='Teams':
            r=R(b,s,x);n=r.u('I');out=[]
            for _ in range(n):out.append((r.s() if v>=2 else None,dic(r,t)))
            return out,r.p==x
def libs(path):
    b=raw(path);t,p=toc(b)
    for nm,v,s,x in chunks(b,p,len(b),t):
        if nm=='LibraryMapLists':return [(n2,b[s2:x2]) for n2,_,s2,x2 in chunks(b,s,x,t)]
