"""Offline diagnostic panels for sampled marks. Use no target, reference path or outcome."""
import json, math, sys
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
import habitat_sim as hs

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
MESH=ROOT/'backbone/streamvln/data/scene_datasets/mp3d'
CAPTURES=OUT.with_name('run_20261227_qwen4_gguf_01')/'inputs.json'
SIDE=244
MID=SIDE//2
STEP=0.04
SPAN=8.0

def read(path):
    return json.loads(path.read_bytes())

def local_view(pose, nav):
    # Same coordinates and floor convention as recovery_replay_01/mapdata.py.
    if 'xyz' in pose:
        x,h,z=pose['xyz']
        yaw=-math.pi/2-math.radians(pose['yaw_deg'])
        qx,qy,qz,qw=pose['quaternion_xyzw']
    else:
        x,h,z=pose['position']
        yaw=-math.pi/2-pose['heading_rad']
        qw,qx,qy,qz=pose['rotation_wxyz']
    assert abs(math.cos(yaw)+2*(qx*qz+qy*qw))<1e-4
    assert abs(math.sin(yaw)-(2*(qx*qx+qy*qy)-1))<1e-4
    grid=nav.get_topdown_view(STEP,h,.58)
    x0,_,z0=nav.get_bounds()[0]
    iy,ix=np.indices((SIDE,SIDE))
    right,front=(ix-MID)*(SPAN/SIDE),(MID-iy)*(SPAN/SIDE)
    a,b=math.cos(yaw),math.sin(yaw)
    col=np.floor((x-x0+front*a-right*b)/STEP).astype(int)
    row=np.floor((z-z0+front*b+right*a)/STEP).astype(int)
    inside=(row>=0)&(row<grid.shape[0])&(col>=0)&(col<grid.shape[1])
    n=np.zeros_like(inside)
    n[inside]=grid[row[inside],col[inside]]
    rgb=np.empty((SIDE,SIDE,3),dtype=np.uint8)
    rgb[:]=(29,39,51)
    rgb[n]=(213,226,228)
    mp=Image.fromarray(rgb)
    draw=ImageDraw.Draw(mp)
    for m in (1,2,3):
        r=round(m*SIDE/SPAN)
        draw.ellipse((MID-r,MID-r,MID+r,MID+r),outline=(119,146,159))
    draw.polygon([(MID,MID-12),(MID-6,MID+5),(MID,MID+2),(MID+6,MID+5)],fill=(212,58,27))
    draw.text((4,4),'1m / ring',fill='white',stroke_width=1,stroke_fill='black')
    return mp,bool(n[MID-2:MID+3,MID-2:MID+3].any())

def make(name):
    out=OUT/'audit'
    samples=read(out/(name+'.json'))
    src={r['group']+'_'+r['key']:ROOT/r['capture'] for r in read(CAPTURES)}
    pool={}
    height=SIDE+19
    for base in range(0,len(samples),5):
        block=samples[base:base+5]
        sheet=Image.new('RGB',(4*SIDE,height*len(block)),(18,21,26))
        draw=ImageDraw.Draw(sheet)
        for j,r in enumerate(block):
            pick=r['forks'][0]['at']
            i=r['views'].index(pick)
            tag=r['tag']
            path=src[tag]
            parent=path.parent if path.name=='policy_front' else path
            ep=read(parent/'episode.json')
            scene=ep.get('scene_id') or ep['scene']
            if scene not in pool:
                nav=hs.PathFinder()
                assert nav.load_nav_mesh(str(MESH/scene/(scene+'.navmesh')))
                pool[scene]=nav
            trace=(parent/'trace.jsonl').read_text().splitlines()
            row=json.loads(trace[pick])
            assert row['step']==pick
            geo,valid=local_view(row['pose'],pool[scene])
            y=j*height
            draw.text((3,y+2),f"{base+j+1}  {tag}   at={pick}   {scene}    "+('' if valid else 'check floor height'),fill='white')
            sheet.paste(geo,(SIDE*3,y+18))
            for k,b in enumerate((i-1,i,i+1)):
                if not 0<=b<len(r['views']):continue
                f=r['views'][b]
                with Image.open(path/f'{f:04d}.png') as img:
                    img.thumbnail((SIDE,SIDE),Image.Resampling.LANCZOS)
                    sheet.paste(img,(k*SIDE,y+18))
                draw.text((k*SIDE+5,y+21),('AT ' if k==1 else '')+str(f),fill='yellow' if k==1 else 'white',stroke_width=1,stroke_fill='black')
        sheet.save(out/(name+'_map-'+str(1+base//5)+'.jpg'),quality=93)
    print(len(samples),'positions,',len(pool),'scenes')
if __name__=='__main__':make(sys.argv[1])
