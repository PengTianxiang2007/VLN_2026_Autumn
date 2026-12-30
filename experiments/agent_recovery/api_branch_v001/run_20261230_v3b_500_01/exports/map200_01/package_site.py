"""Bundle the map viewer with local, individually loadable, camera-free route records."""
from source import *
from zipfile import ZipFile, ZIP_DEFLATED
import shutil,re
ZIP='V3B_Map200.zip'

def bundle():
    audit=read(DEST/'audit.json')
    catalog=[];entries=[]
    (SITE/'cases').mkdir(exist_ok=True,parents=True)
    for r in select():
        uid=r['uid']
        assert re.fullmatch(r'[as][or]-\d+',uid)
        data=read(DEST/'routes'/(uid+'.json'))
        assert data['uid']==uid and data['steps']==[a['steps'] for a in audit[uid]['scores']]
        assert data['outcome']==[int(r['success']),int(r['before'])]
        item={k:data[k] for k in ('uid','id','scene','outcome')}
        item.update(methods=[e['kind'] for e in data['events']],releases=len(data['releases']))
        catalog.append(item)
        name='cases/'+uid+'.js'
        (SITE/name).write_text('window.putRoute('+json.dumps(data,separators=(',',':'),allow_nan=False)+');\n')
        entries.append(name)
    catalog.sort(key=lambda c:(c['uid']!='so-655',not c['methods'],int(c['id']),c['uid']))
    (SITE/'catalog.js').write_text('const catalog='+json.dumps(catalog,separators=(',',':'))+';\n')
    entries+=['catalog.js','style.css','map.js','app.js']
    for f in ['index.html','style.css','map.js','app.js']:shutil.copyfile(HERE/f,SITE/f)
    with ZipFile(SITE/ZIP,'w',compression=ZIP_DEFLATED,compresslevel=7) as z:
        for name in ['index.html']+entries:z.write(SITE/name,name)
    dump(DEST/'publish_assets.json',entries+[ZIP])
    print('episodes',len(catalog),'assets',len(entries)+1,'ZIP', (SITE/ZIP).stat().st_size)
if __name__=='__main__':bundle()
