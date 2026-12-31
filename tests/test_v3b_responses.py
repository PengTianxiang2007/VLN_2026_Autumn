"""Exercise the real Responses history, tools and resident leases over a fake HTTP wire."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from core.v3b_responses import ApiAgent, ENDPOINT, MODEL
from scripts.v3b_pool.broker import connect, publish
from scripts.v3b_pool.sessions import Navigation, Resident, reader
from scripts.v3b_api_pool import ApiBroker, ApiEpisode
from test_branch_recovery import choice, handoff, observe
from test_evo_recovery import cfg
from test_v3b_pool import Route, FakeFactory, ask


class ApiPoolTest(TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(TemporaryDirectory(dir='/tmp')))
        (self.root/'key').write_bytes(os.urandom(32))
        self.pool = ApiBroker(self.root,secret='mock-only',cap=15)

    def test_simultaneous_permits(self):
        lanes = sum([self.pool.join('r'+str(i),'g') for i in range(4)],[])
        self.assertEqual(len(set(lanes)),15)
        for lane in lanes:
            self.pool.enter(lane)
        self.assertEqual(self.pool.peak,15)
        for lane in lanes:
            self.pool.leave(lane)
        self.assertEqual(self.pool.active,{})

    def run_route(self, verdict, physical=False):
        root, pool = self.root,self.pool
        a,b = FakeFactory(),FakeFactory()
        lane, other = pool.join('one','g')[:2]
        pool.join('two','g')
        for tag,svc in [('broker',pool),('one',Resident(a,ask)),('two',Resident(b,ask))]:
            self.stack.enter_context(publish(root,tag,svc))
        rpc = connect(root,'broker')
        nav = Navigation('asenavln',rpc,lane,root,'A')
        nav.reserve(False)
        work = root/'attempt'
        work.mkdir()
        world = Route()
        prompts = dict(base='base',review='review',select='select',execute='execute')
        agent = ApiAgent(work,prompts,rpc,lane)
        replies = [observe(1,3),verdict]
        if physical:
            replies += [('turn',dict(direction='right',count=2)),choice('takeover','hidden',1),
                        'chosen',('forward',dict(count=1)),handoff(6,True)]
        elif verdict!='false_alarm':
            replies += [choice(),'chosen',handoff(3)]
        pending = replies.copy()
        calls = []
        def send(session,url,**kw):
            self.assertTrue(pending, 'Unexpected API request after the final verdict or accepted handoff')
            self.assertFalse(session.trust_env)
            self.assertFalse(kw['allow_redirects'])
            self.assertEqual(kw['timeout'],(600,1200))
            self.assertEqual(url,ENDPOINT)
            self.assertEqual(kw['headers']['Authorization'],'Bearer mock-only')
            body = kw['json']
            self.assertEqual((body['instructions'],body['tool_choice'],body['parallel_tool_calls']),
                             ('base','auto',False))
            self.assertEqual(len(body['tools']),5)
            self.assertEqual(body['reasoning'],dict(effort='high'))
            history = body['input']
            users = [i for i in history if i.get('role')=='user']
            self.assertEqual(len([i for i in history if i.get('type')=='reasoning']),len(calls))
            if not calls:
                self.assertEqual(len(history),1)
                self.assertTrue(all(p['type']=='input_text' for p in history[0]['content']))
                self.assertIn('spatiotemporal',history[0]['content'][1]['text'])
                self.assertEqual(pool.leases,{'one':lane})
            else:
                output = next(x for x in history if x.get('type')=='function_call_output')
                self.assertEqual([p['type'] for p in output['output']],['input_text','input_image']*2)
                self.assertEqual(output['call_id'],'t0')
            if len(users)==2 and len(calls)==2:
                self.assertFalse(pool.leases)
                self.assertEqual(rpc.acquire(other,'B',False),'one')
            if len(users)==3:
                self.assertIn('choice',users[-1]['content'][1]['text'])
            response = pending.pop(0)
            output = [dict(type='reasoning',encrypted_content='opaque')]
            if isinstance(response,tuple):
                name,args = response
                output.append(dict(type='function_call',name=name,arguments=json.dumps(args),call_id='t'+str(len(calls))))
            else:
                output.append(dict(type='message',content=[dict(type='output_text',text=response)]))
            calls.append(len(users))
            result = dict(model=MODEL,status='completed',output=output,usage=dict(input_tokens=50,output_tokens=9,
                          total_tokens=59,input_tokens_details=dict(cached_tokens=10),output_tokens_details=dict(reasoning_tokens=4)))
            return SimpleNamespace(status_code=200,request=SimpleNamespace(headers={}),json=lambda:result)
        with patch('requests.Session.post',send):
            ep = ApiEpisode(work,world,nav,reader(connect(root,'one')),agent,cfg(budget=30,max_interventions=3))
            ep.version = 'codex_v3b_pool_g'
            result = ep.run()
        self.assertEqual(result['version'],'api_v3b_pool_g')
        self.assertFalse(pending)
        self.assertFalse(pool.active)
        turns = list(map(json.loads,(work/'alarm-001/turns.jsonl').read_text().splitlines()))
        self.assertEqual(len(set(t['thread'] for t in turns)),1)
        self.assertEqual([t['stage'] for t in turns[::2]],['review'] if verdict=='false_alarm' else ['review','select','execute'])
        usage = list(map(json.loads,(work/'alarm-001/usage.jsonl').read_text().splitlines()))
        self.assertEqual(usage[-1]['usage']['total']['totalTokens'],len(replies)*59)
        self.assertEqual(len((work/'alarm-001/http.jsonl').read_text().splitlines()),len(replies))
        self.assertEqual(a.opened,[world.instruction])
        if verdict=='false_alarm':
            self.assertEqual(world.actions,[1,1,1,0])
            self.assertFalse(b.opened)
        else:
            self.assertEqual(world.actions,[1,1,1]+([3,3,1] if physical else [])+[0])
            self.assertEqual(b.opened,[json.loads((work/'alarm-001/handoff.json').read_bytes())['instruction']])
            self.assertEqual(pool.leases,{'one':other})
            rpc.release(other,'one',False)
        self.assertFalse(pool.leases)

    def test_false_alarm(self):
        self.run_route('false_alarm')

    def test_uncertain_physical(self):
        self.run_route('uncertain',True)

    def test_rewrite(self):
        self.run_route('deviation')
