"""Produce the same review as a portable, single HTML and a case-lazy online release."""
from pathlib import Path
import json, base64, zipfile, sys, shutil
HERE=Path(__file__).resolve().parent
DEST=HERE.parents[4]/'outputs/agent_recovery/evo_recovery_v001'/HERE.parent.name/HERE.name
WEB=DEST/'site'
NAME='EvoRecoveryNav_M192_Memory20'
WEB.mkdir(exist_ok=True)
def indexed(path):
    pairs=[x.split(' ',1) for x in path.read_text().splitlines()]
    assert [int(k) for k,_ in pairs]==list(range(1,len(pairs)+1))
    return dict(pairs)
def js(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
dataset=json.loads((DEST/'data.json').read_text())
en=indexed(DEST/'text.txt'); zh=indexed(HERE/'zh.txt')
assert en.keys()==zh.keys() and all(zh.values())
dataset['zh']={t:zh[i] for i,t in en.items()}
lines=(HERE/'guide.tsv').read_text().splitlines()
assert len(lines)==len(dataset['cases'])==20
media={}
for c,line in zip(dataset['cases'],lines):
    k,focus,frames,issue,issue_en,hint,hint_en=line.split('|')
    assert k==c['key'] and int(focus) in [t['end'] for t in c['rows']]
    c.update(focus=int(focus),inspect=list(map(int,frames.split(','))),issue=[issue,issue_en],hint=[hint,hint_en])
    if '--reuse' in sys.argv and (WEB/(k+'.js')).exists():
        line=(WEB/(k+'.js')).read_text().rstrip()
        blobs=json.loads(line.split(',',1)[1][:-2])
        assert len(blobs)==len(c['map']['track'])
        media[k]=blobs
        c['cover']=blobs[int(focus)]
        continue
    blobs=[]
    for t in range(len(c['map']['track'])):
        b=(DEST/'online'/'frames'/k/(str(t)+'.webp')).read_bytes()
        assert b[8:12]==b'WEBP' and len(b)>64
        blobs.append('data:image/webp;base64,'+base64.b64encode(b).decode())
    assert max(c['inspect'])<len(blobs)
    media[k]=blobs
    (WEB/(k+'.js')).write_text('supply('+js(k)+','+js(blobs)+');\n')
    c['cover']=blobs[int(focus)]
base=(HERE/'index.html').read_text()
for name in ('style.css','app.js','map.js','detail.js'):
    assert base.count('@'+name+'@')==1
    base=base.replace('@'+name+'@',(HERE/name).read_text())
base=base.replace('@data@',js(dataset)).replace('@archive@',NAME+'.zip')
assert '@media-bank@' in base
(WEB/'index.html').write_text(base.replace('@media-bank@','null'))
if '--preview' not in sys.argv:
    single=DEST/(NAME+'.html')
    single.write_text(base.replace('@media-bank@',js(media)))
    with zipfile.ZipFile(WEB/(NAME+'.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        z.write(single,single.name)
    if Path('/mnt/data').is_dir():
        shutil.copyfile(single,Path('/mnt/data')/single.name)
    print('single HTML',single.stat().st_size,'archive',(WEB/(NAME+'.zip')).stat().st_size)
print('web', (WEB/'index.html').stat().st_size,'bytes,',sum(map(len,media.values())),'frames')

