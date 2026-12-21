"""Package the transparent watercolor sheets into the offline game."""
from base64 import b64encode
from pathlib import Path
from subprocess import check_output

root = Path(__file__).resolve().parents[1]
target = root / 'life-v12.html'
lines = ['// BEGIN northwest art']
for key in ['farm','guild','crops']:
    image = root / 'assets' / 'northwest' / f'{key}.png'
    data = check_output(['convert',str(image),'-quality','90','webp:-'])
    lines.append(f"  assets.{key}Art='data:image/webp;base64,{b64encode(data).decode()}';")
s = target.read_text()
start = s.index('// BEGIN northwest art')
end = s.index('// END northwest art',start)
target.write_text(s[:start]+'\n'.join(lines)+'\n'+s[end:])
