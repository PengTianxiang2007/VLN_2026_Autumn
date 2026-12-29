"""Focused invariants: no hidden model calls, visible witnesses and revision history."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from core.evo_recovery.structured import new_memory, monitor, split_goals
from core.evo_recovery.simple import checkpoints

instruction='Go forward. Enter left. Stop.'
assert split_goals(instruction,[2,4,5])==['Go forward.', 'Enter left.', 'Stop.']
assert split_goals(instruction,[2,2,999,-1])==['Go forward.', 'Enter left. Stop.']
actions=[1]*33+[0]
answers=[]
def model(ids,data):
    assert ids==sorted(set(ids)) and ids[-1]==data['end'] and len(ids)<=8
    n=len(answers)
    answers.append((ids,data))
    if n==0:
        return dict(cuts=[2,4,5],proof=[ids[2]],forks=[dict(at=ids[3],exits=['left','straight'],
                    choice=1,via=ids[6])],fact='Entered',evidence=ids[6],verdict='ok')
    if n==1 and 'prior' in data:
        assert set(answers[0][0][j] for j in [2,3,6])<=set(ids)
        assert data['prior']['current']==2 and data['prior']['latest_fork']['choice']==1
    if n==2:
        return dict(cuts=[],proof=[999],forks=[dict(at=ids[1],exits=['left','right'],
                    choice=1,via=999)],fact='Invalid evidence',evidence=999,verdict='off')
    return dict(cuts=[],proof=[],forks=[],fact='Reopened',evidence=ids[-1],verdict='off')
mem=new_memory(instruction)
rows=list(monitor(mem,actions,model))
assert len(answers)==len(rows)==len(list(checkpoints(actions)))==4
assert rows[0]['proof'] and not rows[1]['proof'] and mem['progress']['current']==1
assert not rows[1]['alarm'] and rows[1]['verdict']=='off'
assert not rows[2]['alarm'] and mem['spatial'][-1]['choice']==0
assert rows[-1]['reason']=='stop' and rows[-1]['executed']=='FFF'
answers.clear()
list(monitor(new_memory(instruction),actions,model,read=False))
assert all('prior' not in data for ids,data in answers)
assert len(answers)==4
def off(frames, data):
    return dict(cuts=[2,4,5],proof=[],forks=[],fact='Wrong exit',evidence=frames[-1],verdict='off')
alerts=list(monitor(new_memory(instruction),[1]*20,off))
assert not alerts[0]['alarm'] and alerts[1]['reason']=='route'
assert list(monitor(new_memory(instruction),[0],off))[0]['reason']=='stop'
answers.clear()
turns = new_memory(instruction)
list(monitor(turns, [2]*18, model))
assert turns['spatial'][0]['choice']==0 and turns['spatial'][0]['via']==0
assert 'unverified_choice' in turns['temporal'][0]['errors']
print('Passed')
