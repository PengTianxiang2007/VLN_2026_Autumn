"""Convert every original RGB frame to WebP and store only one copy per distinct image."""
from select_cases import *
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import io,base64,os
from collections import Counter
def encode(path):
    data=path.read_bytes()
    key=hashlib.sha256(data).hexdigest()
    folder=OUT/'encoded'
    dest=folder/(key+'.webp')
    if not dest.exists():
        with Image.open(io.BytesIO(data)) as im:
            pic=im.convert('RGB')
            temp=folder/(key+'_'+str(os.getpid())+'_'+str(id(im))+'.tmp')
            pic.save(temp,format='WEBP',quality=84,method=3)
            os.replace(temp,dest)
    return key
def collect():
    entries=load(HERE/'selection.json')['entries']
    src={r['group']+'_'+r['key']:r for r in load(SOURCE)}
    (OUT/'encoded').mkdir(parents=True,exist_ok=True)
    media={};sizes=Counter()
    with ThreadPoolExecutor(10) as pool:
        for e in entries:
            r=src[e['id']]; p=ROOT/r['capture']
            files=[p/f'{i:04d}.png' for i in range(len(r['actions'])+1)]
            with Image.open(files[0]) as f:sizes[str(f.size)]+=len(files)
            media[e['id']]=list(pool.map(encode,files))
            print(e['n'],e['id'],len(files),len(set(media[e['id']])),flush=True)
    (OUT/'media.json').write_text(json.dumps(media))
    print('sizes',sizes,'unique png',len({v for a in media.values() for v in a}),flush=True)
if __name__=='__main__':collect()
