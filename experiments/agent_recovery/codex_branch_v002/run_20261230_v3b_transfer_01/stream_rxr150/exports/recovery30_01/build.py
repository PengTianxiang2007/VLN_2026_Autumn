from source import *
import sys,shutil,zipfile,math,hashlib
routes=read(DEST/'routes.json')
media=read(DEST/'compact.json')
pairs=read(HERE/'translations.json')
assert {k:v['en'] for k,v in pairs.items()}==read(DEST/'english.json')
zh={k:p['zh'] for k,p in pairs.items()}
assert len(zh)==142 and all(zh.values())
audit=read(DEST/'audit.json')
assert all(t['success']==t['recorded'] and t['error']<1e-5 for r in audit.values() for t in r)
assets=[]
for c in routes:
    i=c['id']
    m=media['cases'][i]
    c['zh']={k:zh[k] for k in c['eng']}
    c['media']=m['index']
    for t,v,s in zip(c['map']['tracks'],c['media'],c['steps']):
        assert len(t)==len(v)==s+1 and 0<=min(v)<=max(v)<m['unique']
    for e in c['events']:
        assert all(0<=q<=e['b'] for q in e['support'])
    assets.extend('blocks/%s-%d.js'%(i,b) for b in range(math.ceil(m['unique']/media['chunk'])))
assert set(assets)=={str(p.relative_to(SITE)) for p in (SITE/'blocks').glob('*.js')}
assert len(routes)==30 and sum(r["outcome"][0]==0 for r in routes)==8
(SITE/'data.js').write_text('window.REPLAY='+json.dumps(dict(chunk=media['chunk'],cases=routes),ensure_ascii=False,separators=(',',':'))+';\n')
assets.append('data.js')
for name in ['index.html','style.css','map.js','app.js']:
    if (HERE/name).exists():
        shutil.copyfile(HERE/name,SITE/name)
        assets.append(name)
print('build',len(assets),len(zh),flush=True)
if '--zip' in sys.argv:
    z=SITE/'StreamVLN_V3B_RxR_30.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as f:
        for a in sorted(assets):f.write(SITE/a,a)
    with zipfile.ZipFile(z) as f:
        assert f.testzip() is None
    print(z.name,z.stat().st_size,hashlib.sha256(z.read_bytes()).hexdigest())

dump(DEST/'publish_assets.json',sorted([a for a in assets if a!='index.html']+([z.name] if '--zip' in sys.argv else [])))
