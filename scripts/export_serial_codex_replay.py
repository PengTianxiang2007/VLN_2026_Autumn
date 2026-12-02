"""Export a frozen formally scored live Codex campaign with the paired replay template."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
from statistics import mean
from zipfile import ZipFile, ZIP_DEFLATED

import cv2
from PIL import Image
from fontTools import subset
from fontTools.ttLib import TTFont
from export_serial_paired_media import BASE, baseline_index, baseline_frames, write_sheets
from export_serial_paired_snapshot import add_map

ROOT = Path(__file__).resolve().parents[1]

def load(p):
    return json.loads(p.read_text())

def lines(p):
    return [json.loads(l) for l in p.open() if l.strip()] if p.exists() else []

def xy(p):
    return [round(float(v), 5) for v in p[:2]]

PROMPT_ZH = '''让机器人回到回退点 {target}。

利用先前的观测，确认你当前所处位置符合回退点的定义，并且能够看清当时在该回退点能看到的其他支路。不强求精确复现原来的位置和朝向。在原来位置附近区域即可。

回到该区域后，根据原始导航指令、已经完成的路线段，以及当前观测，判断哪一条支路对应指令的下一部分。你可以转头检查各个入口。确认正确支路后，穿过它的入口，并通过新的第一人称观测确认自己已经进入该支路。

进入支路后，继续控制机器人。从原始导航指令中下一个尚未完成的要求开始继续执行。沿途利用第一人称观测核对地标、转弯和已经走过的路线。持续执行，直到到达指令要求的最终停止位置，并满足指令规定的相对位置、朝向或其他停止条件。

如果在某个回退点环顾后，看不到合适的支路，或证据不足以选择支路，就沿原路回到历史中再上一个保留的回退点。在那里检查其他路线并选择支路。如果后续再次发现走偏，也采用同样的方式回退、重新选路，并继续执行剩余指令。如果已经没有更早的保留回退点，仍无法判断如何继续，则结束本次尝试并说明原因。

使用 observe() 查看前方场景。使用 step("forward")、step("turn_left") 或 step("turn_right") 移动或转向。只有当当前第一人称观测确认机器人已到达原始导航指令要求的最终停止位置时，才调用 step("finish_return")。

本次完整尝试共用 180 个移动步骤的预算。每次前进或转向都计为一步，观察和声明完成不计步。如果用完全部 180 步仍无法确认到达目的地，就结束尝试，并报告最后完成的指令部分以及尚未完成的内容。'''


def build(snapshot, record, media_only=False):
    output=snapshot.parent
    frozen=load(snapshot)
    originals=baseline_index()
    translations=load(record/'translations.json')
    inventory=load(output/'missing_translations.json')
    baseline={}
    for run,name in [('run_20261126_11_scene0036_terminal_rgbfix','baseline25.csv'),('run_20261126_12_scene0208_0240_after_terminalfix','baseline48.csv')]:
        with (ROOT/'experiments/serial_recovery/codex_v001'/run/name).open() as f:
            baseline.update({r['episode_id']:r for r in csv.DictReader(f)})
    messages={}
    for m in inventory['messages']: messages.setdefault(m['episode_id'],[]).append(m)
    cases=[];maps={};pairs=[];jobs=[]
    for rel in frozen['attempts']:
        attempt=ROOT/rel;result=load(attempt/'result.json');start=load(attempt/'start.json')
        eid=result['episode_id'];b=baseline[eid];original=originals[eid];m=result['metrics']
        assert result['phase']=='complete' and result['seed']==2 and int(b['run_seed'])==2
        assert m['reproduction_episode_seed']==int(b['episode_seed'])
        assert start['instruction']==original['instruction']
        obs=lines(attempt/'observations.jsonl');calls=lines(attempt/'recovery/live/calls.jsonl')
        events=lines(attempt/'events.jsonl')
        takeover=next((e for e in events if e['kind']=='takeover_started'),None)
        frames=[]
        for o in obs:
            frames.append(dict(time=o['time'],step=o['step'],file=attempt/o['native_front']['image'],
                position=o['robot_position'],q=o['quaternion_wxyz'],kind='terminal' if o['terminal'] else 'native',
                action=None,call=None,local=bool(takeover and o['time']>takeover['time'])))
        moves=0
        for c in calls:
            if not c.get('rgb'): raise ValueError(f'Missing recovery RGB {eid} {c["sequence"]}')
            moves+=c.get('action') in ('forward','turn_left','turn_right')
            frames.append(dict(time=c['finished_utc'],step=c['result']['live_frame'],file=attempt/'recovery'/c['rgb']['file'],
                position=c['after']['position'],q=c['after']['quaternion_wxyz'],kind='recovery',
                action=c['action'] or c['method'],call=c['sequence'],move=moves,local=True))
        frames.sort(key=lambda r:r['time'])
        native={f['step']:i for i,f in enumerate(frames) if f['kind']!='recovery'}
        call_index={f['call']:i for i,f in enumerate(frames) if f['call'] is not None}
        first_recovery=native[takeover['frame']] if takeover else None
        directory=output/'media'/eid;directory.mkdir(parents=True,exist_ok=True)
        jobs.append((eid,frames,original,directory))
        old=lines(BASE/original['steps']);oldcase=load(BASE/original['detail'])
        duration=(datetime.fromisoformat(oldcase['finished_at'])-datetime.fromisoformat(oldcase['started_at'])).total_seconds()
        review_path=attempt/'review/result.json'
        review=load(review_path) if review_path.exists() else {}
        if not review:
            # A physical terminal can stop a live reviewer before its final result file.
            state=load(attempt/'review/state.json');active=set(state['active_ids'])
            raw=lines(attempt/'candidates.jsonl')
            review=dict(effective_nodes=[n for n in raw if n['id'] in active],deviation_reviews=load(attempt/'review/deviation_reviews.json') if (attempt/'review/deviation_reviews.json').exists() else [])
        nodes=review.get('review_nodes',review['effective_nodes'])
        displayed=[]
        for n in nodes:
            assert n['index'] in native,(eid,n['index'])
            displayed.append([native[n['index']],native.get(n.get('ready_at_frame'),native[n['index']]),0,n['candidate_id'],n.get('terminal_node',False)])
        ev=[];intervals=[]
        for r in review.get('deviation_reviews',[]):
            a=r['answer'];f=r['current_frame'];prev=r['previous_frame']
            visible=max([f,*map(int,r.get('available_images',{}))])
            seq=native.get(visible,native[f]);idx=len(ev)
            ev.append(dict(type='deviation',seq=seq,action=visible,node=r['current_id'],previous=r['previous_id'],
                terminal=r.get('terminal_node',False),initialization=r.get('mode')=='initialization',answer=a,
                fromSeq=native[prev],nodeSeq=native[f],inputFrames=sorted(map(int,r.get('available_images',{}))),
                frameLinks={str(k):v for k,v in native.items()},rollback_target=r.get('rollback_target')))
            if a['verdict']=='deviated':
                following=next((n for n in displayed if n[0]>native[f]),None)
                end=following[0] if following else first_recovery if takeover else len(frames)-1
                intervals.append(dict(fromSeq=native[f],toSeq=end,previous=native[prev],eventIndex=idx,endKind='node' if following else 'takeover' if takeover else 'end'))
        corrections=[];target=None
        if takeover:
            target=next(n for n in displayed if n[3]==takeover['rollback_target'])[0]
            idx=len(ev)
            ev.append(dict(type='takeover',seq=first_recovery,action=takeover['frame'],target=target,
                targetId=takeover['rollback_target'],movements=result['recovery']['movements'],
                stop=result['recovery']['stop_reason'],declared=result['model_declared_success'],
                prompt={'en':(attempt/'recovery/prompt.txt').read_text(),'zh':PROMPT_ZH.format(target=takeover['rollback_target'])}))
            corrections.append(dict(fromSeq=first_recovery,toSeq=len(frames)-1,eventIndex=idx))
            for msg in messages[eid]:
                text=translations['messages'][str(msg['id'])];assert text['en']==msg['en'] and text['zh']
                seq=call_index.get(msg['call'],first_recovery)
                ev.append(dict(type='message',seq=seq,action=frames[seq]['step'],text=text,call=msg['call']))
        jev=[[native[j['frame']],j['answer']['probability_yes'],None] for j in lines(attempt/'jev_calls.jsonl') if j.get('phase')=='complete']
        scene=start['scene']
        if scene not in maps:maps[scene]=add_map(output,scene)
        current=dict(sr=int(m['success']),spl=m['spl'],ne=m['NE'],tl=m['TL'],end=m['fail_reason'],count=len(frames),
            points=[xy(f['position']) for f in frames],local=[i for i,f in enumerate(frames) if f['local']],
            frames=[{k:f.get(k) for k in ('step','kind','action','call','move','time','q')} for f in frames],
            elapsed=result['elapsed_seconds'],review=result['review_seconds'],recovery=result['recovery_seconds'],
            policy=result['policy_seconds'],nativeAction=result['native_action_seconds'],declared=result['model_declared_success'])
        orig=dict(sr=int(float(b['SR'])),spl=float(b['SPL']),ne=float(b['NE']),tl=float(b['TL']),end=b['fail_reason'],
            points=[xy(o['position']) for o in old],elapsed=duration,count=len(old))
        assert len(old)==original['frames']
        c=dict(id=eid,scene=scene,instruction={'en':start['instruction'],'zh':translations['tasks'][eid]},
            reference=[xy(p) for p in m['reference_path']],events=ev,nodes=displayed,jev=jev,
            rollbacks=int(takeover is not None),handoffs=0,current=current,original=orig,
            intervals=intervals,corrections=corrections,target=target,source=rel)
        cases.append(c)
        pairs.append(dict(episode_id=eid,seed=2,episode_seed=b['episode_seed'],
            **{v+'_'+k:c[v][k] for v in ('current','original') for k in ('sr','spl','ne','tl','end','elapsed')},
            takeover=int(bool(takeover)),model_declared_success=int(current['declared']),review_seconds=current['review'],recovery_seconds=current['recovery']))
    cv2.setNumThreads(1)
    def media(job):
        eid,frames,orig,directory=job
        cached=directory/'index.json'
        if cached.exists():return eid,load(cached)
        def current_images():
            for f in frames:
                with Image.open(f['file']) as im:yield im.convert('RGB')
        curr=write_sheets(current_images(),directory,'current')
        base=write_sheets(baseline_frames(BASE/orig['video']),directory,'original')
        assert curr['count']==len(frames) and base['count']==orig['frames'],eid
        data={'current':curr,'original':base};cached.write_text(json.dumps(data))
        print('RGB',eid,curr['count'],base['count'],flush=True)
        return eid,data
    with ThreadPoolExecutor(max_workers=3) as pool:media_index=dict(pool.map(media,jobs))
    for c in cases:
        for v in ('current','original'):c[v].update(media_index[c['id']][v])
    summary={v:{'success':sum(c[v]['sr'] for c in cases),'spl':mean(c[v]['spl'] for c in cases)} for v in ('current','original')}
    summary.update(gains=sum(c['current']['sr']>c['original']['sr'] for c in cases),losses=sum(c['current']['sr']<c['original']['sr'] for c in cases),rollbacks=sum(c['rollbacks'] for c in cases),handoffs=0,rollbackCases=sum(c['rollbacks'] for c in cases))
    data=dict(at=frozen['as_of'],total=frozen['campaign_size'],cases=cases,maps=maps,summary=summary,skips=[])
    text=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    (output/'data.js').write_text('const DATA = '+text+';\n')
    (output/'summary.json').write_text(json.dumps(dict(as_of=frozen['as_of'],scored=len(cases),**summary),indent=2)+'\n')
    with (output/'paired_results.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=pairs[0]);w.writeheader();w.writerows(pairs)
    for src,dst in [('serial_codex_replay.html','index.html'),('serial_codex_replay.js','player.js')]:shutil.copyfile(ROOT/'core'/src,output/dst)
    font=load(ROOT/'core/crossing_visualization_template.json')
    with TTFont(font['font'],fontNumber=0) as f:
        sub=subset.Subsetter();sub.populate(text=''.join(sorted(set(text+(output/'index.html').read_text()+(output/'player.js').read_text()))));sub.subset(f);f.save(output/'replay.ttf')
    (output/'font_license.json').write_text(json.dumps({'license':Path(font['font_license']).read_text()},ensure_ascii=False))
    with ZipFile(output/'paired_results.zip','w',ZIP_DEFLATED) as z:z.write(output/'paired_results.csv','paired_results.csv')
    assets=['data.js','player.js','paired_results.zip','replay.ttf','font_license.json','summary.json']
    assets += [str(p.relative_to(output)) for folder in ('media','maps') for p in sorted((output/folder).rglob('*')) if p.is_file() and p.suffix!='.json']
    with ZipFile(output/'replay_offline.zip','w',ZIP_DEFLATED,compresslevel=1) as z:
        for name in ['index.html',*assets]:z.write(output/name,name)
    assets.append('replay_offline.zip')
    (output/'online_manifest.json').write_text(json.dumps(dict(html='index.html',assets=assets),indent=2)+'\n')
    print(json.dumps(summary),len(assets),'assets',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('snapshot',type=Path);p.add_argument('record',type=Path);a=p.parse_args()
    build(a.snapshot.resolve(),a.record.resolve())
