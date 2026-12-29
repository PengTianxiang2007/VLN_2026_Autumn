"""Local batch runner with owned log. Only starts after the service is ready."""
import json,sys,time,subprocess,urllib.request
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[3]/'outputs/deviation_progress/rxr500'/here.name
if sys.argv[1]=='wait':
    port=json.loads((out/'server.json').read_text())['port']
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(240):
        try:
            with client.open('http://127.0.0.1:'+port+'/health',timeout=3):break
        except OSError:time.sleep(3)
    else:raise RuntimeError('Qwen not ready')
    for task in sys.argv[2:]:
        if task.startswith('after='):
            label,_,step=task.split('=')[1].partition(':')
            path=out/(label+'.log')
            marker='finished '+step+' '
            while not any(l.startswith(marker) for l in path.read_text().splitlines()):
                if not Path('/proc',path.with_suffix('.pid').read_text().strip()).is_dir():raise RuntimeError('previous batch stopped')
                time.sleep(2)
            assert any(l.startswith(marker) and l.endswith('errors 0') for l in path.read_text().splitlines())
            continue
        subprocess.run([sys.executable,'-B','batch.py',task],check=True)
else:
    label=sys.argv[1]
    with (out/(label+'.log')).open('x') as f:
        p=subprocess.Popen([sys.executable,'-Bu','launch.py','wait',*sys.argv[2:]],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
    (out/(label+'.pid')).write_text(str(p.pid))
    print(label,p.pid)
