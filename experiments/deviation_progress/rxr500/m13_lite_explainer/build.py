"""Bundle the frozen M13-lite lectures and selected archived prefixes in one local file."""
import sys, csv, json, io, hashlib, base64
from pathlib import Path
from collections import Counter,defaultdict
from PIL import Image
import numpy as np

HERE=Path(__file__).resolve().parent
LITE=HERE.with_name('run_20261217_spatial_04')
sys.path.insert(0,str(LITE))
from lite import ROOT, BASE, OUT, cohort, sources, local_view
from admission import check
from policy_runtime import Prefix
from adapter import Responses
from supported import apply,PANEL
from inputs import windows as schedule
from measure import bills
SAMPLE=['streamvln-454','asena-1133','streamvln-1051','asena-559']
DEST=OUT.with_name(HERE.name)
DEST.mkdir(exist_ok=True,parents=True)
DEV=sources.DATA['open']
ACTIONS='SFLR'
VERSION='M13-lite'

def rows(p):
    with p.open() as fp:return list(csv.DictReader(fp))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def encode_image(p):
    with Image.open(p) as im:
        rgb=im.convert('RGB')
        rgb.thumbnail((780,590),Image.Resampling.LANCZOS)
        buf=io.BytesIO()
        rgb.save(buf,'JPEG',quality=84,optimize=True)
    return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()
def get_calls(key,kind):
    return sources.events(DEV/kind/(key+'.jsonl'))
def bundle(key,c,record,cache,return_frames=None):
    raw=sources.source('open',key)
    exp=sources.expert(key)
    primary=defaultdict(list)
    lookup=defaultdict(list)
    for req in get_calls(key,'json_pass'):
        primary[req['end']].append(req)
    for phase in ['binary','stage']:
        for req in get_calls(key,phase):
            lookup[req['end'],req['job']].append(req)
    recorded=Responses('open',key)
    def take(ids,t,job):
        block=lookup[t,job]
        assert block and block[-1]['ids']==ids
        calls.extend(block)
    def ask(ids,t,job,prompt,context):
        take(ids,t,job)
        return recorded.ask(ids,t,job,prompt,context)
    def stage(t,ids):
        take(ids,t,'stage')
        return recorded.stage(t,ids)
    with np.load(sources.DEST/'features/open'/(key+'.npz')) as f:
        gray=f['gray']
    def image(i,select):
        assert i<=recorded.active
        return gray[i], local_view(gray[i]) if select else None
    # OpenNav supervision replay uses the archived 500-action book-keeping cap.
    p=Prefix(c['instruction'],exp,500,ask,stage)
    bank=p.bank
    repeat={x['t']:x for x in raw['extra']['repeat']}
    assert list(schedule(c['actions']))==[(w['start'],w['end'],w['stop']) for w in raw['windows']]
    snapshots=[]
    first=None
    total=0
    elapsed=0.
    for i,w in enumerate(raw['windows']):
        start=w['start']
        end=recorded.active=w['end']
        calls=primary[end].copy()
        moves=c['actions'][start:end]
        r=p.advance(w,moves,image,repeat.get(end))
        decision=apply(r,exp,PANEL['M13'])
        h=r['info']
        bank.record_decision(r,decision,h['frames'])
        requests=[]
        for call in calls:
            ids=call['ids']
            assert max(ids,default=0)<=end
            requests.append(dict(type=call['job'],at=call['end'],ids=ids,seconds=round(call['seconds'],3)))
            elapsed+=call['seconds']
        total+=len(requests)
        if decision['alarm'] and first is None:
            first=end
            ctx=bank.handoff_context()
            assert ctx['at']==first and ctx['decision']['effective_at'] is None
            assert ctx['return_verified'] is False
        cursor=bank.visits[-1]
        now=bank.frames[start+1:end+1]
        active=bank.clauses[r['active']]
        item=dict(t=end,s=start,stop=w['stop'],moves=''.join(ACTIONS[x] for x in moves),
            trigger='stop' if w['stop'] else 'forward' if moves.count(1)>=5 else 'mixed' if 1 in moves else 'turn',
            motions=[a['motion'] for a in now],ok=r['advanced'],travel=bank.advanced,
            visit=cursor['stay_id'],view=cursor['visit_id'],place=cursor['place_id'],
            nplace=len(bank.places),nvisit=len(bank.stays),nview=len(bank.visits),
            edges=dict(Counter(e['state'] for e in bank.edges)),
            headings=cursor['enter_heading'],places=[[s['place_id'],s['visit_id'],s['start'],s['end']] for s in bank.stays],
            anchor=r['anchor'],active=r['active'],states=[a['status'] for a in bank.clauses],
            changes=[[a['id'],a['after'],a['reason']] for a in bank.progress if a['t']==end],
            support=active['support'][:],against=active['contradict'][:],
            read=w['read'],segment=w.get('segment',{}).get('verdict','none'),
            requests=requests,reqtotal=total,sec=round(elapsed,2),decision=decision,
            signals={q:r.get(q) for q in ['b','seg','alarm','raw','route','score','track','past_t','consecutive',
              'g','near','proposal','stage','position','final','gap','verified','stalled','allow_return','state','persistence']},
            evidence={q:h[q] for q in ['frames','conflict_windows','distinct_places','conflict_travel',
              'confirmed_revisit','repeated_visits','same_goal_label','advanced_since_goal','goal_candidate','left']})
        snapshots.append(item)
    assert total==int(record['requests']) and abs(elapsed-float(record['service_s']))<.004,(key,total,elapsed,record)
    assert (str(first) if first is not None else '')==record['first']
    assert any(s['decision']['wide'] for s in snapshots)==bool(int(record['wide']))
    assert any(s['decision']['alarm'] and not s['stop'] for s in snapshots)==bool(int(record['early']))
    print(key,len(snapshots),'windows',total,'requests','first',first,flush=True)
    if return_frames:
        a,b=return_frames
        views={v['frame']:v for v in bank.visits if v['frame']<=b}
        earlier,here=views[a],views[b]
        assert earlier['place_id']==here['place_id'] and earlier['stay_id']!=here['stay_id']
        match=next(q for q in here['candidates'] if q['accepted'] and q['frame']==a)
        display=[v for v in views.values() if v['stay_id'] in (earlier['stay_id'],here['stay_id'])]
        ids=[v['frame'] for v in display]
        assert ids==[45,46,118] and bank.frames[46]['executed']=='left'
        return dict(id=key,frames=ids,pics=[encode_image(ROOT/c['capture']/f'{t:04}.png') for t in ids],
                    place=here['place_id'],stays=[v['stay_id'] for v in display],
                    views=[v['visit_id'] for v in display],sim=match['similarity'],
                    inliers=match['geometry']['inliers'],travel=here['advanced']-earlier['advanced'])
    pics=range(snapshots[-1]['t']+1)
    if cache:
        ims={t:encode_image(ROOT/c['capture']/f'{t:04}.png') for t in pics}
    else:ims={}
    return dict(key=key,expert=exp,id=record['episode'],instruction=c['instruction'],
        clauses=[a['span'] for a in bank.clauses],windows=snapshots,requests=total,
        success=int(record['success']),first=first,pics=ims)
def extract():
    assert check()['primary']==VERSION
    records={x['key']:x for x in rows(LITE/'cases_open.csv') if x['version']==VERSION}
    cases=dict(sources.fronts('open'))
    data=[bundle(k,cases[k],records[k],True) for k in SAMPLE]
    results=[r for r in rows(BASE/'paired_summary.csv') if r['version']==VERSION]
    count={}
    for group in ['open','D','E','F']:
        for r in rows(BASE/f'timing_{group}.csv'):
            if r['job']=='movement':
                count[group,r['expert']]=int(r['review_windows'])
    assert len(results)==len(count)==12
    for r in results:r['nwindows']=count[r['group'],r['expert']]
    # Independently verified geometric loop from a different development recording.
    sample=next(x for x in rows(LITE/'matches.csv') if x['group']=='open')
    k=sample['key']
    pairs=[int(sample[f]) for f in ('from_frame','to_frame')]
    repeat=bundle(k,cases[k],records[k],False,return_frames=pairs)
    archive=dict(cases=data,stats=results,returnPair=repeat)
    (DEST/'raw.json').write_text(json.dumps(archive,separators=(',',':')))
    print('saved',sum(len(q['pics']) for q in data),'frames')
def build():
    payload=json.loads((DEST/'raw.json').read_text())
    translations=json.loads((HERE/'translations.json').read_text())
    for case in payload['cases']:
        tr=translations[case['key']]
        assert tr['original']==case['instruction']
        assert len(case['clauses'])==len(tr['clauses'])
        case['zh']=tr['zh']
        case['clauseszh']=tr['clauses']
        assert set(map(int,tr['rows']))=={w['t'] for w in case['windows']}
        for w in case['windows']:
            row=tr['rows'][str(w['t'])]
            assert len(row)==2 and all(row)
            w['zh']=row
    template=(HERE/'template.html').read_text()
    for out,src in [('STYLE','style.css'),('SCENE','scene.svg'),('JS','app.js')]:
        assert '@@'+out+'@@' in template
        template=template.replace('@@'+out+'@@',(HERE/src).read_text())
    template=template.replace('@@DATA@@',json.dumps(payload,separators=(',',':'),ensure_ascii=False).replace('</','<\\/'))
    assert '@@' not in template
    (DEST/'index.html').write_text(template)
    print(len(template.encode()),'bytes',sha(DEST/'index.html'))
if __name__=='__main__':
    if '--assemble' not in sys.argv:extract()
    if '--extract' not in sys.argv:build()
