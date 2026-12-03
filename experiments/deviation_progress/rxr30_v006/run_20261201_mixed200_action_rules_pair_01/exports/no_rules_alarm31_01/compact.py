"""Build the space-limited online edition, leaving the full offline replay intact."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json, shutil
from PIL import Image

here=Path(__file__).resolve().parent
root=here.parents[5]
out=root/'outputs'/here.relative_to(root/'experiments')
src=out/'online'
dst=out/'online_compact'
dst.mkdir(exist_ok=False)
files=json.loads((src/'online_manifest.json').read_text())['assets']

def convert(name):
    target=dst/name
    target.parent.mkdir(parents=True,exist_ok=True)
    if name.endswith('.png'):
        shutil.copyfile(src/name,target)
        return name
    target=target.with_suffix('.webp')
    with Image.open(src/name) as im:
        im.resize((960,720),Image.Resampling.LANCZOS).save(target,quality=42,method=2)
    return target.relative_to(dst).as_posix()

with ThreadPoolExecutor(max_workers=6) as pool:
    names=list(pool.map(convert,files))
page=(src/'index.html').read_text()
for old,new in zip(files,names):
    if old!=new:
        page=page.replace('"'+old+'"','"'+new+'"')
old='ctx.drawImage(im,(s%3)*640,Math.floor(s/3)*480,640,480,0,0,640,480)'
assert old in page
page=page.replace(old,'ctx.drawImage(im,(s%3)*320,Math.floor(s/3)*240,320,240,0,0,640,480)')
(dst/'index.html').write_text(page)
(dst/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=names)))
print(sum((dst/f).stat().st_size for f in names),flush=True)
