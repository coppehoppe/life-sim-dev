"""Rebuild the self-contained portrait index from finished square paintings."""
from base64 import b64encode
from pathlib import Path
from subprocess import check_output

root = Path(__file__).resolve().parents[1]
target = root / 'life-v12.html'
lines = ['// BEGIN resident paintings']
for ident in (1,2,3,4,5,61,62,63,64,65,66,67,68,69,70,217,219,221,223,225):
    img = root / 'assets' / 'portraits' / f'{ident}.png'
    data = check_output(['convert',str(img),'-resize','320x320','-quality','88','webp:-'])
    lines.append(f"registerPainting({ident},'data:image/webp;base64,{b64encode(data).decode()}');")
s = target.read_text()
start = s.index('// BEGIN resident paintings')
end = s.index('// END resident paintings',start)
target.write_text(s[:start]+'\n'.join(lines)+'\n'+s[end:])
