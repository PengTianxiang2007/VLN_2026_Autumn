"""Build a self-contained atlas from the frozen RxR checkpoint catalog and native navmesh."""
import base64
import hashlib
import io
import json
from pathlib import Path
import re

import habitat_sim
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/'AGENTS.md').exists())
RUN = ROOT/'outputs'/HERE.parents[1].relative_to(ROOT/'experiments')
DEST = RUN/'exports'/HERE.name
RESOURCE = Path('/mnt/nas/gezuhao/shared_dataset/Resource_Peng/assets/StreamVLN/mp3d')
NAMES = [
    ('浴室门前三岔廊', 'Bathroom junction'),
    ('双卧室门前', 'Paired bedroom doors'),
    ('视力表横廊', 'Eye-chart passage'),
    ('厨房岛台端头', 'Kitchen island end'),
    ('抽象画短廊', 'Abstract-print hall'),
    ('衣帽间入口', 'Dressing-room entrance'),
    ('双盆浴室与淋浴口', 'Double-basin bathroom'),
    ('挂钟会客室', 'Clock sitting room'),
]


def uri(image, fmt, **options):
    buf = io.BytesIO()
    image.save(buf, format=fmt, **options)
    return 'data:image/'+fmt.lower()+';base64,'+base64.b64encode(buf.getvalue()).decode()


def floorplan(scene, height):
    mesh = RESOURCE/scene/(scene+'.navmesh')
    pf = habitat_sim.PathFinder()
    if not pf.load_nav_mesh(str(mesh)):
        raise ValueError(mesh)
    resolution = .025
    low, _ = pf.get_bounds()
    grid = pf.get_topdown_view(resolution, float(height))
    ys, xs = np.nonzero(grid)
    left, top, right, bottom = int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1)
    mask = Image.fromarray(grid[top:bottom,left:right].astype('uint8')*255)
    edge = mask.filter(ImageFilter.MinFilter(3))
    tile = Image.new('RGBA',mask.size,(0,0,0,0))
    tile.paste((108,136,128,255),(0,0,*mask.size),mask)
    tile.paste((209,225,214,255),(0,0,*mask.size),edge)
    return dict(image=uri(tile,'PNG'), x=float(low[0]+left*resolution), z=float(low[2]+top*resolution),
                width=mask.width*resolution, height=mask.height*resolution, resolution=resolution)


def build():
    index = (RUN/'catalog/index.json').read_bytes()
    if hashlib.sha256(index).hexdigest() != 'e62728d6c77ed7b8f8a8f526e1c9204af297f8d4be139205dbacdaf82406b530':
        raise ValueError('The bilingual captions refer to the frozen catalog')
    catalog = json.loads(index)
    stats = json.loads((RUN/'status.json').read_bytes())
    texts = re.split(r'\[P(\d+)\]\n',(HERE/'english.txt').read_text().strip())[1:]
    english = {int(k):v.strip().split('\n\n') for k,v in zip(texts[::2],texts[1::2])}
    nodes, media = [], {}
    for k,point in sorted(catalog['checkpoints'].items(), key=lambda p:int(p[0])):
        names, notes = (section.splitlines() for section in english[int(k)])
        assert len(names) == 1+len(point['branches']) and len(notes) == len(point['observations'])
        branches = list(zip(point['branches'],names[1:]))
        observations = []
        for o,note in zip(point['observations'], notes):
            imgs = []
            for f in o['images']:
                path = RUN/f['path']
                raw = path.read_bytes()
                key = hashlib.sha256(raw).hexdigest()
                if key not in media:
                    with Image.open(io.BytesIO(raw)) as im:
                        media[key] = uri(im.convert('RGB'),'WEBP',quality=88,method=4)
                qx,qy,qz,qw = f['view_quaternion_xyzw']
                direction = [-2*(qx*qz+qw*qy), -(1-2*(qx*qx+qy*qy))]
                imgs.append(dict(view=f['view'], media=key, direction=direction))
            assert o['kind']=='junction' and len(imgs)==1 and len(set(o['visible_branches']))>=2
            observations.append(dict(branch=o['incoming_branch'], visible=o['visible_branches'], step=o['action_index'],
                                     xyz=o['pose']['xyz'], note=[o['note'],note], images=imgs))
        # Use a measured floor position, minimizing its summed horizontal distance to all shots.
        positions=np.asarray([o['xyz'][::2] for o in observations])
        distances=np.linalg.norm(positions[:,None]-positions[None,:], axis=2)
        center=observations[int(distances.sum(axis=1).argmin())]
        nodes.append(dict(id='P'+k.zfill(2), name=NAMES[int(k)-1], landmark=[point['landmark'], names[0]],
                          xyz=center['xyz'], branches=branches, groups=observations))
    trajectory = []
    for row in map(json.loads,(RUN/'trajectory.jsonl').read_text().splitlines()):
        if not trajectory:
            trajectory.append(row['before']['xyz'][::2])
        pos = row['after']['xyz'][::2]
        if pos != trajectory[-1]:
            trajectory.append(pos)
    assert len(nodes)==stats['checkpoints'] and sum(len(g['images']) for n in nodes for g in n['groups'])==stats['images']
    floor = floorplan(catalog['scene'],np.median([n['xyz'][1] for n in nodes]))
    for n in nodes:
        x,_,z=n['xyz']
        assert floor['x'] <= x < floor['x']+floor['width'] and floor['z'] <= z < floor['z']+floor['height']
    data = dict(scene=catalog['scene'],moves=stats['movements'], nodes=nodes, floor=floor,
                trace=trajectory, media=media)
    page = (HERE/'atlas.html').read_text().replace('/*__CATALOG__*/',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
    DEST.mkdir(parents=True,exist_ok=False)
    (DEST/'index.html').write_text(page)
    print(DEST/'index.html', len(nodes), stats['images'], len(media),'distinct images')


if __name__=='__main__':
    build()
