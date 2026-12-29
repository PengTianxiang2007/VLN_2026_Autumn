"""Contact sheets for all stored at frames, with any cited choice evidence beside each."""
from review import HERE, OUT, OLD, load
from PIL import Image, ImageDraw
import csv,sys
phase,arm=sys.argv[1:3]
src={r['group']+'_'+r['key']:r['capture'] for r in load(OLD/'inputs.json')}
records={(r['tag'],r['at']):r for r in csv.DictReader((HERE/phase/f'{arm}_forks.csv').open())}
items=[]
for n,((tag,at),r) in enumerate(records.items(),1):
    items.append((n,tag,int(at),'at'))
    if int(r['choice']):items.append((n,tag,int(r['via']),'via'))
s=244
for start in range(0,len(items),25):
    group=items[start:start+25]
    page=Image.new('RGB',(5*s,((len(group)+4)//5)*s))
    draw=ImageDraw.Draw(page)
    for j,(n,tag,i,mode) in enumerate(group):
        x,y=(j%5)*s,j//5*s
        with Image.open(f'{src[tag]}/{i:04d}.png') as im:
            im.thumbnail((s,s))
            page.paste(im,(x,y))
        draw.text((x+5,y+3),f'{n} {tag[5:]} {mode}={i}',fill='white' if mode=='at' else 'yellow',stroke_width=2,stroke_fill='black')
    page.save(OUT/f'audit/{phase}-{arm}-at-{1+start//25}.jpg',quality=92)
