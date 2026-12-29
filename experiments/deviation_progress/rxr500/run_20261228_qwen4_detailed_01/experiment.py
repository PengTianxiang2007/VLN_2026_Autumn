"""Frozen Q4/M192 fixed10, T's complete fork schema and writer, optional latest fork."""
import sys
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
G=HERE.with_name('run_20261227_qwen4_gguf_01')
I=HERE.with_name('run_20261227_qwen4_q4input_01')
J=HERE.with_name('run_20261228_qwen4_junctions_01')
sys.path.insert(0,str(G))
import settings as q
from settings import replay,save,load,digest,utc
from core.evo_recovery.m192_memory import new_memory
base=load(HERE/'base_AJ.json')
modes={}
def tag(c):
    return c['group']+'_'+c['key']

def systems(rule,placement):
    out={}
    for kind,s in base['systems'].items():
        old=base['rule']+'\n'
        assert s.count(old)==1
        plain=s.replace(old,'')
        out[kind]={'inline':s.replace(old,rule+'\n'),'end':plain+'\n'+rule,
                   'start':rule+'\n'+plain}[placement]
        assert out[kind].replace(rule,'').strip().replace('\n\n','\n')==plain.strip()
    return out

ordinary=replay.interval.input_for
class ForkCase(replay.Case):
    @property
    def design(self):
        return modes[self.folder.parent.name]

    def advance(self):
        # This function runs only on the host worker's serial control thread.
        def factory(v):
            prepare=ordinary(v)
            def segment(memory,actions,start,end):
                frames,data=prepare(memory,actions,start,end)
                if not self.design['read']:
                    del data['prior']['latest_fork']
                return frames,data
            return segment
        with patch.object(replay.interval,'input_for',factory):
            return super().advance()

    def request(self):
        messages,schema=super().request()
        kind=self.pending['kind']
        if kind=='segment':
            assert set(self.pending['data']['prior'])==({'last_fact','proof','latest_fork'} if self.design['read'] else {'last_fact','proof'})
        if kind in ('initial','segment'):
            messages[0]['content']=self.design['systems'][kind]
            assert set(schema['properties']['forks']['items']['required'])=={'at','exits','choice','via'}
        return messages,schema

def bind(phase):
    lock=G/'provisional_fixed10.json'
    assert digest(lock)==load(HERE.parents[1]/'current_best.json')['q4_provisional']['sha256']
    assert all(digest(ROOT/k)==v for k,v in load(lock)['sha256'].items())
    assert digest(HERE/'base_AJ.json')==digest(J/'final/candidate_AJ.json')
    assert digest(HERE/'split.json')==base['split_sha256']
    assert new_memory is replay.new_memory
    root=OUT/phase
    spec=load(HERE/(phase+'.json'))
    assert digest(HERE/(phase+'.json'))==digest(root/'design.json')
    assert spec['source']==digest(HERE/'experiment.py') and spec['split']==digest(HERE/'split.json')
    modes.update(spec['modes'])
    for v,value in modes.items():
        assert value['systems']==systems(value['rule'],value['placement'])
        assert value['read']==v.endswith('R')
    arms=list(modes)
    selected=set(spec['include'])
    cohort=q.verify()
    rows=[c for arm,c,_ in q.jobs(cohort) if arm=='fixed10' and tag(c) in selected]
    assert len(rows)==len(selected)==len(spec['include'])
    def jobs(tasks):
        for c in tasks:
            for v in arms:
                yield 'fixed10',c,root/v/tag(c)
    q.HERE,q.OUT,q.Case,q.jobs=HERE,root,ForkCase,jobs
    q.verify=lambda:rows
    replay.CLOCKS={'fixed10':replay.fixed10}
    return arms,rows
