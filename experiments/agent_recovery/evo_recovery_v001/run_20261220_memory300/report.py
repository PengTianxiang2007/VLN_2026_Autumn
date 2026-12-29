"""Only count formally scored episodes. Run on demand outside the navigation processes."""
from pathlib import Path
from statistics import mean
import json

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[3] / 'outputs/agent_recovery/evo_recovery_v001/t2_harness'


def scores(name):
    result = {}
    for marker in (OUT/name/'episodes').glob('episode-*/scored.json'):
        row = json.loads(marker.with_name('result.json').read_text())
        result[row['episode_id']] = row
    return result


def metrics(rows, ids):
    return dict(n=len(ids), successes=sum(int(rows[i]['success']) for i in ids),
                sr=round(mean(float(rows[i]['success']) for i in ids),4),
                spl=round(mean(rows[i]['spl'] for i in ids),4),
                alerted=sum(bool(rows[i]['decisions']) for i in ids))



BASE='run_20261219_stream_t2_codebot_sol_high_02b'
NATIVE=OUT.parent/'run_20261218_native_repeat_01/round2'


def native():
    return {p.parent.name[8:]:json.loads(p.read_text()) for p in NATIVE.glob('episode-*/result.json')}


def contrast(ref,rows,keys):
    loss=sum(bool(ref[i]['success']) and not rows[i]['success'] for i in keys)
    gain=sum(bool(rows[i]['success']) and not ref[i]['success'] for i in keys)
    return dict(lost=loss,gained=gain,delta_pp=round(100*(gain-loss)/len(keys),2))


def verify(a,b,ids):
    for i in ids:
        for k in ('episode_id','scene','instruction','expert','budget','seed'):
            assert a[i][k]==b[i][k],(i,k)


if __name__ == '__main__':
    baseline=scores(BASE)
    raw=native()
    assert len(raw)==100 and raw.keys()==baseline.keys()
    verify(raw,baseline,raw)
    print('Native R2',metrics(raw,raw))
    print('Full memory ordinary 1',metrics(baseline,raw),contrast(raw,baseline,raw))
    for name in ('temporal','spatial','progress','fork_at','full'):
        rows=scores(HERE.name+'_'+name)
        for root in sorted(OUT.glob(HERE.name+'_fill_'+name+'_*')):
            for eid,record in scores(root.name).items():
                rows.setdefault(eid,record)
        if name=='spatial':
            no_spatial=rows
        print(name,metrics(rows,rows) if rows else '0 scored')
        if rows and name!='full':
            verify(raw,rows,rows)
            print('Paired native',metrics(raw,rows))
            print('Paired full',metrics(baseline,rows),contrast(raw,baseline,rows))
            print('Ablated vs native',contrast(raw,rows,rows),'vs full',contrast(baseline,rows,rows))

            if name=='fork_at':
                ids=rows.keys() & no_spatial.keys()
                if ids:
                    print('At only vs no spatial', metrics(rows,ids),metrics(no_spatial,ids),contrast(no_spatial,rows,ids))
