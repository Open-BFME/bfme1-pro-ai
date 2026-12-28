#!/usr/bin/env python3
"""patch.py LOTRBFME.EXE : writes lotrbfme-proai.exe beside your own lotrbfme.exe, which stays as it is.
Needs Python 3 and the ini files that extract.py takes from your game. payload.bin holds only this project's code; every byte of the game comes from your file."""
import sys,json,struct,zlib,hashlib,pathlib,importlib.util
def sections(b):
    pe=struct.unpack_from('<I',b,0x3C)[0];n,opt=struct.unpack_from('<H',b,pe+6)[0],struct.unpack_from('<H',b,pe+20)[0];t=pe+24+opt
    return pe,t,[struct.unpack_from('<IIII',b,t+40*i+8) for i in range(n)]          # virtual size, address, raw size, raw offset
def offset(b,rva):
    for vs,va,rs,raw in sections(b)[2]:
        if va<=rva<va+rs:return raw+rva-va
    raise SystemExit(f'0x{rva:X} is not in the file')
def end_of_image(b):
    align=lambda v,a:(v+a-1)//a*a
    return align(max(va+vs for vs,va,_,_ in sections(b)[2]),0x1000)
def table(ini=None):
    """What the general must know of the player's own ini files (matchups.py); extract.py has put them into game/."""
    ini=pathlib.Path(ini) if ini else pathlib.Path(__file__).resolve().parents[1]/'game/data/ini'
    if not ini.is_dir():raise SystemExit(f'no game files in {ini}: run  python3 extract.py GAME_DIR  first')
    spec=importlib.util.spec_from_file_location('proai_matchups',pathlib.Path(__file__).with_name('matchups.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m.table(ini)
def apply(exe,payload,numbers):
    """exe with the payload's section added, its hooks written and the table of matchups filled in. The payload was linked for exactly this image."""
    head,_,body=payload.partition(b'\n');h=json.loads(head);code=zlib.decompress(body);b=bytearray(exe)
    sha=hashlib.sha256(exe).hexdigest()
    if sha not in h['exes']:
        raise SystemExit(f"This is not an exe of Patch 2.22 that this Pro AI was made for. If the patch is newer, get the newest Pro AI.\n  known sha256  {' or '.join(h['exes'])}\n  this file has {sha}\nNothing was written.")
    pe,table,S=sections(b);at=h['section'];align=lambda v,a:(v+a-1)//a*a
    if end_of_image(b)!=at:raise SystemExit('payload.bin and the exe do not belong together')
    entry=table+40*len(S);header=struct.unpack_from('<I',b,pe+24+60)[0]
    if entry+40>header:raise SystemExit('no room for another section in the exe header')
    raw=len(b);assert raw==max(o+r for _,_,r,o in S) and raw%0x200==0
    code=bytearray(code.ljust(align(len(code),0x1000),b'\0'))
    jump=lambda op,src,dst:bytes([op])+struct.pack('<i',dst-src-5)
    for q in h['hooks']:                                       # hook -> our code -> the instructions it replaced -> back
        if q['repair'] and not h['exes'][sha]:continue         # that exe has a repair of its own there
        o=offset(b,q['at']);n=q['taken'];end=q['code']+len(q['shim'])//2
        block=bytes.fromhex(q['shim'])+bytes(b[o:o+n]);block+=jump(0xE9,at+end+n,q['at']+n)
        code[q['code']:q['code']+len(block)]=block
        b[o:o+n]=jump(0xE9,q['at'],at+q['code']).ljust(n,b'\x90')
    for t in h['tables']:                                      # one for each general in the payload
        assert code[t:t+8]==b'NOTABLE\0' and numbers[:8]==b'MATCHUPS';code[t:t+len(numbers)]=numbers
    for rva,to in h['calls']:
        o=offset(b,rva);assert b[o]==0xE8;b[o:o+5]=jump(0xE8,rva,at+to)
    for rva,was,now in h['bytes']:
        o=offset(b,rva);assert b[o]==was;b[o]=now
    struct.pack_into('<8sIIIIIIHHI',b,entry,b'.proai',h['size'],at,len(code),raw,0,0,0,0,0xE0000020)
    struct.pack_into('<H',b,pe+6,len(S)+1);struct.pack_into('<I',b,pe+24+56,at+align(h['size'],0x1000));struct.pack_into('<I',b,pe+24+64,0)
    return bytes(b+code)
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit(__doc__)
    src=pathlib.Path(sys.argv[1])
    if not src.is_file():raise SystemExit(f'no such file: {src}')
    out=src.with_name('lotrbfme-proai.exe')
    if out.resolve()==src.resolve():raise SystemExit('give the original lotrbfme.exe, not the patched one')
    new=apply(src.read_bytes(),(pathlib.Path(__file__).parent/'payload.bin').read_bytes(),table())
    out.write_bytes(new);print(f'wrote {out}\nStart the game with it: lotrbfme-proai.exe -mod <path of pro.All.big>')
