"""Crea un archivio LABN (formato del gioco) con tutti i file di una cartella."""
import sys, os, struct
src, dst = sys.argv[1], sys.argv[2]
names = sorted(os.listdir(src))
strtab = b''.join(n.encode('latin1') + b'\0' for n in names)
hdr = 16 + 16 * len(names) + len(strtab)
ents, off, so = [], hdr, 0
for n in names:
    sz = os.path.getsize(os.path.join(src, n))
    ents.append(struct.pack('<IIII', so, off, sz, 0))
    so += len(n) + 1; off += sz
with open(dst, 'wb') as f:
    f.write(b'LABN' + struct.pack('<III', 0x10000, len(names), len(strtab)))
    f.write(b''.join(ents)); f.write(strtab)
    for n in names:
        with open(os.path.join(src, n), 'rb') as g:
            f.write(g.read())
print(len(names), 'file,', off, 'byte ->', dst)
