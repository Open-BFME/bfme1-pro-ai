"""build.py OPEN_BFME_1_DIR RETAIL_EXE [--test TEST_RUNNER_EXE OUT_EXE] : compiles brain.cpp and the behaviours.
Without --test it writes payload.bin, which patch.py puts into a player's exe. With --test it puts the same code into a
copy of the headless test runner (bench/mkexe.sh). Needs Open-BFME-1's MSVC 7.1 and, on Linux, Wine."""
import sys,json,struct,zlib,hashlib,pathlib,tempfile
HERE=pathlib.Path(__file__).resolve().parent;ROOT=pathlib.Path(sys.argv[1]).resolve();sys.path.insert(0,str(ROOT/'tools'))
import cave,modbuild as m
import importlib.util
spec=importlib.util.spec_from_file_location('proai_patch',HERE/'patch.py');patch=importlib.util.module_from_spec(spec);spec.loader.exec_module(patch)
# rva, our function, its arguments, and for a hook that may swallow the call the bytes its `ret` pops
HOOKS=[(0x0034B9A0,'brain_frame',('ecx',),None),                    # ScriptEngine::update: once per logic frame
       (0x00277780,'brain_command',('ecx','stack:0'),4)]            # AIUpdateInterface::aiDoCommand(parms)
CALLS=[(0x005B095E,'beacons_allowed'),(0x005B0A60,'beacons_allowed')]   # CommandTranslator: "is this a network game?" for the beacon key and for its delete key
BYTES=[(0x005B099B,0x74,0xEB)]                                      # the beacon key again: skip "or are there two humans?" (netMinPlayers)
SHIMS=0x200                                                         # the section starts with the hooks' glue, then the compiled code
def payload(exe,image):
    b=exe.read_bytes();at=patch.end_of_image(b);base=0x400000
    code,entries=m.blob_at(image,base+at+SHIMS);find=lambda n:next(v for k,v in entries.items() if k.strip('_@').split('@')[0]==n)-base-at
    pe=cave.PE(exe);cur=0;hooks=[]
    for rva,name,args,pops in HOOKS:
        stolen,n,ins=pe._steal(rva)
        if pe._relocate(ins,rva,rva+0x1000)!=stolen:raise SystemExit(f'0x{rva:X}: the replaced instructions cannot be moved')
        shim=pe.shim(base+at+find(name),base+at+cur,args=args,swallow_ret=pops)
        hooks.append(dict(at=rva,taken=n,code=cur,shim=shim.hex()));cur+=(len(shim)+n+5+15)//16*16
    if cur>SHIMS:raise SystemExit('SHIMS is too small')
    head=dict(exe=hashlib.sha256(b).hexdigest(),section=at,size=SHIMS+len(code),hooks=hooks,calls=[(r,find(n)) for r,n in CALLS],bytes=BYTES)
    return json.dumps(head).encode()+b'\n'+zlib.compress(b'\0'*SHIMS+code.rstrip(b'\0'),9)
with tempfile.TemporaryDirectory() as t:
    t=pathlib.Path(t);image=m.link_payload(m.compile_payload(HERE/'brain.cpp',t/'brain.obj'),'brain_frame',t/'brain.exe')
    if '--test' in sys.argv:
        runner,out=map(pathlib.Path,sys.argv[sys.argv.index('--test')+1:]);p=payload(runner,image);out.write_bytes(patch.apply(runner.read_bytes(),p));print(out)
    else:
        exe=pathlib.Path(sys.argv[2]);p=payload(exe,image);patch.apply(exe.read_bytes(),p);(HERE/'payload.bin').write_bytes(p);print('payload.bin',len(p),'bytes')
