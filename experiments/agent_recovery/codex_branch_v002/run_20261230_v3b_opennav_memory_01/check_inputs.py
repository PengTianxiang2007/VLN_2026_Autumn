"""Offline boundary check for all three native turns, handoff, and the two prerequisites."""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image

from prepare import ROOT, HERE, ARMS
from after import ready, complete
sys.path.insert(0,str(ROOT))
from core.evo_recovery import prompt_branch
from core.evo_recovery.branch_recovery import BranchRecovery
from core.evo_recovery.memory import Trace
from core.evo_recovery.prompt_branch import Prefix
from visibility import AblationAgent, field_guide, prompts_for

TEXT = 'Go down the hall. Stop by the clock.'


def check(arm, folder):
    trace = Trace(folder,500,thumbnails=False)
    for i in range(4):
        trace.observe(Image.new('RGB',(8,8)), 'expert' if i else 'start', 1 if i else None)
    row = dict(start=0,end=2,executed='FF',stop=False,alarm=True,views=[0,2],
               fact='TIMELINE_MARK',forks=[dict(at=1,exits=['FORK_MARK','right'],choice=0,via=0)],
               evidence=2,proof=[993114],verdict='off',errors=['invalid_proof'])
    bank = dict(spatiotemporal=[row],unreviewed=dict(start=2,end=3,executed='F'),
                progress=dict(instruction=TEXT,goals=['Go down','the hall. Stop by the clock.'],
                              proof=[993114],current=2,observation=dict(frame=2,fact='TIMELINE_MARK'),
                              arrival=dict(stage='C',cue='TIMELINE_MARK',assessment='PROGRESS_MARK')))
    prior = deepcopy(bank)
    prefix = Prefix(dict(memory=bank,frame=3,alarm_frame=2,proposed_stop=False),trace.image)
    protected = 'progress' not in ARMS[arm]
    calls = []
    class Local:
        def start(self, tools):return 'same'
        def release(self, thread):assert thread=='same'
        def read(self):raise AssertionError('No network')
        def turn(self, thread, parts, stage, folder, tool):
            assert thread=='same'
            calls.append(stage)
            state = json.loads(parts[-1]['text'])
            text = parts[-1]['text']
            if protected:
                assert '993114' not in text and 'PROGRESS_MARK' not in text and 'invalid_proof' not in text
                assert '"proof"' not in text and '"goals"' not in text
            if 'spatiotemporal' not in ARMS[arm]:
                assert 'TIMELINE_MARK' not in text and 'FORK_MARK' not in text
                assert 'recent_executed' not in state and 'unreviewed' not in text
            if stage=='review':
                expected_keys = set(ARMS[arm]) | ({'unreviewed'} if arm=='no_progress' else set())
                assert state['original_instruction']==TEXT and set(state.get('memory',{}))==expected_keys
                if not protected:assert state['memory']['progress']['proof']==[993114]
                if not protected:assert state['memory']['progress']['arrival']['assessment']=='PROGRESS_MARK'
                if arm=='no_progress':assert 'FORK_MARK' in text and 'TIMELINE_MARK' in text
                assert tool('observe',dict(frames=[1,3]),'view')['success']
                return 'uncertain'
            assert not tool('observe',dict(frames=[]),'invalid')['success']
            if stage=='select':
                assert tool('choose_recovery',dict(mode='rewrite',reason='visible',
                       branch='door',fork_frame=-1),'sel')['success']
            if stage=='execute':
                assert ('instruction_spans' in state)==protected
                assert tool('handoff',dict(frame=3,aligned=True,at_fork=False,recovery='Walk forward.',
                            resume_goal=2,adapted_goal=''),'done')['success']
            return ''
    @contextmanager
    def server(*a,**kw):
        yield Local()
    broker = SimpleNamespace(enter=lambda *_:None,leave=lambda *_:None,
                             stage=lambda *_:1,turn=lambda *_:None)
    prompts = json.loads((HERE/'source_b.json').read_text())['protocol']['navigation_prompts']
    agent = AblationAgent(folder,prompts_for(prompts,arm),broker,'test',arm=arm)
    agent.original = TEXT
    (folder/'alarm-001').mkdir()
    with patch('scripts.v3b_pool.agents.server',server),patch.object(prompt_branch,'FIELD_GUIDE',field_guide(arm)):
        verdict = agent.review(prefix,trace)
        loop = BranchRecovery(prefix,trace,None,verdict=verdict,live_memory=bank)
        agent.recover(loop,folder/'alarm-001/recovery')
    assert calls==['review','select','execute'] and bank==prior
    assert loop.live_memory is not bank and set(loop.live_memory)-{'unreviewed'}==set(ARMS[arm])
    expected = 'Stop by the clock.' if protected else 'the hall. Stop by the clock.'
    assert loop.result['instruction']=='Walk forward. '+expected


def main():
    with TemporaryDirectory() as d:
        root = Path(d)
        for arm in ARMS:
            (root/arm).mkdir()
            check(arm,root/arm)
        g = root/'cohort'
        g.mkdir()
        (g/'episodes.txt').write_text('7\n8\n')
        s = dict(phase='complete',scored=2,total=2,groups={'cohort':dict(phase='complete',scored=2,
                 total=2,active={},exhausted=[])})
        for lines,ok in [('7,100\n',False),('7,100\n7,100\n',False),
                         ('7,100\n8,101\n',False),('7,100\n8,100\n',True)]:
            (g/'paired.csv').write_text('episode,seed\n'+lines)
            assert complete(root,{'cohort':2},s)==ok
        assert not complete(root,{'cohort':2},dict(s,phase='running'))
    print('Three input projections, 9 turns, raw RGB, rejected automatic lookup, handoffs and completion gate passed.')
    print('Live prerequisites ready:',ready())


if __name__=='__main__':
    main()
