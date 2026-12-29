"""M29 removes wasted goal resegmentation. M30 stores a short prospective reference."""
from core.evo_recovery import arrival,structured,structured_replay,simple

FIELDS=structured.SCHEMA['properties']
CONTINUE=structured.SYSTEM.replace(structured.SYSTEM.splitlines()[2],
    'Use the fixed original goals. Check the last progress assessment against the images.')
NEXT = """
At the end, in next_check give the next observable transition required by the original route, in under 10 words. Use the relevant direction, order or landmark. If the endpoint appears reached, indicate waiting there. Never claim an unseen branch exists. This is an expectation, not evidence.
When a prior next_check is given, compare the actual passage in the new frames against it. Keep track of which opening was chosen, correcting any earlier mistakes. A required landmark not yet seen may still lie ahead. Use the original instruction to resolve a disagreement."""

def session(version,port,folder,log):
    forecast=version=='M30'
    def make(initial):
        fs={k:v for k,v in FIELDS.items() if initial or k!='cuts'}
        if forecast:
            fs['next_check']=structured.TEXT
        return structured_replay.qwen(port,folder,log,
                    system=(structured.SYSTEM if initial else CONTINUE)+(NEXT if forecast else ''),
                    schema=structured.obj(**fs))
    readers=[make(i) for i in [False,True]]
    return lambda ids,data:readers['words' in data](ids,data)

def monitor(memory,actions,ask,stop,*,read=True,finish=None):
    if memory['temporal']:raise ValueError('Start fresh on each recording')
    p=memory['progress']
    for start,end,terminal in simple.checkpoints(actions):
        if terminal and memory['temporal']:
            if finish is not None:
                yield finish(memory,actions,start,end,stop)
            else:
                yield arrival.terminal(memory,actions,start,end,stop,'M16')
            continue
        ids,data=structured.review_input(memory,actions,start,end,terminal,read=read)
        if 'prior' in data and 'next_check' in p:
            data['prior']['next_check']=p['next_check']
        x=ask(ids,data)
        step=structured.update(memory,ids,data,x,actions[:end])
        if 'next_check' in x:
            p['next_check']=step['next_check']=x['next_check']
        if terminal:p['arrival']=dict(frame=end,verdict=step['verdict'],views=ids)
        yield step
