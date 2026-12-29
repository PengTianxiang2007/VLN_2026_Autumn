"""Pack the exact recorded front views as seekable, on-demand WebP blocks. No scene rendering."""
from source import *
import base64,hashlib,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

BLOCK=12
PIN=HERE.parents[2]/'run_20261218_m192_01/memory_web/encode.c'
LIBS=Path(sys.prefix)/'lib/python3.9/site-packages/pillow.libs'
BIN=DEST/'encode'
cache=DEST/'cache'
directory=SITE/'frames'
for folder in [cache,directory]:
    folder.mkdir(parents=True,exist_ok=True)
subprocess.run(['gcc','-O2',str(PIN),'-lpng',str(next(LIBS.glob('libwebp-*.so.*'))),
                '-Wl,-rpath,'+str(LIBS),'-o',str(BIN)],check=True)
env=dict(os.environ,LD_LIBRARY_PATH=str(LIBS)+':'+os.environ.get('LD_LIBRARY_PATH',''))
def one_case(row):
    key=row['episode']
    images={}
    todo=[]
    tracks=[]
    for d in pair(key):
        index=[]
        for e in events(d):
            if e['kind']!='observation':continue
            assert e['frame']==len(index)
            src=d/e['observation_ref']
            png=src.read_bytes()
            assert int.from_bytes(png[16:20],'big')==640 and int.from_bytes(png[20:24],'big')==480
            h=hashlib.sha256(png).digest()
            if h not in images:
                images[h]=len(images)
                out=cache/f'{key}-{images[h]}.webp'
                if not out.exists() or out.stat().st_size<100:
                    todo.append(f"{src}\t{out}\n")
            index.append(images[h])
        assert len(index)==read(d/'result.json')['steps']+1
        tracks.append(index)
    diverged=int(row['prefix_end'])+1
    assert tracks[0][:diverged]==tracks[1][:diverged]
    if todo:
        logs=subprocess.run([str(BIN)],input=''.join(todo),text=True,capture_output=True,env=env,check=True).stdout
        rows=logs.splitlines()
        assert len(rows)==len(todo) and all(x.startswith('640 480 ') for x in rows)
    n=len(images)
    size=0
    for start in range(0,n,BLOCK):
        name=f'{key}-{start//BLOCK}'
        strings=[]
        for i in range(start,min(n,start+BLOCK)):
            b=(cache/f'{key}-{i}.webp').read_bytes()
            assert b[:4]==b'RIFF' and b[8:12]==b'WEBP' and len(b)==int.from_bytes(b[4:8],'little')+8
            strings.append(base64.b64encode(b).decode('ascii'))
        part=directory/(name+'.js')
        part.write_text('framePack("'+name+'",'+json.dumps(strings,separators=(',',':'))+');')
        size+=part.stat().st_size
    print('media',key,[len(t) for t in tracks],n,size,flush=True)
    return key,dict(index=tracks,unique=n,bytes=size)

with ThreadPoolExecutor(4) as pool:
    result=dict(pool.map(one_case,select()))
dump(DEST/'media.json',dict(chunk=BLOCK,cases=result))
print('complete',len(result),'case files',len(list(directory.glob('*.js'))),'MiB',sum(q['bytes'] for q in result.values())/2**20,flush=True)
