"""Contract tests for the new controller only. No Habitat or GPU dependencies."""
import contextlib
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from core.evo_continuation.episode import Reentry
from core.evo_continuation.evolution import update, choose
from core.evo_continuation.reentry import context


class Pixels(bytes):
    def tobytes(self): return bytes(self)
    def save(self,path,**kwargs): path.write_bytes(bytes(self))


class World:
    instruction='Leave the room. Stop by the plant.'
    seed=100

    def reset(self):
        self.moves=[]
        self.done=False
        self.obs={'depth':Pixels(b'd')}

    def image(self): return Pixels(bytes(self.moves))

    def step(self,a):
        assert not self.done
        self.moves.append(a)
        self.done=a==0 or len(self.moves)>=500

    def score(self):
        assert self.done
        return dict(episode_id='123',scene='scene1',success=1,spl=.8)


class Fake:
    name='frozen'
    isolate=staticmethod(contextlib.nullcontext)

    def __init__(self): self.live=0

    def open(self,text,history,trace):
        assert history==[]
        self.live+=1
        assert self.live<=3
        owner=self
        class Session:
            closed=False
            def fingerprint(self): return self.closed
            def close(self):
                assert not self.closed
                self.closed=True
                owner.live-=1
            def propose(self,obs,frame):
                assert not self.closed
                return dict(actions=['forward' if frame<29 else 'stop'],generated=True,instruction=text)
        return Session()


def reader(trace,job,frames,data,system,**kw):
    assert max(frames)<=trace.frame and len(frames)<=8 and all(trace.image(i).exists() for i in frames)
    assert not set(('scene','success','spl','episode_id','reference','distance_to_goal'))&set(data)
    if job=='verify':
        answer=dict(frame=max(frames),cue='crossed',outcome='done')
    elif job=='reentry':
        answer=dict(intent='L',count=3, next=1, test='cross the door', lead='Go left through the door',
                    fact='wrong exit',evidence=max(frames))
    else:
        answer=dict(cuts=[3,7],proof=[],forks=[],evidence=max(frames),fact='wrong room',
                    verdict='off' if job=='initial' else 'OFF_ROUTE')
    return {'answer':answer}


class TestContinuation(unittest.TestCase):
    def test_replay_moves_and_inactive_queue(self):
        with TemporaryDirectory() as d:
            agent=Fake()
            row=Reentry(Path(d),World(),agent,reader).run({},True)
            self.assertEqual(row['context'],'route:mismatch')
            self.assertEqual(row['choice'],'E')
            self.assertEqual(list(row['outcomes']),['E','A','C'])
            a,c,e=[row['outcomes'][k] for k in 'ACE']
            self.assertEqual(a['actions'],c['actions'])
            self.assertEqual(c['command'],'Go left through the door. Stop by the plant.')
            self.assertEqual(e['moves'],6)
            self.assertEqual(e['actions'][row['steps']:e['handback']],'L'*6)
            self.assertEqual(e['local'],'expert')
            self.assertEqual(agent.live,0)

    def test_no_evolution_from_holdout(self):
        with TemporaryDirectory() as d:
            mem={'route:mismatch':{'promote':'C'}}
            row=Reentry(Path(d),World(),Fake(),reader).run(mem,False)
            self.assertEqual(list(row['outcomes']),['C','E'])
            self.assertEqual(mem,{'route:mismatch':{'promote':'C'}})

    def test_reversible_cursor(self):
        rows=[dict(start=0,end=5,stop=False,proof=[2],verdict='ok',fact='left',evidence=2),
              dict(start=5,end=9,stop=False,proof=[2,9],verdict='off',fact='drift',evidence=9)]
        m=dict(temporal=rows,spatial=[dict(at=4)],progress=dict(goals=['a','b']))
        ids,data=context(m,9,['forward']*9)
        self.assertEqual(data['completed_hint'],1)
        self.assertIn(4,ids)
        rows[-1]['proof']=[]
        self.assertEqual(context(m,9,['forward']*9)[1]['completed_hint'],0)
        with self.assertRaises(ValueError):
            context(m,7,['forward']*7)

    def test_no_route_text_or_scores_in_memory(self):
        ctx='stop:match'
        row={'A':dict(success=0,moves=0,local='expert'),
             'C':dict(success=0,moves=0,local='external'),
             'E':dict(success=1,moves=3,local='unknown',instruction='do not retain')}
        first=update({},[(ctx,row)]*2)
        self.assertEqual(choose(ctx,row,first),'C')
        promoted=update(first,[(ctx,row)])
        self.assertEqual(choose(ctx,row,promoted),'E')
        self.assertNotIn('do not retain',str(promoted))
        self.assertEqual(choose(ctx,['A','C'],promoted),'C')
        self.assertEqual(choose(ctx,row,first),'C')
        row['E']['success']=0
        row['C']['success']=1
        retired=update(promoted,[(ctx,row)]*5)
        self.assertEqual(choose(ctx,row,retired),'C')

if __name__=='__main__': unittest.main()
