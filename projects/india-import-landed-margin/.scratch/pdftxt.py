import zlib, re, sys

path = sys.argv[1]
d = open(path, 'rb').read()
chunks = []
for m in re.finditer(rb'stream\r?\n(.*?)endstream', d, re.S):
    raw = m.group(1)
    try:
        chunks.append(zlib.decompress(raw))
    except Exception:
        pass
txt = b''.join(chunks).decode('latin-1')

# Pull PDF text-showing operators: (string) Tj  and [ (a) -n (b) ] TJ
out = []
for m in re.finditer(r'\[((?:[^\[\]\\]|\\.)*)\]\s*TJ|\(((?:[^()\\]|\\.)*)\)\s*Tj', txt):
    if m.group(1) is not None:
        parts = re.findall(r'\(((?:[^()\\]|\\.)*)\)', m.group(1))
        out.append(''.join(p for p in parts))
    else:
        out.append(m.group(2))

s = '\n'.join(out)
s = s.replace('\\(', '(').replace('\\)', ')').replace('\\\\', '\\')
s = re.sub(r'[ \t]+', ' ', s)
print(s)
