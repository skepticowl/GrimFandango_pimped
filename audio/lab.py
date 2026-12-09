import struct,sys,os
def entries(path):
    f=open(path,'rb'); h=f.read(16)
    assert h[:4]==b'LABN',h
    n,strsz=struct.unpack('<II',h[8:16])
    ents=f.read(16*n); names=f.read(strsz)
    out=[]
    for i in range(n):
        no,off,sz,_=struct.unpack('<IIII',ents[i*16:i*16+16])
        nm=names[no:names.index(b'\0',no)].decode('latin1')
        out.append((nm,off,sz))
    return out
if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='list':
        for p in sys.argv[2:]:
            for nm,off,sz in entries(p): print(os.path.basename(p),nm,sz)
    elif cmd=='x':
        p,pat,dst=sys.argv[2],sys.argv[3],sys.argv[4]
        import fnmatch
        f=open(p,'rb')
        for nm,off,sz in entries(p):
            if fnmatch.fnmatch(nm.lower(),pat.lower()):
                f.seek(off); d=f.read(sz)
                os.makedirs(dst,exist_ok=True); open(os.path.join(dst,nm),'wb').write(d)
