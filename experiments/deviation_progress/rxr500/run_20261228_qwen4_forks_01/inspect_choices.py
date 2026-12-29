"""Inspect the actual cited views and the rest of the same window. A subset can be drawn by hash."""
import sys
from review import HERE, OUT, OLD, load, key
from PIL import Image, ImageDraw

phase,arm,limit=sys.argv[1:4]
base=OUT/'audit'
refs={}
src={r['group']+'_'+r['key']:r['capture'] for r in load(OLD/'inputs.json')}
for p in sorted((OUT/phase/arm).glob('*/result.json')):
    for row in load(p)['memory']['spatiotemporal']:
        for f in row['forks']:
            refs[p.parent.name,f['at']] = (p.parent.name,row,f)
rank=sorted(refs,key=lambda x:key(x[0]+'/'+str(x[1])))
selected=[refs[k] for k in rank[:int(limit)]]
size=235
for start in range(0,len(selected),5):
    group=selected[start:start+5]
    h=size+32
    canvas=Image.new('RGB',(size*5,h*len(group)),'black')
    draw=ImageDraw.Draw(canvas)
    for j,(tag,r,f) in enumerate(group):
        y=j*h
        info=f"{start+j+1}  {tag}  {r['start']}-{r['end']}  {r['executed']}   at={f['at']}   choice={f['choice']}   via={f['via']}"
        desc=' | '.join(f['exits'])
        print(info,desc)
        draw.text((3,y),info,fill='white')
        draw.text((3,y+14),desc,fill='#FAED95')
        ids=r['views']
        at=f['at']; pos=ids.index(at)
        frames=[ids[0],ids[max(0,pos-1)],at,f['via'] if f['choice'] else ids[min(pos+1,len(ids)-1)],ids[-1]]
        for k,i in enumerate(frames):
            with Image.open(f"{src[tag]}/{i:04d}.png") as im:
                im.thumbnail((size,size))
                canvas.paste(im,(k*size,y+32))
            draw.text((k*size+2,y+33),str(i),fill='#FFFF00' if k==2 else 'white',stroke_width=2,stroke_fill='black')
    canvas.save(base/f'{phase}-{arm}-cite-{start//5+1}.jpg',quality=91)
