"""Rebuild the self-contained portrait index from finished square paintings."""
from base64 import b64encode
from pathlib import Path
from subprocess import check_output

root = Path(__file__).resolve().parents[1]
target = root / 'life-v12.html'
lines = ['// BEGIN resident paintings']
for ident in [*range(1,18), *range(61,95), *range(216,226), *range(227,240,2)]:
    img = root / 'assets' / 'portraits' / f'{ident}.png'
    data = check_output(['convert',str(img),'-resize','320x320','-quality','88','webp:-'])
    lines.append(f"registerPainting({ident},'data:image/webp;base64,{b64encode(data).decode()}');")
s = target.read_text()
start = s.index('// BEGIN resident paintings')
end = s.index('// END resident paintings',start)
target.write_text(s[:start]+'\n'.join(lines)+'\n'+s[end:])
