"""Consume the runner's completion artifact, build and publish this run's replay."""
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

here=Path(__file__).resolve().parent
root=here.parents[3]
out=root/'outputs/spotter/run_20261128_03'
ready=out/'long2/spotter_20261128_03_pair2_long2-lifecycle.jsonl'
release='spotter_robocasa_full2_rgb_20261128_01'
html=out/'exports'/release/'index.html'
status=out/'delivery.json'
def save(phase,**kwargs):
    temp=status.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(phase=phase,utc=datetime.now(timezone.utc).isoformat(),**kwargs),indent=2))
    temp.replace(status)
def finish():
    # The only dependency is the producer's scored-result artifact. No GPU polling.
    save('queued',depends_on=str(ready.relative_to(root)))
    for _ in range(2880):
        if ready.exists() and 'scored all requested episodes' in ready.read_text():break
        failure=out/'long2-supervisor.log'
        if failure.exists() and 'RuntimeError:' in failure.read_text():raise RuntimeError('Producer reported an error; see long2-supervisor.log')
        time.sleep(30)
    else:raise RuntimeError('Completion artifact did not arrive within 24 hours')
    save('exporting')
    sim='/tmp/spotter-3112-20261128-01-sim/bin/python'
    subprocess.run([sim,here/'export_replay.py','--cases','long2','long2','--release',release],cwd=root,check=True)
    # Sanity check exactly this export: videos and measured intervals used by the UI.
    body=html.read_text()
    data=json.loads(body.split('const data=',1)[1].split(', $=id=>',1)[0])
    assert len(data)==2 and all(c['status']=='scored' and c['frames'] and c['lanes'][3] for c in data)
    for c in data:
        folder=html.parent/c['root']
        assert (folder/'episode.mp4').stat().st_size>0
        for _,name,_ in c['frames']:assert (folder/name).is_file()
        for lane in c['lanes']:
            assert all(0<=e[0]<=e[1]<=c['duration'] for e in lane)
    program=body.split('<script>',1)[1].split('</script>',1)[0]
    subprocess.run(['node','--check'],input=program,text=True,check=True)
    save('publishing')
    online=root/'outputs/visualization_publishing'/release
    subprocess.run([sys.executable,'-B',root/'scripts/prepare_online_visualization.py','--html',html,'--destination',online],check=True)
    manifest=json.loads((online/'online_manifest.json').read_text())
    assets=list(manifest['assets'])
    for path in sorted(html.parent.glob('e*/*')):
        if path.suffix not in {'.png','.jpg','.jpeg','.mp4'}:continue
        rel=path.relative_to(html.parent)
        (online/rel).parent.mkdir(parents=True,exist_ok=True)
        os.link(path,online/rel)
        assets.append(str(rel))
    args=[sys.executable,'-B',root/'scripts/publish_visualization.py','--html',online/manifest['html'],'--name',release]
    for asset in assets:args.extend(['--asset',asset])
    published=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,check=True)
    print(published.stdout,flush=True)
    record=next(line.partition('Publication record: ')[2] for line in published.stdout.splitlines() if 'Publication record: ' in line)
    rec=json.loads(Path(record).read_text())
    assert rec['phase']=='published' and rec['remote_sha256_verified']
    url=next(line for line in published.stdout.splitlines() if line.startswith('http'))
    summary=[dict(case=c['key'],success=c['success'],baseline=c['ctrl'],seconds=c['duration'],rgb=len(c['frames']),
                  screen_http=len(c['lanes'][3]),judge_repair_http=len(c['lanes'][4]),interventions=c['iv']) for c in data]
    now=datetime.now(timezone.utc).isoformat()
    current=sum(c['success'] for c in data);base=sum(c['ctrl'] for c in data)
    line=f'完成两例。Spotter SR {current}/2（{current*50}%），原版 SR {base}/2（{base*50}%）；RoboCasa 不定义 SPL。'
    with (here/'README.md').open('a') as stream:
        print(f'\n{now} {line} [RGB 闭环回放]({url})。源文件 `{html.relative_to(root)}`，SHA256 `{hashlib.sha256(html.read_bytes()).hexdigest()}`；发布记录 `{record}`。远端哈希与公网检查通过。逐条摘要见 `outputs/spotter/run_20261128_03/delivery.json`。',file=stream)
    for file in ('docs/STATUS.md','experiments/README.md'):
        with (root/file).open('a') as stream:print(f'\nSpotter 两例闭环，{line} [回放]({url})',file=stream)
    save('published',url=url,record=record,episodes=summary)
if __name__=='__main__':
    try:finish()
    except Exception as exc:
        save('failed',error=str(exc))
        with (here/'README.md').open('a') as stream:print(f'\n后台交付失败，原因见 outputs/spotter/run_20261128_03/delivery.json 和 delivery.log。',file=stream)
        raise
