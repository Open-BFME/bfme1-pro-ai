"""build_exe.py VARIANT OUT.exe OPEN_BFME_1_DIR RETAIL_EXE: the test runner, a hook compiled into a copy of the game exe.
Only for headless testing: the AI itself needs no exe change. Variants are the match runner plus the levers in VARIANTS."""
import sys,pathlib,struct
ROOT=pathlib.Path(sys.argv[3]).resolve();BASE=str(pathlib.Path(sys.argv[4]).resolve())
sys.path.insert(0,str(ROOT/'tools'))
import modbuild as m
SKIP=(0x0006B830,'lever_skip_client',('ecx',),0)       # GameEngine::_bfme_shouldSkipClientFrame
NOGC=(0x004329D0,'lever_no_gameclient',('ecx',),0)     # GameClient::update
DRAW=0x006F3FC0          # W3DDisplay::draw
DRAWABLE=0x0041BE60      # Drawable::updateDrawable
PARTICLE=0x005C37E0      # ParticleSystemManager::update
# name: (defines, extra hooks, functions stubbed to an immediate ret)
VARIANTS={
 'ref':((),(),()),                                     # renders; run with BFME_FPSLIMIT=1
 'base':((),(),(DRAW,)),                               # same levers as the shared v/nodraw
 'client1':(('LEVER_CLIENT1',),(SKIP,),(DRAW,)),       # full client pass once per logic frame
 'burst':(('LEVER_BURST',),(),(DRAW,)),                # six logic phases in one engine cycle
 'nogc':(('LEVER_NOGC',),(NOGC,),(DRAW,)),             # GameClient::update never runs in a match
 'nodrawable':((),(),(DRAW,DRAWABLE)),
 'noparticle':((),(),(DRAW,PARTICLE)),
 'burstnogc':(('LEVER_BURST','LEVER_NOGC'),(NOGC,),(DRAW,)),
 'umutex':(('LEVER_UMUTEX',),(),(DRAW,)),               # unnamed Win32 mutexes become user-space locks
 'fast':(('LEVER_BURST','LEVER_UMUTEX'),(),(DRAW,)),
 'fastnogc':(('LEVER_BURST','LEVER_UMUTEX','LEVER_NOGC'),(NOGC,),(DRAW,)),
}
name,out=sys.argv[1],pathlib.Path(sys.argv[2])
defines,hooks,stubs=VARIANTS[name.rstrip('2')]              # NAME2 = same levers, rebuilt with the boot-timeline stamps
here=pathlib.Path(__file__).parent
def build(pe,_dir,probe=False):
    return m.build_feature(pe,here/'automatch.cpp','automatch_frame',((m.TARGET_REPLAYFRAME,'automatch_frame',('ecx',)),)+hooks,defines=tuple(d+'=1' for d in defines))
m.UNSHIPPED['900-automatch']=(build,'match runner')
EXPORTS={}
blob_at=m.blob_at
def capture(image,at):
    blob,entries=blob_at(image,at);EXPORTS.update(entries);return blob,entries
m.blob_at=capture
sys.argv=['modbuild','--only','900-automatch','--baseline',BASE,'-o',str(out)]
m.main()
b=bytearray(out.read_bytes())
pe=struct.unpack_from('<I',b,60)[0];n=struct.unpack_from('<H',b,pe+6)[0];o=pe+24+struct.unpack_from('<H',b,pe+20)[0]
PROLOGUE={DRAW:'558bec',DRAWABLE:'83ec34',PARTICLE:'6aff64'}
for rva in stubs:
    off=[rva-va+rp for vs,va,rs,rp in (struct.unpack_from('<IIII',b,o+i*40+8) for i in range(n)) if va<=rva<va+vs]
    assert len(off)==1 and b[off[0]:off[0]+3]==bytes.fromhex(PROLOGUE[rva]),(hex(rva),b[off[0]:off[0]+8].hex())
    b[off[0]]=0xC3
if 'LEVER_UMUTEX' in defines:
    # repoint every code reference to these import slots at the payload's umutex_iat (same order)
    SLOTS=(0x01358F64,0x01358ECC,0x01358CCC,0x01358CF4,0x01358CF8,0x01358F60)
    text=next((va,vs,rp) for vs,va,rs,rp in (struct.unpack_from('<IIII',b,o+i*40+8) for i in range(n)) if va==0x1000)
    for i,slot in enumerate(SLOTS):
        key=struct.pack('<I',slot);at=b.find(key,text[2],text[2]+text[1]);count=0
        while 0<=at<text[2]+text[1]:
            known=bytes(b[at-2:at]) in (b'\xff\x15',b'\xff\x25') or (b[at-2]==0x8b and b[at-1] in (0x0d,0x15,0x1d,0x2d,0x35,0x3d)) or b[at-1]==0xa1
            assert known,(hex(slot),hex(at),b[at-4:at+4].hex())
            struct.pack_into('<I',b,at,EXPORTS['umutex_iat']+4*i);count+=1
            at=b.find(key,at+4,text[2]+text[1])
        assert count,hex(slot)
        print(f'  umutex: slot 0x{slot:08X} -> {count} sites')
out.write_bytes(b)
print(name,out,len(b))
