"""Offline interventions on this RxR cohort, using frozen first-person observations."""
from dataclasses import replace
from pathlib import Path

from core.codex_client import require_ready, save
from core.codex_deviation_review import FrameGapSampler, review_segment, review_terminal
from core.codex_node_dedup import prepare_candidates
from core.codex_serial_config import DEFAULTS
from core.codex_serial_guard import BoundedSession
from scripts.run_rxr10_checkpoint_review import CONFIG, read, review_episode

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT/'experiments/recovery_ablation/rxr30/run_20261127_01'


def uniform_frames(count, end):
    # Identical spacing and five-frame lookahead to the VLNVerse uniform control.
    last = end - 6
    if count == 0:
        return []
    if count > last + 1:
        raise ValueError('Too few available frames to match the retained count')
    if count == 1:
        return [last // 2]
    return [round(i * last / (count - 1)) for i in range(count)]


def judge(arm, eid, manifest, folder, full_dir=None):
    if arm == 'full':
        config=replace(CONFIG, model=manifest["model"], reasoning_effort=manifest["effort"])
        if 'homes' in manifest:
            gpu=manifest['episodes'][eid]['gpu']
            config=replace(config, home=manifest['homes'][str(gpu)], proxy_url=None,
                           timeout_seconds=manifest['review_call_seconds'])
        review_episode(eid, manifest, folder, config)
        return
    d = read(Path(manifest['dataset'])/(eid+'.json'))
    frames = d['frames']
    root = Path(manifest['image_root'])
    end = len(frames)-1
    session = BoundedSession(folder/'codex', CONFIG, policy=dict(DEFAULTS))
    if arm == 'terminal':
        count = min(16,len(frames))
        selected = [round(i*end/max(1,count-1)) for i in range(count)]
        prompt = (REC/'terminal_prompt.txt').read_text().format(instruction=d['instruction_en'],
                     frames=', '.join(f'attachment {i+1}=F{f}' for i,f in enumerate(selected)))
        schema = dict(type='object',required=['verdict','reason'],additionalProperties=False,
                   properties=dict(verdict=dict(type='string',enum=['consistent','deviated']),reason=dict(type='string')))
        def validate(obj):
            if obj.get('verdict') not in ('consistent','deviated') or not obj.get('reason','').strip():
                raise ValueError('Invalid terminal review')
            return obj
        response, answer = session.ask_checked(validate,prompt,[root/frames[f]['path'] for f in selected],schema,
                                      label='terminal_only',metadata=dict(frames=selected,current_frame=end))
        final = dict(episode_id=eid,answer=answer,thread_id=session.thread_id,turn=response['turn'],sampled_frames=selected,
                     alarm_available_frame=end if answer['verdict']=='deviated' else None)
    else:
        full = read(full_dir/'review/result.json')
        count = len([n for n in full['effective_nodes'] if not n.get('terminal_node') and n['id']!='END'])
        ticks = uniform_frames(count, end)
        raw = [dict(id=f'U{i+1:02}',index=t,emittedAt=t+5) for i,t in enumerate(ticks)]
        nodes = prepare_candidates(d,raw)
        for n in nodes:
            n['images']=[v for v in n['images'] if v['label'] in ('F-2','F0','F+2')]
        terminal = dict(id='END',candidate_id=f"C{d['case_number']:02d}:END:F{end}",index=end,ready_at_frame=end,
                   images=[dict(label='F0',frame=end,path=frames[-1]['path'],image_id=frames[-1]['image'])])
        spec = dict(nodes=nodes,terminal_node=terminal,instruction_en=d['instruction_en'],deviation_review='codex_memory_v002')
        save(folder/'schedule.json',dict(retained_count=count,frames=ticks,terminal=end))
        sampler=FrameGapSampler(root,eid,6,live_fronts={f['frame']:dict(image=f['path'],sha256=f['image']) for f in frames})
        active,progress,reviews=[],{},[]
        ack=dict(type='object',required=['ready'],additionalProperties=False,properties=dict(ready=dict(type='boolean',enum=[True])))
        for n in nodes:
            images=[v for v in n['images'] if not v.get('missing')]
            refs='\n'.join(f"Attachment {i+1}: {n['candidate_id']}/{v['label']} at F{v['frame']}" for i,v in enumerate(images))
            session.ask_checked(require_ready,'Record these chronological front-view observations. Acknowledge with ready=true.\n'+refs,
                        [root/v['path'] for v in images],ack,label='observation_'+n['id'],metadata=dict(available_at=n['ready_at_frame']))
            active.append(n)
            review=review_segment(session,active,active,spec['instruction_en'],progress,sampler=sampler)
            reviews.append(review)
            save(folder/'deviation_reviews.json',reviews)
            if review['answer']['verdict']=='deviated':
                alarm=n['ready_at_frame']
                break
        else:
            review=review_terminal(session,spec,root,active,progress,sampler)
            reviews.append(review)
            save(folder/'deviation_reviews.json',reviews)
            alarm=end if review['answer']['verdict']=='deviated' else None
        final=dict(episode_id=eid,thread_id=session.thread_id,turn=review['turn'],answer=review['answer'],alarm_available_frame=alarm)
    save(folder/'outcome.json',final)
