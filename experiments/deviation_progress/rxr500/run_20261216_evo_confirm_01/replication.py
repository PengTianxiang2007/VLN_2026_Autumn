"""Check identity and compare all locked versions without policy edits."""
import json

from cohorts import HERE,SAMPLE,earlier,tokens,read,sha
from evaluate_profiles import verify
from meter import save_csv
from report import load,passes
from compare_view import PAGE


def routes():
    seal=read(HERE/'paired_sealed.json')
    plan=read(SAMPLE)
    assert seal['plan']==sha(SAMPLE)
    selected=[r['episode_id'] for r in plan['paired']
              if r['episode_id'] not in seal['skipped']][:plan['target']]
    sources,refs,ids,occupied=earlier()
    tests=[e for e in refs if str(e['episode_id']) in selected]
    assert len(selected)==len(tests)==150 and not set(selected)&ids
    rows=[]
    for name,marks,old in zip(['scene_route','path_in_either_direction',
          'same_start_and_goal','normalized_text'],zip(*map(tokens,tests)),occupied):
        values=set(marks)
        overlap=len(values&old)
        assert len(values)==150 and not overlap
        rows.append(dict(check=name,unique=len(values),overlap=overlap))
    houses={e['scene_id'].split('/')[-1].split('.')[0] for e in tests}
    rows.append(dict(check='house',unique=len(houses),overlap=len(houses&{p[0] for p in occupied[0]})))
    save_csv(HERE/'route_checks.csv',rows)


def report():
    f=verify()
    dev={(r['version'],r['group'],r['expert']):r for r in load('screened_metrics')}
    catalog={(batch,r['version'],r['expert']):r
             for batch,name in [('D','retrospective_D'),('E','paired_metrics'),
                                ('D_clean','retrospective_D_nonoverlap')] for r in load(name)}
    summary=load('comparison')
    output=[]
    for r in summary:
        version=r['version']
        row=dict(version=version,name=r['label'],candidate=r['candidate'],
                 pre_test_primary=r['pre_test_primary'])
        old=[dev[version,'validation','asena'],dev[version,'a','streamvln'],
             dev[version,'b','streamvln']]
        row['passes_old']=all(map(passes,old))
        for batch in ('D','E','D_clean'):
            expert_results=[catalog[batch,version,e] for e in ['asena','streamvln']]
            row['passes_'+batch]=all(map(passes,expert_results))
            for k in ('asena','streamvln','combined'):
                item=catalog[batch,version,k]
                for field in ('hit','fail','alert','success','rate','recall','early_hit','early_alert'):
                    row[batch+'_'+k+'_'+field]=item[field]
        row['qualifies']=row['passes_old'] and row['passes_D'] and row['passes_E']
        r['eligible']=str(row['qualifies'])
        for k in ('asena','streamvln','combined'):
            for field in ('hit','fail','alert','success','early_hit','early_alert'):
                row['OpenNav_'+k+'_'+field]=dev[version,'dev',k][field]
        for field in ('precision','calls','until_first','call_seconds','early_with_5_forward'):
            row['E_'+field]=catalog['E',version,'combined'][field]
        output.append(row)
        print(version,'meets all batches',row['qualifies'],'E',row['E_combined_hit'],
              row['E_asena_rate'],row['E_streamvln_rate'])
    assert len(output)==len(f['policies'])
    save_csv(HERE/'all_batches.csv',output)
    metrics=[]
    for p,g in [('paired_metrics','paired'),('retrospective_D','clean'),
                ('screened_metrics',None)]:
        for item in load(p):
            item['group']=g or item['group']
            metrics.append(item)
    data=json.dumps(dict(summary=summary,metrics=metrics),ensure_ascii=False).replace('<',r'\u003c')
    page=(PAGE.replace('新 RxR 配对集 D','新 RxR 配对集 E')
          .replace('D 去掉重合路线','RxR D · 先前批次')
          .replace('新集 ASENA','E 集 ASENA').replace('新集两位专家','E 集两位专家')
          .replace('去重分析另剔除预先标记的反向共路或相同起终点。',
                   'E 在抽样时已排除反向共路和相同起终点。D 的已知结果影响了本轮设计，仅作回顾。')
          .replace('每批 RxR 验证和新配对集','RxR 验证 A、B 及配对集 D、E')
          .replace('comparison.csv','all_batches.csv')
          .replace("batch==='paired'?", "batch==='paired'||batch==='clean'?")
          .replace('DATA_PLACEHOLDER',data))
    (HERE/'comparison.html').write_text(page)


if __name__=='__main__':
    routes()
    report()
