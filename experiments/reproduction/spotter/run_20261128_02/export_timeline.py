"""Build an offline snapshot from recorded simulator, policy, judge and driver clocks."""
import argparse
import base64
import io
import json
import re
from datetime import datetime
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
RUN = PROJECT / 'outputs/spotter/run_20261128_02'
SPOT = RUN.parent / 'run_20261128_01/Spotter'
BASE = SPOT / 'recovery_explore'
NAMES = {'build_scene_and_reset':'scene','cosmos_request':'cosmos','step':'step',
         '_guard_frames':'render','render':'render','_check_success':'score',
         'harness_advance':'advance','execute_plan':'execute','harness_episode_begin':'begin'}


def rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.is_file() else []


def picture(path):
    if not path or not path.is_file():
        return None
    with Image.open(path) as im:
        im.thumbnail((700, 560))
        stream = io.BytesIO()
        im.convert('RGB').save(stream, format='JPEG', quality=76)
    return 'data:image/jpeg;base64,' + base64.b64encode(stream.getvalue()).decode()


def export(dest, final):
    traces = [r for f in sorted(RUN.glob('timing-*.jsonl')) for r in rows(f)]
    specs = (HERE/'cases.txt').read_text().splitlines()
    data = {s:{} for s in specs}
    cold = {}
    for arm in ('control','pair'):
        rid = 'spotter_20261128_02_'+arm
        folder = BASE / ('runs_'+rid+'_cosmos')
        life = rows(RUN/(rid+'-lifecycle.jsonl'))
        launch = {}
        for r in life:
            stage = r['stage']
            if stage.startswith('launch '):
                launch[stage[7:]] = r['time']
            for port, log in [('48802','policy.log'),('48803','policy.log'),('48302','pair-qwen.log')]:
                if stage == 'ready '+port and log in launch:
                    cold.setdefault(arm,{}).setdefault(log,round(r['time']-launch[log],2))
        key = 'control_success' if arm=='control' else 'treatment_success'
        for result in rows(folder/'results.jsonl'):
            spec = f"{result['task']}:{result['seed']}:{result['episode']}"
            if spec not in data or type(result.get(key)) is not bool:
                continue
            cell = next(folder.glob('lane*/'+result['cell']))
            matches = []
            for f in RUN.glob(rid+'-sim-*/env_service_calls.jsonl'):
                rpc = [x for x in rows(f) if x.get('ok') and x.get('method')]
                if any(x['method']=='harness_episode_begin' and x['kwargs'].get('task')==result['task']
                       and x['kwargs'].get('seed')==result['seed'] and x['kwargs'].get('episode_index')==result['episode'] for x in rpc):
                    matches.append((int(f.parent.name.rsplit('-',1)[1]),rpc))
            generation,rpc = max(matches,key=lambda x:x[0])
            beg=next(x for x in rpc if x['method']=='harness_episode_begin')
            zero=datetime.fromisoformat(beg['ts']).timestamp()
            active=[x for x in rpc if x['method'] not in ('harness_quit','harness_env_meta')]
            stop=max(datetime.fromisoformat(x['ts']).timestamp()+x['elapsed_ms']/1000 for x in active)
            events=[]; images={}
            def add(k,a,b,detail='',extra=None):
                events.append([k,round(a-zero,6),round(b-zero,6),str(detail),extra])
            for t in traces:
                stage=t['stage']; end=t.get('http_end',t['end_unix']); dt=t.get('http_s',t['duration_s'])
                if stage in ('qwen_http','qwen_http_error'):
                    if arm!='pair' or result['cell'] not in (t.get('output') or ''):continue
                    out=Path(t.get('cwd',''))/t['output']; name=out.name
                    k='screen' if t.get('caller')=='screen_window.py' else ('judge' if 'judge' in name else 'qact')
                    details={'tokens_in':(t.get('usage') or {}).get('prompt_tokens'),'tokens_out':(t.get('usage') or {}).get('completion_tokens')}
                    details.update({a:b for a,b in (t.get('server_seconds') or {}).items() if a.endswith('_sum')})
                    if t.get('error'):details['error']=t['error']
                    if out.exists() and k=='screen':
                        answer=json.loads(out.read_text()); details.update(risk=answer.get('risk'),flag=answer.get('flag'))
                    window=re.search(r'_w(\d+)',name)
                    if window:
                        decisions=[entry.get('judge') for entry in result.get('events',[])
                                   if str(entry.get('window'))==window[1]]
                        labels=[v for v in decisions if isinstance(v,str) and re.fullmatch(r'[a-z_]{1,48}',v)]
                        if labels: details['decision']=' / '.join(dict.fromkeys(labels))
                    if t.get('image'):
                        img=Path(t.get('cwd',''))/t['image']
                        if img.is_file() and img.resolve().is_relative_to(cell.resolve()):
                            images.setdefault(name,picture(img))
                    add(k,end-dt,end,name,details);continue
                if stage not in NAMES or end<zero-0.001 or end>stop+0.01:continue
                if stage=='cosmos_request':
                    if not t['request_id'].startswith(f'{rid}-{generation}-'):continue
                elif list((t.get('case') or [])[:3]) != [result['task'],result['seed'],result['episode']]:continue
                add(NAMES[stage],end-dt,end,t.get('request_id',t.get('step','')))
            for t in rows(cell/'async_timing.jsonl'):
                if t.get('kind') in ('wait','hold','iv','adv') and zero<=t['t0']<=t['t1']:
                    add(t['kind'],t['t0'],t['t1'],'w'+str(t.get('w','')))
            if arm=='control':
                for f in sorted((cell/'ctrl').glob('*_primary.png')):
                    m=re.search(r'^c(\d+)_.*_t(\d+)_primary',f.name)
                    if m:
                        win='c'+m[1]
                        if win not in images: images[win]=picture(f)
            windows=sorted((e for e in events if e[0]=='advance'),key=lambda e:e[1])
            for i,e in enumerate(windows):
                if arm=='control': e[3]='c'+str(i)
            if not events:raise ValueError(spec)
            end=max(stop-zero,max(x[2] for x in events))
            add('task',zero,zero+end)
            data[spec][arm]=dict(success=result[key],seconds=round(end,3),events=sorted(events,key=lambda e:e[1]),
                images=images,official=result['ctrl_s' if arm=='control' else 'treat_s'])
    if final and not all('pair' in v for v in data.values()):
        raise ValueError('waiting for five paired scores')
    payload=json.dumps(dict(cases=data,cold=cold),ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open('x') as f:f.write((HERE/'timeline.html.in').read_text().replace('__DATA__',payload))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    parser.add_argument('--final',action='store_true')
    args=parser.parse_args()
    export(args.destination,args.final)
