"""build.py OPEN_BFME_1_DIR RETAIL_EXE... [--test TEST_RUNNER_EXE OUT_EXE] : compiles brain.cpp and the behaviours.
Without --test it needs both exes of EXES and writes payload.bin, which patch.py puts into a player's exe. With --test it puts the same code into a
copy of the headless test runner that was made from RETAIL_EXE (bench/mkexe.sh). Needs Open-BFME-1's MSVC 7.1 and, on Linux, Wine."""
import sys,json,struct,zlib,hashlib,pathlib,tempfile
EXES={'4e091c14814dd0e3fbe12155091c8280ed768c271580b089562f076609a00c30':True,      # the game's exes of Patch 2.22: does it need FIXES?
      'c5c5362f39c88df738abe79da1fd894c1ed0bb6df65e8666006489d8e80b9cff':False}     # since 28 Dec 2026 it has the 2.22 team's own repairs, in the same functions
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
        (0x0022660C,'check_added',('edi','esi'),None),              # and at its start, before any repair
        (0x0023CABA,'check_combined',('ecx','stack_offset:0x24'),None),   # HordeContain::canCombine
        (0x002793C6,'check_guard',('stack_offset:0x8',),None),      # AIUpdateInterface::privateGuardObject
        (0x0038AE90,'stress_frame',(),None)]                        # stress.cpp, test runner only: before the deleted objects go
CALLS=[(0x005B095E,'beacons_allowed'),(0x005B0A60,'beacons_allowed')]   # CommandTranslator: "is this a network game?" for the beacon key and for its delete key
BYTES=[(0x005B099B,0x74,0xEB)]                                      # the beacon key again: skip "or are there two humans?" (netMinPlayers)
SHIMS=0x400                                                         # the section starts with the hooks' glue, then the compiled code
sha=lambda p:hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def payload(exe,image,wanted,exes):
    b=exe.read_bytes();at=patch.end_of_image(b);base=0x400000
    code,entries=m.blob_at(image,base+at+SHIMS);find=lambda n:next(v for k,v in entries.items() if k.strip('_@').split('@')[0]==n)-base-at
    pe=cave.PE(exe);cur=0;hooks=[]
    for rva,name,args,pops,*into in wanted:
        stolen,n,ins=pe._steal(rva)
        if pe._relocate(ins,rva,rva+0x1000)!=stolen:raise SystemExit(f'0x{rva:X}: the replaced instructions cannot be moved')
        shim=pe.shim(base+at+find(name),base+at+cur,args=args,swallow_ret=pops,**{f'replace_{r}':True for r in into})
        hooks.append(dict(at=rva,taken=n,code=cur,shim=shim.hex(),repair=(rva,name,args,pops,*into) in FIXES));cur+=(len(shim)+n+5+15)//16*16
    if cur>SHIMS:raise SystemExit('SHIMS is too small')
    head=dict(exes=exes,section=at,size=SHIMS+len(code),hooks=hooks,calls=[(r,find(n)) for r,n in CALLS],bytes=BYTES,tables=[v-base-at for k,v in entries.items() if k.strip('_@').split('@')[0].endswith('match_table')])
    return json.dumps(head).encode()+b'\n'+zlib.compress(b'\0'*SHIMS+code.rstrip(b'\0'),9)
with tempfile.TemporaryDirectory() as t:
    t=pathlib.Path(t);test='--test' in sys.argv;retail=sys.argv[2:sys.argv.index('--test')] if test else sys.argv[2:];hooks=HOOKS+FIXES*(not test or EXES[sha(*retail)])+CHECKS*test
    (t/'all.cpp').write_text(''.join(f'#include "{m.toolchain.wine_path(HERE/f)}"\n' for f in ('brain.cpp','fixes.cpp',*['check.cpp','stress.cpp']*test)))
    image=m.link_payload(m.compile_payload(t/'all.cpp',t/'all.obj'),'brain_frame',t/'all.exe')
    if test:
        runner,out=map(pathlib.Path,sys.argv[sys.argv.index('--test')+1:]);p=payload(runner,image,hooks,{sha(runner):True});out.write_bytes(patch.apply(runner.read_bytes(),p,patch.table()));print(out)
    else:
        if sorted(map(sha,retail))!=sorted(EXES):raise SystemExit('give both exes of EXES')
        retail=sorted(map(pathlib.Path,retail),key=lambda e:not EXES[sha(e)]);p=payload(retail[0],image,hooks,EXES);head=json.loads(p.split(b'\n',1)[0])
        a,b=(e.read_bytes() for e in retail)
        for at,n in [(q['at'],q['taken']) for q in head['hooks'] if not q['repair']]+[(r,5) for r,_ in CALLS]+[(r,1) for r,*_ in BYTES]:
            if a[patch.offset(a,at):][:n]!=b[patch.offset(b,at):][:n]:raise SystemExit(f'0x{at:X}: the two exes differ under a hook')
        for e in retail:patch.apply(e.read_bytes(),p,patch.table())
        (HERE/'payload.bin').write_bytes(p);print('payload.bin',len(p),'bytes')
