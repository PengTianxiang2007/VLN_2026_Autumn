"""No progress or spatiotemporal state. Keep the same camera windows and alarm logic."""
import base64,json
import replay
from ablated import first_prompt,follow_prompt
from core.evo_recovery import simple,structured,route_review_interval as interval,route_review_stop as stop

INITIAL='\n'.join(x for x in first_prompt('no_progress').splitlines()
                  if not x.startswith(('Look specifically','Prior notes can be wrong')))
INITIAL=INITIAL.replace(' Use only supplied frame IDs for new evidence.','')
SEGMENT=follow_prompt('no_progress').split('Record one observable')[0].rstrip().replace(' Prior claims can be wrong.','')
APPROACH=stop.SYSTEM.split('Return JSON:')[0]+'Return JSON: assessment is '+stop.SYSTEM.split('assessment is ',1)[1]
PROMPTS=dict(
    initial=(INITIAL,structured.obj(verdict=structured.SCHEMA['properties']['verdict'])),
    segment=(SEGMENT,structured.obj(verdict=dict(type='string',enum=['ON_ROUTE','OFF_ROUTE']))),
    stage=(interval.STAGE,None),
    approach=(APPROACH,structured.obj(assessment=stop.SCHEMA['properties']['assessment'])))
def supervise(instruction,actions,ask):
    checks=0
    previous_off=False
    first=None
    early=False
    for start,end,terminal in replay.fixed10(actions):
        if checks and terminal:
            stage=ask('stage',simple.route_views(actions[:end],end),'Navigation instruction: '+instruction)
            if stage=='A':
                frames,question=stop.approach(instruction,actions[:end])
                verdict=stop.VERDICTS[ask('approach',frames,question)['assessment']]
            else:
                verdict={'B':'ok','C':'off','D':'off'}[stage]
        else:
            data=dict(instruction=instruction,start=start,end=end)
            if not checks:data['proposed_stop']=terminal
            data['executed']=''.join('SFLR'[a] for a in actions[start:end])
            if not checks:
                verdict=ask('initial',simple.route_views(actions[:end],end),data)['verdict']
            else:
                frames=sorted({start+round((end-start)*i/7) for i in range(8)})
                v=ask('segment',frames,data)['verdict']
                verdict={'ON_ROUTE':'ok','OFF_ROUTE':'off'}[v]
        off=verdict=='off'
        # The preceding verdict drives the two-strike alert only. Never send it to Q4.
        alarm=off and (terminal or previous_off)
        if alarm and first is None:first=dict(start=start,end=end,stop=terminal)
        early |= alarm and not terminal
        previous_off=off
        checks+=1
    return dict(first=first,early=early,checks=checks)

class NoMemoryCase(replay.Case):
    def advance(self):
        index=0
        def ask(kind,frames,data):
            nonlocal index
            spec=dict(kind=kind,frames=frames,data=data)
            if index==len(self.records):raise replay.Need(spec)
            record=self.records[index]
            assert record['input']==spec and record['arm']==self.arm=='no_memory'
            index+=1
            return record['answer']
        c=self.c
        try:outcome=supervise(c['instruction'],c['actions'],ask)
        except replay.Need as pause:
            self.pending=pause.spec
            return False
        assert index==len(self.records) and outcome['checks']==c['fixed10']
        replay.save(self.folder/'result.json',dict(arm=self.arm,clock='fixed10',group=c['group'],key=c['key'],
            expert=c['expert'],sha=c['sha'],version='M192-no-memory',model=replay.MODEL.name,seed=2,
            calls=index,finished=replay.utc(),technical_retries=len(list(self.folder.glob('error-*.json'))),**outcome))
        self.lock.close()
        return True
    def request(self):
        s=self.pending
        system,schema=PROMPTS[s['kind']]
        payload=s['data']
        if not isinstance(payload,str):
            fields={'instruction','start','executed'}
            fields.add('current' if s['kind']=='approach' else 'end')
            if s['kind']=='initial':fields.add('proposed_stop')
            assert set(payload)==fields
            payload=json.dumps(payload,ensure_ascii=False)
        content=[dict(type='text',text=payload)]
        assert 1<=len(s['frames'])<=8
        for i in s['frames']:
            image=(replay.ROOT/self.c['capture']/f'{i:04d}.png').read_bytes()
            uri='data:image/png;base64,'+base64.b64encode(image).decode()
            content.extend([dict(type='text',text=f'Frame {i}'),dict(type='image_url',image_url=dict(url=uri))])
        return [dict(role='system',content=system),dict(role='user',content=content)],schema
    def commit(self,answer,info):
        schema=PROMPTS[self.pending['kind']][1]
        if schema is not None:assert set(answer)==set(schema['properties'])
        super().commit(answer,dict(info,arm=self.arm))
