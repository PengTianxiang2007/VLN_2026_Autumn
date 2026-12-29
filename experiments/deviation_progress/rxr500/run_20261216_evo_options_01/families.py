"""Limited deployment menu. Tune only on OpenNav and the three validation groups."""
import csv
from cohorts import HERE, once
from choices import candidates
from meter import save_csv


# A different purpose for each entry. Caps leave some headroom before the
# strict 20% constraint. They are preferences, not new test thresholds.
GROUPS = [
    dict(id='v83', label='专家分别校准', cap=.16,
         asena=['F13-1-2','F25-1-1.5','F14-1.5-2','F18-1.5-1.5','F19-1.5-1.5','F19-2-1.5'],
         streamvln=['v82']),
    dict(id='v84', label='减少复核请求', cap=.155,
         asena=['F13-1-2','F25-1-1.5','F24-1-1.5','F23-2-1.5','F03-1-0.5','F22-3-1.5'],
         streamvln=['F23-2-1.5','F22-3-1.5','F22-4-1.5','F02-3-1.5','F03-1-1.5','F23-2-2']),
    dict(id='v85', label='延迟确认', cap=.15,
         common=['F31-2-1.5','F31-2.5-1.5','F31-2-2','F32-2-1.5','F32-2.5-1.5']),
    dict(id='v86', label='两组视图交叉核对', cap=.155,
         asena=['F28-1.5-1.5','F28-2-1.5','F35-1.5-1.5','F35-2-1.5','F35-2-2'],
         streamvln=['F28-1.5-1.5','F28-2-1.5','F35-1.5-1.5','F35-2-1.5','F35-2-2']),
    dict(id='v87', label='复核沿途观察记录', cap=.15,
         asena=['F26-1-1.5','F26-1-2','F05-1.5-1.5','F05-2-1.5','F29-1.5-1.5','F29-2-1.5'],
         streamvln=['F29-1.5-1.5','F29-1.5-2','F29-2-1.5','F29-2-2']),
    dict(id='v88', label='增加途中检查', cap=.18, early=True,
         asena=['F30-1.5-2','F30-2-2','F21-1.5-1.5','F34-1.5-1.5','F34-2-1.5','F15-1.5-1.5'],
         streamvln=['F34-1.5-1.5','F34-2-1.5','F21-1.5-1.5','F21-2-1.5','F09-1.5-2']),
    dict(id='v89', label='优先减少成功组报警', cap=.12, conservative=True,
         asena=['F19-2-2','F28-2-2','F31-2.5-1.5','F31-2.5-2','F35-2-2','F33-2-2'],
         streamvln=['F28-2-2','F28-2-1.5','F31-2.5-1.5','F31-2.5-2','F35-2-2','F33-2-2']),
    dict(id='v90', label='两位专家共用分段复核', cap=.18,
         common=['F36-1.5-1.5','F36-2-1.5','F36-1.5-2','F36-2-2']),
    dict(id='v91', label='延后确认并追踪未解冲突', cap=.14,
         common=['F37-2-1.5','F37-2.5-1.5','F37-2-2','F37-2.5-2']),
    dict(id='v92', label='联合核查分段偏离和终点位置', cap=.12,
         common=['F40-2-1.5','F40-2-2','F41-2-1.5','F41-2.5-1.5','F42-2-1.5']),
    dict(id='v93', label='要求终点判断有额外依据', cap=.10,
         asena=['F43-1.5-1.5','F43-2-1.5','F44-2-1.5','F44-2.5-1.5','F45-2-1.5'],
         streamvln=['F43-2-1.5','F43-2-2','F44-2-1.5','F45-1.5-1.5','F45-2-1.5']),
    dict(id='v94', label='拟停时再查最近路线证据', cap=.145,
         common=['F46-2-1.5','F46-2-2','F49-2-1.5','F49-2.5-1.5','F51-2-1.5']),
    dict(id='v95', label='优先覆盖 OpenNav 失败', cap=.20,
         common=['F47-1.5-1.5','F47-2-1.5','F47-1.5-2','F47-2-2']),
    dict(id='v96', label='保留明确的提前停步证据', cap=.125,
         common=['F48-2-1.5','F50-2-1.5','F50-2.5-1.5','F52-2-1.5','F52-2-2']),
    dict(id='v97', label='各专家分别选择终点复核强度', cap=.12,
         asena=['F46-1.5-1.5','F46-2-1.5','F47-1.5-1.5','F48-2-1.5','F50-2-1.5',
                'F50-2.5-1.5','F51-2-1.5','F52-2-1.5','F52-2-2'],
         streamvln=['F40-2-1.5','F41-2-1.5','F42-2-1.5','F43-2-1.5','F44-2-1.5']),
    dict(id='v98', label='前进后主动复核路线', cap=.15,
         common=['F53-2-1.5','F53-2-2','F53-1.5-1.5','F53-1.5-2']),
    dict(id='v99', label='提前识别多项证据冲突', cap=.18, early=True,
         asena=['F54-1.5-1.5','F55-1.5-1.5','F56-1.5-1.5','F54-2-1.5','F56-2-1.5'],
         streamvln=['F54-1.5-1.5','F55-1.5-1.5','F56-1.5-1.5','F54-2-1.5','F56-2-1.5']),
    dict(id='v100', label='途中与拟停联合扩大覆盖', cap=.20,
         common=['F55-1.5-1.5','F55-2-1.5','F55-1.5-2','F55-2-2']),
    dict(id='v101', label='ASENA 增加阶段核查',cap=.15,
         asena=['F58-1-1.5','F58-1-2','F63-1.5-1.5'],
         streamvln=['F53-2-1.5','F53-2-2','F46-2-1.5']),
    dict(id='v102', label='ASENA 核对沿途地标顺序',cap=.125,
         asena=['F59-1-1.5','F60-1-1.5','F59-1-2','F64-1.5-1.5'],
         streamvln=['F57-2-1.5','F40-2-1.5','F57-2-2']),
    dict(id='v103', label='优先提高途中检出',cap=.18,early=True,
         asena=['F61-1-1.5','F62-1-1.5','F61-1-2','F62-1-2'],
         streamvln=['F54-1.5-1.5','F56-1.5-1.5','F56-2-1.5']),
    dict(id='v104', label='收紧途中报警并交叉核对终点',cap=.105,
         asena=['F63-1.5-1.5','F64-1.5-1.5','F60-1-1.5'],
         streamvln=['F43-2-1.5','F43-2-2','F45-2-1.5']),
]


def common_filter(r):
    return float(r['max_rate']) < .20 and int(r['dev_hit']) >= (15 if r['expert']=='asena' else 33)


def ranking(r,recipe):
    # The dev hit count, independent validation count, and pre-STOP hits
    # are not added into an arbitrary mixture of scores.
    cap=float(recipe['cap'])
    head=(float(r['max_rate'])<=cap,)
    if recipe.get('conservative'):
        return head+(-float(r['max_rate']),int(r['dev_hit']),int(r['hit']),-int(r['dev_alert']))
    if recipe.get('early'):
        return head+(int(r['dev_early']),int(r['early']),int(r['dev_hit']),int(r['hit']),-int(r['alert']))
    return head+(int(r['dev_hit']),int(r['hit']),float(r['min_recall']),-int(r['alert']),
                 -int(r['dev_alert']),int(r['early']))


def validate_names():
    lookup=dict(candidates())
    for recipe in GROUPS:
        for k in ('asena','streamvln','common'):
            for ident in recipe.get(k,[]):
                assert ident in lookup,(recipe['id'],ident)


def compile_options(rows):
    validate_names()
    eligible={(r['expert'],r['id']):r for r in rows if common_filter(r)}
    proposals=[]
    for recipe in GROUPS:
        selected=dict(id=recipe['id'],label=recipe['label'])
        if 'common' in recipe:
            pool=[]
            for name in recipe['common']:
                a=eligible.get(('asena',name))
                b=eligible.get(('streamvln',name))
                if a and b:
                    pool.append((max(float(a['max_rate']),float(b['max_rate']))<=recipe['cap'],
                        int(a['dev_hit'])+int(b['dev_hit']),int(a['hit'])+int(b['hit']),
                        -int(a['alert'])-int(b['alert']),name))
            if pool:
                selected.update(asena=max(pool)[-1],streamvln=max(pool)[-1])
        else:
            for expert in ('asena','streamvln'):
                pool=[eligible[(expert,n)] for n in recipe[expert] if (expert,n) in eligible]
                if pool:
                    selected[expert]=max(pool,key=lambda r:ranking(r,recipe))['id']
        if not all(x in selected for x in ('asena','streamvln')):
            print(recipe['id'],'no eligible combination')
        elif any(z['asena']==selected['asena'] and z['streamvln']==selected['streamvln'] for z in proposals):
            print(recipe['id'],'duplicate, not included')
        else:
            proposals.append(selected)
            print(selected)
    return proposals


# Limit the number of simultaneous comparisons. Favor different mechanisms
# and costs over retaining small threshold variations of the same method.
ORDER = ['v101','v102','v103','v104','v100','v98','v96','v94','v84','v93',
         'v95','v97','v99','v91','v92','v88','v89',
         'v90','v85','v83','v86','v87']


def shortlist(rows):
    selected = {item['id']:item for item in compile_options(rows)}
    assert set(selected) <= set(ORDER)
    lookup = {(row['expert'],row['id']):row for row in rows}
    nominees = []
    for version in ORDER:
        if version not in selected:
            continue
        pair=selected[version]
        a,b=[lookup[key,pair[key]] for key in ('asena','streamvln')]
        nominees.append(dict(**pair,dev_hit=int(a['dev_hit'])+int(b['dev_hit']),
            dev_alert=int(a['dev_alert'])+int(b['dev_alert']),
            worst_rate=max(float(a['max_rate']),float(b['max_rate'])),
            worst_recall=min(float(a['min_recall']),float(b['min_recall'])),
            on_menu=len(nominees)<10))
    save_csv(HERE/'nominations.csv',nominees)
    keep=[r for r in nominees if r['on_menu']]
    primary=max(keep,key=lambda r:(r['worst_rate']<=.15, r['dev_hit'],
        r['worst_recall'],-r['dev_alert'],-r['worst_rate']))
    print('Pre-test first choice',primary)
    return [selected[r['id']] for r in keep],primary['id']


if __name__=='__main__':
    assert not (HERE/'frozen.json').exists()
    with (HERE/'transfer_rank.csv').open() as f:
        menu,primary=shortlist(list(csv.DictReader(f)))
    once(HERE/'selection.json',dict(scope='OpenNav-100 development and RxR A/B validation. '
        'Each selected option must be below 20 percent on each expert validation batch. '
        'Only declare generalization after checking both new D expert groups, separately. '
        'Retain unsuccessful candidates and the v58/v72/v82 comparators.',
        choices=menu,pre_test_primary=primary))
