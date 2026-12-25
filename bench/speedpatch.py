"""speedpatch.py IN.exe OUT.exe [--without NAME,...] [--open-bfme DIR]: put the headless speed layer (speed.cpp) on top of a test exe.
IN.exe is any exe with the match runner in it (bench/build_exe.py, or a build with the native brain); nothing in it is lost.
--without leaves a part out, to find a culprit: an export name of speed.cpp, or early, intro, calls.
Needs WINEPREFIX set to a prefix nobody else compiles in."""
import sys,struct,csv,argparse,pathlib,tempfile
from capstone import Cs,CS_ARCH_X86,CS_MODE_32
HERE=pathlib.Path(__file__).resolve().parent
A=argparse.ArgumentParser();A.add_argument('--open-bfme',type=pathlib.Path,default=HERE.parents[1]/'ref/Open-BFME-1');A.add_argument('src');A.add_argument('dst');A.add_argument('--without',default='');A.add_argument('--define',action='append',default=[]);a=A.parse_args()
ROOT=a.open_bfme.resolve();sys.path.insert(0,str(ROOT/'tools'))
import modbuild as m
from cave import PE
m.CL_FLAGS=[f for f in m.CL_FLAGS if f!='-O1']+['-O2','-G7']
OFF=set(filter(None,a.without.split(',')));used=set()
def on(name):
    if name in OFF:used.add(name);return False
    return True
pe=PE(a.src);BASE=pe.image_base
pe.add_cave(0x80000,name='.speed')
with tempfile.TemporaryDirectory() as tmp:
    obj=m.compile_payload(HERE/'speed.cpp',pathlib.Path(tmp)/'speed.obj',defines=tuple(a.define))
    img=m.link_payload(obj,'skip_gameclient',pathlib.Path(tmp)/'speed.exe')
    blob,E=m.blob_at(img,BASE+pe.next_rva())
pe.alloc(blob)
E={(n[1:] if n[0] in '@_' else n).split('@')[0]:va for n,va in E.items()}      # @name@8 (fastcall), _name@60 (stdcall)
print(' '.join(sorted(E)))
assert any(n.startswith('r_') for n in E)
text=next(s for s in pe.sections() if s['vaddr']==0x1000);LO,HI=text['vaddr'],text['vaddr']+min(text['vsize'],text['rsize'])
off=pe.rva_to_off
def jmp(at,to):
    if pe.data[off(at)]==0xE9:raise SystemExit(f'{at:08X} is already hooked in {a.src}: its replacement here would throw that hook away')
    pe.write(at,b'\xe9'+struct.pack('<i',to-(at+5)))
if on('early'):pe.detour_call(0x0007F3F0,E['early'],args=())   # start of the game's own main: the C runtime replacements
# conditional skips keep the original reachable
for rva,name in((0x004329D0,'skip_gameclient'),(0x006BAC30,'skip_pump'),(0x006B9C90,'skip_sound')):
    if on(name):pe.detour_call(rva,E[name],args=('ecx',),swallow_ret=0)
# originals that a replacement still calls: a trampoline with the moved prologue
for name,va in E.items():
    if name.startswith('o_') and on('r_'+name[2:]):
        rva=int(name[2:],16);b,n,ins=pe._steal(rva);at=pe.next_rva();body=pe._relocate(ins,rva,at)
        got=pe.alloc(body+b'\xe9'+struct.pack('<i',rva+n-(at+len(body)+5)));assert got==at
        pe.write(va-BASE,struct.pack('<I',BASE+at))
for name,va in E.items():
    if name.startswith('r_') and on(name):jmp(int(name[2:],16),va-BASE)
# direct calls: skip the linker's jump table (60,965 jmp stubs), and hand c_ functions their callers
redirect={int(n[2:],16):va-BASE for n,va in E.items() if n.startswith('c_') and on(n)}
def final(rva):
    seen=[rva]
    while LO<=rva<HI and pe.data[off(rva)]==0xE9:
        rva=rva+5+struct.unpack_from('<i',pe.data,off(rva)+1)[0]
        if rva in seen:raise SystemExit('jump loop '+' '.join(f'{r:x}' for r in seen))
        seen.append(rva)
    return rva
ILT_END=0x5B6C0                                          # the linker's jump table fills .text up to here
# only bytes that decode as a call or jump when each function is read from its start: a bare byte search would hit operands
D=bytes(pe.data);o0=text['raddr']-LO;n=k=0;md=Cs(CS_ARCH_X86,CS_MODE_32)
F=sorted({int(r[2],16) for r in csv.reader(open(ROOT/'targets/game/reverse/functions.csv',encoding='latin1')) if len(r)>2 and r[2].startswith('0x')})
F=[f for f in F if ILT_END<=f<HI]+[HI]
for f,end in zip(F,F[1:]):
    at=f
    while at<end:
        stop=at
        for q,size,mn,_ in md.disasm_lite(D[o0+at:o0+end],at):
            stop=q+size
            if size!=5 or mn not in('call','jmp'):continue
            to=stop+struct.unpack_from('<i',D,o0+q+1)[0]
            if to in redirect and mn=='call':pe.write(q+1,struct.pack('<i',redirect[to]-stop));k+=1
            elif LO<=to<ILT_END and D[o0+to]==0xE9 and on('calls'):pe.write(q+1,struct.pack('<i',final(to)-stop));n+=1
        at=max(stop,at)+1 if stop<end else end              # data in code (jump tables): step over it
print(f'{n} calls and jumps past the jump table, {k} calls redirected')
assert k or not redirect
if on('intro'):                                           # the title picture: five seconds on the wall clock
    at=off(0x0042EF42);assert pe.data[at:at+6]==bytes.fromhex('8db888130000');struct.pack_into('<I',pe.data,at+2,0)
if OFF-used:raise SystemExit(f'unknown parts {sorted(OFF-used)}')
pe.save(a.dst);pathlib.Path(a.dst).with_suffix('.map').write_text(''.join(f'{va:x} {n}\n' for n,va in sorted(E.items(),key=lambda x:x[1])))
print(a.dst,len(pe.data),'exports',len(E))
