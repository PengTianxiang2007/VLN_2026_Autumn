"""Score the already-public D batch after the E rules are frozen. No new decoding."""

from cohorts import HERE,PREVIOUS,PREVIOUS_OUT,read,sha,now
from meter import describe,save_csv
from stability import totals
from evaluate_profiles import verify,metrics
import evaluate_profiles


def make():
    spec=verify()
    assert not (HERE/'retrospective_D.csv').exists()
    assert not (HERE/'predictions.json').exists()
    previous=read(PREVIOUS/'predictions.json')
    assert previous['policy']==sha(PREVIOUS/'frozen.json')
    seal=read(PREVIOUS/'paired_sealed.json')
    assert previous['cohort']==sha(PREVIOUS/'paired_sealed.json')
    evaluate_profiles.OUT=PREVIOUS_OUT
    rows=[]
    for key,digest in previous['files'].items():
        path=PREVIOUS_OUT/'predictions'/(key+'.json')
        assert sha(path)==digest
        assert sha(PREVIOUS_OUT/'rgb'/(key+'.json'))==seal['front'][key]
        for artifact,value in previous['evidence'][key].items():
            assert sha(PREVIOUS_OUT/artifact)==value
        subject='asena' if key[0]=='A' else 'streamvln'
        options={name:pair[subject] for name,pair in spec['policies'].items()}
        c=read(PREVIOUS_OUT/'rgb'/(key+'.json'))
        replay=evaluate_profiles.predict(c,read(PREVIOUS_OUT/'readings'/(key+'.json')),options)
        original=read(path)
        for version,decision in replay['decisions'].items():
            if version in original['decisions']:
                assert decision==original['decisions'][version],(key,version)
        assert sha(PREVIOUS_OUT/'scores'/(key+'.json'))==seal['truth'][key]
        r=read(PREVIOUS_OUT/'scores'/(key+'.json'))
        assert r['expert']==subject
        info=dict(key=key,group='D',scene=r['scene'],episode=r['episode_id'],
                  expert=subject,success=int(r['success']),spl=float(r['spl']))
        for version,decision in replay['decisions'].items():
            h=replay['windows']
            flags=[i in decision['alarms'] for i in range(len(h))]
            record=describe(info,h,flags)
            remaining=[act for act in c['actions'][record['first']:] if act] if record['alarm'] else []
            rows.append(dict(version=version,**record,requests=decision['requests'],
                until_first=decision['until_first'],extra=decision['extra'],service_s=decision['service_s'],
                to_first_s=decision['to_first_s'],billed_tokens=decision['billed_tokens'],
                remaining_actions=len(remaining),remaining_forward=remaining.count(1)))
    clean=set(read(PREVIOUS/'overlap_flags.json')['excluded'])
    full=[]
    subset=[]
    assert len(rows)==300*len(spec['policies'])
    for version in spec['policies']:
        for e in ('asena','streamvln','combined'):
            data=[r for r in rows if r['version']==version and (r['expert']==e or e=='combined')]
            full.append(dict(version=version,expert=e,**metrics(data)))
            subset.append(dict(version=version,expert=e,**totals([r for r in data
                                                 if r['episode'] not in clean])))
    save_csv(HERE/'retrospective_D.csv',full)
    save_csv(HERE/'retrospective_D_nonoverlap.csv',subset)
    save_csv(HERE/'retrospective_D_cases.csv',rows)
    print(now(),'completed reanalysis',len(rows),'policy-trajectory combinations')


if __name__=='__main__':
    make()
