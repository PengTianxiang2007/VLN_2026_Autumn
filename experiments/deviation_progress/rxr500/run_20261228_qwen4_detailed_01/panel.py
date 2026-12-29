"""Post-hoc evidence panels. No scoring labels, instructions, or target locations."""
import math,sys,random,json,textwrap,os
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from stats import HERE,OUT,source,ROOT,load,dump,split,AJ
sys.path.insert(0,str(AJ))
import audit_map as geo
import habitat_sim as hs
S=geo.SIDE
fonts=Path(os.environ.get('PANEL_FONTS','/tmp/v106ui/fonts'))
compact=os.environ.get('PANEL_SMALL')=='1'
font=ImageFont.truetype(str(fonts/'OpenSans-Regular.ttf'),16 if compact else 13)
zh=ImageFont.truetype(str(fonts/'sc.otf'),16)
fontb=ImageFont.truetype(str(fonts/'OpenSans-Bold.ttf'),16 if compact else 14)
dest=OUT/'audit'
dest.mkdir(exist_ok=True)
@lru_cache(12)
def scene_nav(scene):
    nav=hs.PathFinder()
    assert nav.load_nav_mesh(str(geo.MESH/scene/(scene+'.navmesh')))
    return nav
@lru_cache(16)
def trace(tag):
    p=ROOT/source[tag]['capture']
    parent=p.parent if p.name=='policy_front' else p
    ep=load(parent/'episode.json')
    rows=[json.loads(x)['pose'] for x in (parent/'trace.jsonl').read_text().splitlines()]
    return p,ep.get('scene_id') or ep['scene'],rows
def point(pose):
    return pose.get('position') or pose['xyz']
def geometry(tag,at,stop):
    _,scene,poses=trace(tag)
    p=poses[at]
    yaw=-math.pi/2-(math.radians(p['yaw_deg']) if 'xyz' in p else p['heading_rad'])
    m,valid=geo.local_view(p,scene_nav(scene))
    a,b=math.cos(yaw),math.sin(yaw)
    x,y,z=point(p)
    def project(p1):
        q=point(p1)
        dx,dz=q[0]-x,q[2]-z
        return (int(S/2+(-b*dx+a*dz)*S/geo.SPAN),int(S/2-(a*dx+b*dz)*S/geo.SPAN))
    pts=[project(i) for i in poses[at:stop+1]]
    g=ImageDraw.Draw(m)
    if len(pts)>1:
        g.line(pts,fill=(26,115,205),width=3)
        u,v=pts[-1];g.ellipse((u-3,v-3,u+3,v+3),fill=(18,58,222))
    return m,valid,math.dist(point(p),point(poses[stop]))
def image_at(folder,f):
    with Image.open(folder/f'{f:04d}.png') as im:
        rgb=im.convert('RGB')
    rgb.thumbnail((S,S),Image.Resampling.LANCZOS if hasattr(Image,'Resampling') else Image.LANCZOS)
    return rgb
def show(name,items,num=5):
    dump(dest/(name+'.json'),items)
    for first in range(0,len(items),num):
        group=items[first:first+num]
        ht=S+50;cols=5
        canvas=Image.new('RGB',(S*cols,len(group)*ht),(18,28,37))
        g=ImageDraw.Draw(canvas)
        for j,f in enumerate(group):
            at=f['at'];via=f['via'];v=f['views'];i=v.index(at)
            folder=trace(f['tag'])[0]
            last=via or f['end']
            arr=[v[max(i-2,0)],at,v[min(i+2,len(v)-1)],last]
            if i==0:arr=[at,v[min(1,len(v)-1)],v[min(3,len(v)-1)],last]
            if i==len(v)-1 and not via:arr=[v[max(0,i-4)],v[max(0,i-2)],v[max(0,i-1)],at]
            if via and via>f['end']:
                later=f['via_views'];arr=[v[max(i-1,0)],at,later[max(0,later.index(via)-1)],via]
            top=ht*j
            geo_im,valid,distance=geometry(f['tag'],at,last)
            line=f"{first+j+1:02d}   at F{at}    choice {f['choice']}    via {via or '-'}   motion to F{last} = {distance:.2f} m    "+('' if valid else 'CHECK LAYER')
            g.text((5,top+1),line,font=fontb,fill='#e3edff')
            txt='     '.join(f'{k+1}. {e}' for k,e in enumerate(f['exits']))
            g.text((6,top+20),txt,font=font if txt.isascii() else zh,fill='#ffdc8d')
            for k,idx in enumerate(arr):
                im=image_at(folder,idx)
                xx=S*k;yy=top+43
                canvas.paste(im,(xx+(S-im.width)//2,yy+(S-im.height)//2))
                color='#ffcc64' if idx==at else '#80e1ff' if idx==via and via else '#ffffff'
                if idx==at or idx==via and via:g.rectangle((xx,yy,xx+S-1,yy+S-1),outline=color,width=2)
                g.text((xx+6,yy+4),str(idx),font=fontb,fill=color,stroke_width=2,stroke_fill='#121c25')
            canvas.paste(geo_im,(S*4,top+43))
        sheet=dest/(name+'-'+str(1+first//num)+'.jpg')
        if compact:canvas.thumbnail((900,10000),Image.Resampling.LANCZOS if hasattr(Image,"Resampling") else Image.LANCZOS)
        canvas.save(sheet,quality=90)
        print(sheet.name,flush=True)
def sample(phase,v,limit,seed,panel,mode='all'):
    group=load(OUT/phase/(v+'.json'))
    records=[f for k in sorted(group) if k in split[panel] for f in group[k]['records'] if mode=='all' or (mode=='choice')==bool(f['choice'])]
    return random.Random(seed).sample(records,min(len(records),limit))
if __name__=='__main__':
    name,panel,n,seed,mode,*targets=sys.argv[1:]
    items=[]
    for pair in targets:
        phase,v=pair.split('/')
        for f in sample(phase,v,int(n),int(seed),panel,mode):items.append(dict(f,origin=pair))
    random.Random(int(seed)+17).shuffle(items)
    show(name,items)
