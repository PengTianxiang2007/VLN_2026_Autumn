"""Inspect only the RGB frames shown to the detector. No instruction, labels or predictions in blind panels."""
from pathlib import Path
from PIL import Image,ImageDraw
import json,hashlib,sys,csv
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=OUT.with_name('run_20261227_qwen4_gguf_01')
def load(p):
    return json.loads(p.read_text())
def key(s):
    return hashlib.sha256(('review100/'+s).encode()).digest()
def windows(tags, source):
    for tag in tags:
        p=source/tag/'result.json'
        if not p.is_file(): continue
        m=load(p)['memory']
        timeline=m.get('spatiotemporal',m.get('temporal'))
        for i,r in enumerate(timeline):
            if (r['stop'] and i) or not r.get('views'):continue
            yield tag,r
def sheet(name, items, size=158):
    base=OUT/'audit'
    base.mkdir(exist_ok=True)
    src={r['group']+'_'+r['key']:ROOT/r['capture'] for r in load(OLD/'inputs.json')}
    w,h=8*size,size+19
    for page in range(0,len(items),6):
        group=items[page:page+6]
        canvas=Image.new('RGB',(w,h*len(group)),(18,20,20))
        draw=ImageDraw.Draw(canvas)
        for j,(t,r) in enumerate(group):
            y=j*h
            draw.text((4,y+1),f"{page+j+1}   {t}   {r['start']}-{r['end']}    {r['executed']}",fill='white')
            for k,i in enumerate(r['views']):
                with Image.open(src[t]/f'{i:04d}.png') as im:
                    im.thumbnail((size,size),Image.Resampling.LANCZOS)
                    canvas.paste(im,(k*size,y+18))
                draw.text((k*size+2,y+19),str(i),fill='white',stroke_width=1,stroke_fill='black')
        canvas.save(base/f'{name}-{page//6+1}.jpg',quality=90)
    with (base/f'{name}.json').open('w') as f:
        json.dump([dict(tag=t,**r) for t,r in items],f)
    for j,(t,r) in enumerate(items):
        print(j+1,t,r['start'],r['end'],r['forks'])
if __name__=='__main__':
    phase,arm,mode,n=sys.argv[1:5]
    panel='dev' if phase.startswith('dev') else ('rest' if phase=='full' else phase)
    tags=load(HERE/'split.json')[panel]
    src=OLD/'fixed10' if arm=='original' else OUT/phase/arm
    pool=list(windows(tags,src))
    pool.sort(key=lambda a:key(a[0]+'/'+str(a[1]['start'])))
    if mode=='blind':
        choose={}
        for t,r in pool:choose.setdefault(t,r)
        items=list(choose.items())
    elif mode in ('pred','empty','chosen','pending'):
        items=[(t,r) for t,r in pool if {'pred':bool(r['forks']), 'empty':not r['forks'],
            'chosen':any(f['choice'] for f in r['forks']),'pending':bool(r['forks']) and not any(f['choice'] for f in r['forks'])}[mode]]
    else:
        items=[(t,r) for t,r in pool if t in mode.split(',')]
        items.sort(key=lambda a:(a[0],a[1]['start']))
    sheet(f'{phase}-{arm}-{mode}',items[:int(n)],int(sys.argv[5]) if len(sys.argv)>5 else 158)
