"""Export small human-checkable examples strictly at the first alarm in development."""
import csv,json
from pathlib import Path
import numpy as np
from PIL import Image
from context_api import sources,cohort,ROOT
from adapter import Responses
from panel import ALL,PRIMARY
from policy_runtime import Online


def example(k,c,ref):
    src=sources.source('open',k)
    a=Responses('open',k)
    def probe(req):
        path=cohort.OUT/'context'/'open'/ALL[PRIMARY].arm/f"{k}-{req['t']}.json"
        return sources.read(path)
    x=Online(c['instruction'],sources.expert(k),500,PRIMARY,a.ask,a.stage,probe)
    with np.load(sources.DEST/'features/open'/(k+'.npz')) as f:
        gray=f['gray']
        feats=dict(zip(f['ids'],f['features']))
    def view(i,need):
        if i>a.active:raise ValueError('future observation')
        return gray[i],feats[i] if need else None
    def thumb(i):
        if i>a.active:raise ValueError('future observation')
        with Image.open(ROOT/c['capture']/f'{i:04d}.png') as im:
            return np.asarray(im.convert('RGB').resize((48,36),Image.Resampling.BOX),dtype=np.float32)
    for w in src['windows']:
        t=a.active=w['end']
        result=x.advance(w,c['actions'][w['start']:t],view,thumb)
        if result['alarm']:
            assert t==int(ref['first']) and result['reason']==ref['reason']
            ctx=x.bank.handoff_context()
            ctx['decision'].pop('seconds')
            info=dict(expert=sources.expert(k),current_frame=t,details=x.prefix.rows[-1],
                recovery_read=ctx,last_windows=x.bank.windows[-3:],
                progress_updates=x.bank.progress,visits=x.bank.stays,
                current_actions=x.bank.frames[-8:],proposals=x.bank.candidate_actions)
            assert max(ctx['retrieved']['frames'])==ctx['at']==t
            return info
    raise RuntimeError(k)


if __name__=='__main__':
    refs={r['key']:r for r in csv.DictReader(open('cases_open.csv')) if r['version']==PRIMARY}
    folder=Path(__file__).parent/'examples'
    folder.mkdir(exist_ok=True)
    entries=dict(sources.fronts('open'))
    for k in ('streamvln-116','streamvln-546','asena-559','asena-1133'):
        payload=example(k,entries[k],refs[k])
        (folder/(k+'.json')).write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
        d=payload['details']
        print(k,payload['current_frame'],refs[k]['reason'],refs[k]['success'],d['info']['frames'])
