"""Extract EA BIG archives: big.py out_dir archive... (later archives override)"""
import struct,sys,pathlib
def entries(p):
    d=pathlib.Path(p).read_bytes()
    assert d[:4] in(b'BIGF',b'BIG4'),p
    n=struct.unpack('>I',d[8:12])[0];o=16
    for _ in range(n):
        off,sz=struct.unpack('>II',d[o:o+8]);e=d.index(b'\0',o+8)
        yield d[o+8:e].decode('latin1').replace('\\','/').lower(),d[off:off+sz];o=e+1
if __name__=='__main__':
    out=pathlib.Path(sys.argv[1])
    for a in sys.argv[2:]:
        c=0
        for n,b in entries(a):
            f=out/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b);c+=1
        print(a,c)
def pack(root,dst):
    fs=[(str(p.relative_to(root)).replace('/','\\'),p.read_bytes()) for p in sorted(pathlib.Path(root).rglob('*'),key=lambda p:p.parts) if p.is_file()]
    hdr=16+sum(8+len(n)+1 for n,_ in fs);o=hdr;t=b''
    for n,b in fs:t+=struct.pack('>II',o,len(b))+n.encode()+b'\0';o+=len(b)
    pathlib.Path(dst).write_bytes(b'BIGF'+struct.pack('<I',o)+struct.pack('>II',len(fs),hdr)+t+b''.join(b for _,b in fs))
