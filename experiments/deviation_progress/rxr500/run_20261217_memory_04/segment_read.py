"""Use the older completed-prefix question as the joint memory reader."""
import json
from cohort_night import ROOT,OUT,simple,structured
from core.evo_recovery import arrival,structured_replay
from reuse import previous,replay_ask

# Begin with v35's segment question. Copying a completed sentence is unnecessary:
# the fixed original goals and their visual proof already encode that prefix.
SEGMENT="""You receive the original navigation instruction, the completed
part at the start of this segment, then front images in chronological order.
The first image shows where this segment starts, the last where it ends.
Using the prior progress and the actual changes in the images, decide whether
the actions taken complied with the instruction, in order.
If the robot went off route use OFF_ROUTE. If it stayed on route use ON_ROUTE.
Do not include a requirement just because it is visible or could be done next.
Do not guess a final stopping decision. An unresolved turn can still be ahead.
F is a forward attempt. L and R turn left and right. Prior claims can be wrong.
Record one observable transition in fact (under 14 words) with its frame ID in evidence.
Record actual junctions or choices of entrances in forks. For each include the frame at,
distinct exits with direction and landmark, one-based choice actually taken and a later
frame via showing that move. Use 0 for both choice and via if unresolved. Do not invent
alternatives or repeat a prior choice. A turn alone is not a junction. Often forks is empty.
proof holds the ordered frame IDs of the completed leading goals, one per goal. Carry over
old proof unless contradicted. Only cite displayed frames for new observations."""

EXACT="""
proof has at most goal_count entries. Use only the displayed frame numbers for
at, via, evidence, and new goal completions. For past goals copy the same proof.
If the images do not show a real choice, leave forks empty."""

VISIT="""
Frames before start only identify earlier evidence. Record only a new fork
seen since start, or the resolution of the last undecided fork. If resolving it,
use its original at and exits. Continuing along a chosen path is not a new fork."""

def settings(last):
    fields=structured.SCHEMA['properties']
    items=['fact','evidence','forks','proof']
    keys=items+['verdict'] if last else ['verdict']+items
    return structured.obj(**{k:(dict(type='string',enum=['ON_ROUTE','OFF_ROUTE']) if k=='verdict' else fields[k]) for k in keys})

def evidence_views(m,start,end):
    ids={start,end,*m['progress']['proof'][-1:]}
    if m['spatial']:
        f=m['spatial'][-1]
        ids.add(f['at'])
        if f['choice']:ids.add(f['via'])
    slots=8-len(ids)
    ids.update(start+round((end-start)*i/(slots+1)) for i in range(1,slots+1))
    return sorted(ids)

def run(v,phase,port,g,k,c,log,m):
    assert g=='open' and phase in ('dev','screen','larger','confirm')
    actual=phase=='confirm'
    assert actual==(v in ('M130','M131'))
    tag=v+'_'+phase
    old=previous('M119' if actual else 'M39','confirm',g,k)
    guard='M130' if actual else 'M125'
    v={'M130':'M125','M131':'M126'}.get(v,v)
    refs=previous(guard,phase,g,k) if (v=='M126' and phase!='dev' and
        (OUT/(guard+'_'+phase)/(g+'_'+k)/'result.json').exists()) else []
    # A truncated development response has no verdict. Keep the valid prefix on retry.
    partial=sorted((OUT/tag).glob(g+'_'+k+'.partial-*/requests.jsonl'))
    prefix=[json.loads(line) for line in partial[-1].read_text().splitlines()] if partial else []
    a=c['actions'];folder=ROOT/c['capture']
    anchored=v in ('M141','M158','M159','M174','M182','M184','M185')
    conditional=v in ('M177','M188')
    exact=v in ('M140','M141','M152','M158','M159')
    prompt=SEGMENT+(EXACT if exact else '')
    if v=='M184':
        prompt=prompt.replace('An unresolved turn can still be ahead.',
            'Moving toward a goal without having reached it yet is ON_ROUTE. '
            'An OFF_ROUTE judgment needs visual evidence of a conflicting move in this segment. '
            'A previous claim is not new evidence.')
    if v in ('M152','M158','M159'):
        prompt+='\nEnd proof at the first uncompleted goal. Do not pad with zeros or predict future frames.'
    if v=='M159':prompt+=VISIT
    prompt_with_references=prompt.replace('The first image shows where this segment starts, the last where it ends.',
        'Frame start begins this segment. Earlier pictures are references; frame end is current.')
    if anchored:
        prompt=prompt_with_references
    special=structured_replay.qwen(port,folder,log,system=prompt,schema=settings(v=='M127'))
    def endpoint(text,ids,question,ctx):
        ref=old[-1]
        assert text==c['instruction'] and question==simple.WHOLE
        assert ids==ref['ids'] and ref['context']==ctx
        print(json.dumps(dict(ref,cached='same_terminal')),file=log,flush=True)
        return ref['margin']
    for i,(s,t,stop) in enumerate(simple.checkpoints(a)):
        if stop:
            assert m['temporal']
            if actual:
                yield arrival.terminal(m,a,s,t,replay_ask(old[-1:],log),'M119')
            else:
                yield arrival.terminal(m,a,s,t,endpoint,'M39')
            continue
        if not i:
            ids,data=structured.review_input(m,a,s,t,False)
            answer=replay_ask([old[0]],log)(ids,data)
            if v in ('M173','M174','M177','M181','M182','M184','M185','M188','M190'):
                # There cannot be more completed goals than original instruction spans.
                cap=len(structured.split_goals(c['instruction'],answer['cuts']))
                schema=settings(False)
                schema['properties']['proof']=dict(schema['properties']['proof'],maxItems=cap)
                special=structured_replay.qwen(port,folder,log,system=prompt,schema=schema,
                                               fixed_spacing=v in ('M181','M182','M188','M190'))
                if conditional:
                    wider=structured_replay.qwen(port,folder,log,system=prompt_with_references,schema=schema,
                                                 fixed_spacing=v=='M188')
        else:
            trusted=next((r for r in reversed(m['temporal']) if r['verdict']!='off'),None)
            begin=(trusted['end'] if trusted else 0) if v=='M126' else s
            prior=m['temporal'][-1] if v!='M126' else trusted
            p=m['progress']
            proof=prior['proof'] if prior else []
            completed=' '.join(p['goals'][:len(proof)])
            data=dict(instruction=p['instruction'],completed=completed,start=begin,end=t,
                      executed=''.join('SFLR'[j] for j in a[begin:t]),goals=p['goals'],
                      prior=dict(last_fact=m['temporal'][-1]['fact'],latest_fork=(m['spatial'] or [None])[-1],proof=proof))
            if v=='M190':
                # Progress remains encoded by the one-to-one proof prefix of goals.
                del data['completed']
            ids=sorted({begin+round((t-begin)*j/7) for j in range(8)})
            if exact:data['goal_count']=len(p['goals'])
            use_refs=anchored or (conditional and m['temporal'][-1]['verdict']=='off')
            if use_refs:ids=structured.review_input(m,a[:t],s,t,False)[0]
            if v=='M185':ids=evidence_views(m,s,t)
            if conditional:
                guard=('M174' if use_refs else 'M173') if v=='M177' else ('M182' if use_refs else 'M181')
                refs=previous(guard,phase,g,k) if (OUT/(guard+'_'+phase)/(g+'_'+k)/'result.json').exists() else []
            if i<len(prefix):
                raw=replay_ask([prefix[i]],log)(ids,data)
            elif refs and refs[i]['data']==data and refs[i]['frames']==ids:
                raw=replay_ask([refs[i]],log)(ids,data)
            else:
                raw=(wider if conditional and use_refs else special)(ids,data)
            answer=dict(raw,verdict='off' if raw['verdict']=='OFF_ROUTE' else 'ok')
        event=dict(data,start=s,executed=''.join('SFLR'[x] for x in a[s:t]),proposed_stop=False)
        yield structured.update(m,ids,event,answer,a[:t])
