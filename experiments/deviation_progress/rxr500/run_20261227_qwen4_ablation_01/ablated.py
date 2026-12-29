"""Generate only the retained memory fields. The two arms share no model answers."""
import base64
import json

import replay
from core.evo_recovery.m192_memory import latest_fork
from core.evo_recovery import simple, structured, route_review_interval as interval, route_review_stop as stop

ARMS=('no_progress','no_spatiotemporal')

def first_prompt(arm):
    # Preserve the locked initial prompt except for the absent module's instructions.
    lines=structured.SYSTEM.splitlines()
    if arm=='no_progress':
        lines=[s for s in lines if not s.startswith(('On the first review','proof is cumulative'))]
        return '\n'.join(lines).replace('state the observed progress or concrete mismatch with the current goal',
                      'state the observed motion or concrete mismatch with the instruction')
    assert arm=='no_spatiotemporal'
    return '\n'.join(s for s in lines if not s.startswith(('Look specifically','Prior notes can be wrong')))

def follow_prompt(arm):
    source=interval.SEGMENT
    if arm=='no_progress':
        source=source.split('proof holds')[0].rstrip()
        return source.replace(' the completed\npart at the start of this segment,','').replace(
                              'Using the prior progress and the actual changes','Using the actual changes')
    assert arm=='no_spatiotemporal'
    return source[:source.index('Record one observable')]+source[source.index('proof holds'):]

def prompts(arm,kind,data):
    if kind=='stage':
        return interval.STAGE,None
    if kind=='approach':
        if arm=='no_progress':
            system=stop.SYSTEM.replace('goal is a short verbatim quote of the last requirement, cue','cue')
            return system,structured.obj(cue=structured.TEXT,assessment=stop.SCHEMA['properties']['assessment'])
        system=stop.SYSTEM.replace(', cue is one\nvisible fact about the intervening space.', '.')
        return system,structured.obj(goal=structured.TEXT,assessment=stop.SCHEMA['properties']['assessment'])
    if kind=='initial':
        system=first_prompt(arm)
        fields=structured.SCHEMA['properties']
    else:
        assert kind=='segment'
        system=follow_prompt(arm)
        fields=interval.followup_schema(len(data.get('goals',())))['properties']
    keep={'verdict','fact','evidence','forks'} if arm=='no_progress' else {'verdict','cuts','proof'}
    schema=structured.obj(**{k:v for k,v in fields.items() if k in keep})
    assert schema['additionalProperties'] is False
    return system,schema

def add_progress(progress,answer,frames,instruction):
    if 'cuts' in answer:
        progress['goals']=structured.split_goals(instruction,answer['cuts'])
    previous=progress.get('proof',[])
    proof=[]
    for i,frame in enumerate(answer['proof']):
        if i>=len(progress['goals']):break
        if (proof and frame<proof[-1]) or (frame not in frames and previous[i:i+1]!=[frame]):
            proof=previous
            break
        proof.append(frame)
    progress['proof']=proof
    progress['current']=len(proof)+1 if len(proof)<len(progress['goals']) else None

def add_spatiotemporal(memory,answer,frames,actions):
    # Same junction validity conditions and frame-grounding rule as structured.update.
    forks=[]
    for f in answer['forks']:
        at,via,choice=f['at'],f['via'],f['choice']
        if at not in frames or len({x.strip() for x in f['exits'] if x.strip()})<2:continue
        if not (1<=choice<=len(f['exits']) and via in frames and via>at and 1 in actions[at:via]):
            f=dict(f,choice=0,via=0)
        forks.append(f)
    valid=answer['evidence'] in frames
    memory['spatiotemporal'].append(dict(fact=answer['fact'] if valid else '',
                                         evidence=answer['evidence'] if valid else None, forks=forks))
    return valid

def supervise(arm,instruction,actions,ask,clock):
    assert arm in ARMS
    progress_on=arm=='no_spatiotemporal'
    memory={'progress':{}} if progress_on else {'spatiotemporal':[]}
    previous_off=False
    first=None
    early=False
    checks=0
    for start,end,terminal in clock(actions):
        segment=''.join('SFLR'[a] for a in actions[start:end])
        if checks and terminal:
            stage=ask('stage',simple.route_views(actions[:end],end),'Navigation instruction: '+instruction)
            if stage=='A':
                frames,question=stop.approach(instruction,actions[:end])
                answer=ask('approach',frames,question)
                verdict=stop.VERDICTS[answer['assessment']]
            else:
                verdict={'B':'ok','C':'off','D':'off'}[stage]
        else:
            data=dict(instruction=instruction,start=start,end=end)
            if not checks:
                data.update(proposed_stop=terminal,executed=segment)
                if progress_on:
                    data['words']=' '.join(f'{i}:{w}' for i,w in enumerate(instruction.split(),1))
                frames=simple.route_views(actions[:end],end)
                kind='initial'
            else:
                data['executed']=segment
                if progress_on:
                    data.update(goals=memory['progress']['goals'],prior=dict(proof=memory['progress']['proof']))
                else:
                    data['prior']=dict(last_fact=memory['spatiotemporal'][-1]['fact'],
                                       latest_fork=latest_fork(memory))
                frames=sorted({start+round((end-start)*i/7) for i in range(8)})
                kind='segment'
            answer=ask(kind,frames,data)
            verdict=answer['verdict'] if not checks else {'ON_ROUTE':'ok','OFF_ROUTE':'off'}[answer['verdict']]
            if progress_on:
                add_progress(memory['progress'],answer,frames,instruction)
            elif not add_spatiotemporal(memory,answer,frames,actions[:end]):
                verdict='unclear'
        # This single bit implements the same two-consecutive-verdict alarm rule.
        # It is never part of any prompt or part of the memory being evaluated.
        off=verdict=='off'
        alarm=off and (terminal or previous_off)
        if alarm and first is None:first=dict(start=start,end=end,stop=terminal)
        early |= alarm and not terminal
        previous_off=off
        checks+=1
    return dict(memory=memory,first=first,early=early,checks=checks)

class AblationCase(replay.Case):
    """Use the existing atomic per-case lock and call journal with a reduced state."""
    def advance(self):
        index=0
        def ask(kind,frames,data):
            nonlocal index
            spec=dict(kind=kind,frames=frames,data=data)
            if index==len(self.records):
                raise replay.Need(spec)
            rec=self.records[index]
            assert rec['input']==spec and rec['arm']==self.arm
            index+=1
            return rec['answer']
        c=self.c
        try:
            outcome=supervise(self.arm,c['instruction'],c['actions'],ask,replay.fixed10)
        except replay.Need as pause:
            self.pending=pause.spec
            return False
        assert index==len(self.records) and outcome['checks']==c['fixed10']
        result=dict(arm=self.arm,clock='fixed10',group=c['group'],key=c['key'],expert=c['expert'],
                    sha=c['sha'],version='M192-ablation',model=replay.MODEL.name,seed=2,calls=index,
                    finished=replay.utc(),technical_retries=len(list(self.folder.glob('error-*.json'))),**outcome)
        replay.save(self.folder/'result.json',result)
        self.lock.close()
        return True

    def request(self):
        rec=self.pending
        data=rec['data']
        system,schema=prompts(self.arm,rec['kind'],data)
        text=data if isinstance(data,str) else json.dumps(data,ensure_ascii=False)
        content=[dict(type='text',text=text)]
        assert 1<=len(rec['frames'])<=8
        for i in rec['frames']:
            image=(replay.ROOT/self.c['capture']/f'{i:04d}.png').read_bytes()
            uri='data:image/png;base64,'+base64.b64encode(image).decode()
            content.extend([dict(type='text',text=f'Frame {i}'),dict(type='image_url',image_url=dict(url=uri))])
        return [dict(role='system',content=system),dict(role='user',content=content)],schema

    def commit(self,answer,info):
        # Both the constrained decoder and the validator operate on the reduced schema.
        super().commit(answer,dict(info,arm=self.arm))
