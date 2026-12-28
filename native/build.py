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
       (0x00277780,'brain_command',('ecx','stack:0'),4),            # AIUpdateInterface::aiDoCommand(parms)
       (0x00340F10,'brain_script',('ecx','stack:0'),8),             # ScriptEngine::executeScript(script, scope)
       (0x001682F0,'brain_teams',('ecx',),0),                       # AIPlayer::update
       (0x00346560,'script_begins',(),None),                        # ScriptEngine::executeActions
       (0x003469B0,'script_ends',(),None)]                          # and its only way out
FIXES=[(0x00226674,'fix_taken_twice',('edi',),None),                 # fixes.cpp: repairs of the game's own crashes, with or without a brain
       (0x002265F0,'fix_take_deleted',('stack:0',),4),
       (0x0023CADB,'fix_combine_deleted',('eax','esi','edi'),None,'eax'),   # the last item: our result goes on in this register
       (0x002793C0,'fix_guard_nobody',('stack:0',),12),
       (0x000F6D80,'fix_forget_team',('stack:0',),None)]
CHECKS=[(0x0038B041,'check_lists',(),None),                         # check.cpp, test runner only: the end of GameLogic::processDestroyList
        (0x00226668,'check_nested',('edi','esi'),None),             # OpenContain::addToContain, after onContaining
        (0x00226622,'check_added',('edi','esi'),None),              # and at its start
        (0x0023CABA,'check_combined',('ecx','stack_offset:0x24'),None),   # HordeContain::canCombine
        (0x002793C6,'check_guard',('stack_offset:0x8',),None),      # AIUpdateInterface::privateGuardObject
        (0x0038AE90,'stress_frame',(),None)]                        # stress.cpp, test runner only: before the deleted objects go
CALLS=[(0x005B095E,'beacons_allowed'),(0x005B0A60,'beacons_allowed')]   # CommandTranslator: "is this a network game?" for the beacon key and for its delete key
BYTES=[(0x005B099B,0x74,0xEB)]                                      # the beacon key again: skip "or are there two humans?" (netMinPlayers)
SHIMS=0x400                                                         # the section starts with the hooks' glue, then the compiled code
def payload(exe,image,wanted):
    b=exe.read_bytes();at=patch.end_of_image(b);base=0x400000
    code,entries=m.blob_at(image,base+at+SHIMS);find=lambda n:next(v for k,v in entries.items() if k.strip('_@').split('@')[0]==n)-base-at
    pe=cave.PE(exe);cur=0;hooks=[]
    for rva,name,args,pops,*into in wanted:
        stolen,n,ins=pe._steal(rva)
        if pe._relocate(ins,rva,rva+0x1000)!=stolen:raise SystemExit(f'0x{rva:X}: the replaced instructions cannot be moved')
        shim=pe.shim(base+at+find(name),base+at+cur,args=args,swallow_ret=pops,**{f'replace_{r}':True for r in into})
        hooks.append(dict(at=rva,taken=n,code=cur,shim=shim.hex()));cur+=(len(shim)+n+5+15)//16*16
    if cur>SHIMS:raise SystemExit('SHIMS is too small')
    head=dict(exe=hashlib.sha256(b).hexdigest(),section=at,size=SHIMS+len(code),hooks=hooks,calls=[(r,find(n)) for r,n in CALLS],bytes=BYTES,tables=[v-base-at for k,v in entries.items() if k.strip('_@').split('@')[0].endswith('match_table')])
    return json.dumps(head).encode()+b'\n'+zlib.compress(b'\0'*SHIMS+code.rstrip(b'\0'),9)
with tempfile.TemporaryDirectory() as t:
    t=pathlib.Path(t);test='--test' in sys.argv;hooks=HOOKS+FIXES+CHECKS*test
    (t/'all.cpp').write_text(''.join(f'#include "{m.toolchain.wine_path(HERE/f)}"\n' for f in ('brain.cpp','fixes.cpp',*['check.cpp','stress.cpp']*test)))
    image=m.link_payload(m.compile_payload(t/'all.cpp',t/'all.obj'),'brain_frame',t/'all.exe')
    if test:
        runner,out=map(pathlib.Path,sys.argv[sys.argv.index('--test')+1:]);p=payload(runner,image,hooks);out.write_bytes(patch.apply(runner.read_bytes(),p,patch.table()));print(out)
    else:
        exe=pathlib.Path(sys.argv[2]);p=payload(exe,image,hooks);patch.apply(exe.read_bytes(),p,patch.table());(HERE/'payload.bin').write_bytes(p);print('payload.bin',len(p),'bytes')
