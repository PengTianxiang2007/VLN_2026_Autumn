"""M120. A second view of the final approach only when the global reader says 'still en route'."""
import json
from core.evo_recovery import simple, structured, route_review_stop
from legacy_prompts import STAGE

VERSION='M120'


def check(instruction, executed, ask):
    ids=simple.route_views(executed,len(executed))
    stage=ask(ids,'Navigation instruction: '+instruction)
    result=dict(stage=stage,frame=len(executed),views=ids)
    if stage=='A':
        views,data=route_review_stop.approach(instruction,executed)
        response=ask(views,data)
        result.update(approach_views=views,**response)
        result['verdict']=route_review_stop.VERDICTS[response['assessment']]
    else:
        result['verdict']={'B':'ok','C':'off','D':'off'}[stage]
    return result


def judge(log,stage,approach):
    """Both callbacks return original request records. Charge only the ones actually used."""
    def run(instruction,executed):
        parts=[]
        def ask(frames,data):
            row=(stage if not parts else approach)(frames,data)
            if row['frames']!=frames or row['data']!=data:
                raise ValueError('STOP evidence does not correspond to the current request')
            parts.append(row)
            return row['answer']
        result=check(instruction,executed,ask)
        print(json.dumps(dict(frames=result['views'],parts=parts),ensure_ascii=False),file=log,flush=True)
        return result
    return run


def terminal(memory,actions,start,end,judge):
    p=memory['progress']
    previous=p['observation']
    decision=judge(p['instruction'],actions[:end])
    data=dict(start=start,end=end,proposed_stop=True,
              executed=''.join('SFLR'[x] for x in actions[start:end]))
    answer=dict(verdict=decision['verdict'],fact=decision.get('cue',''),evidence=end,
                proof=p['proof'],forks=[])
    row=structured.update(memory,decision['views'],data,answer,actions[:end])
    row.update(requests=1+int('approach_views' in decision),stage=decision['stage'])
    if 'approach_views' in decision:
        row['approach_views']=decision['approach_views']
    else:
        p['observation']=previous
    p['arrival']=decision
    return row
