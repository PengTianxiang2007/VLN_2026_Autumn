"""Summarise semantic alternatives on the same OpenNav recordings, before any RxR scoring."""
from pilot_results import decisions
from report import HERE,save,read,score
from statistics import mean
from collections import Counter

NAMES={
 'M39':'原版二元终点问题，侧重最后一次转向后的接近过程',
 'M51':'旧版全程路线阶段，所有未到达都报',
 'M52':'只看旧版局部最终要求',
 'M53':'仅在阶段 A 时检查最终要求',
 'M81':'只看旧版局部可行走间距',
 'M82':'仅在阶段 A 时看局部可行走间距',
 'M83':'只问最终的空间关系',
 'M84':'仅在阶段 A 时检查最终的空间关系',
 'M88':'空间关系问题明确允许三米容差',
 'M89':'阶段 A 再查含容差的空间关系',
 'M90':'阶段、局部要求及可行走间距串联',
 'M92':'只在间距尚远时加问全程阶段',
 'M95':'最终空间关系仍未完成时加问可行走间距',
 'M119':'单问间距，覆盖至多三米的前进尝试',
 'M120':'仅在阶段 A 时复核至多三米的末段',
}
def gather(names):
    summaries=[];stage=[]
    for base in ('dev','confirm'):
        data=decisions(['dev','screen','larger'],names,base)
        for v,rows in data.items():
            assert len(rows)==200 and sum(x['success'] for x in rows)==125
            q=dict(transit=base,question=v,description=NAMES[v],n=len(rows),sr=sum(x['success'] for x in rows),
                   spl=round(mean(x['spl'] for x in rows),6),calls=sum(x['calls'] for x in rows),
                   extra=sum(x['extra'] for x in rows))
            for exp in ('all','asena','streamvln'):
                a=[x for x in rows if exp in ('all',x['expert'])]
                for success,side in enumerate(('hit','alert')):
                    g=[x for x in a if x['success']==success]
                    for mode in ('alarm','early','terminal'):
                        q[exp+'_'+mode+'_'+side]=sum(x[mode] for x in g)
                    ref=[(x,y) for x,y in zip(a,[x for x in data['M39'] if exp in ('all',x['expert'])]) if x['success']==success]
                    assert all(x['key']==y['key'] for x,y in ref)
                    q[exp+'_new_'+side]=sum(x['alarm']>y['alarm'] for x,y in ref)
                    q[exp+'_lost_'+side]=sum(x['alarm']<y['alarm'] for x,y in ref)
            summaries.append(q)
    save(HERE/'pruning_summary.csv',summaries)
    return summaries

def table():
    with_data=read(HERE/'pruning_summary.csv')
    lookup={(r['transit'],r['question']):r for r in with_data}
    pairs=['| 拟停判断 | 修改内容 | 检出数，两种途中结果 | 成功报警数，两种途中结果 | 全部额外请求 |',
           '|---|---|---:|---:|---:|']
    for name in ('M39','M51','M53','M81','M82','M83','M84','M90','M119','M120'):
        a,b=[lookup[p,name] for p in ('dev','confirm')]
        pairs.append('| '+' | '.join([name,NAMES[name],a['all_alarm_hit']+'、'+b['all_alarm_hit'],
              a['all_alarm_alert']+'、'+b['all_alarm_alert'],a['extra']])+' |')
    return '\n'.join(pairs)
if __name__=='__main__':
    gather(list(NAMES))
    print(table())
