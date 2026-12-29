"""Compare like-for-like episodes across concurrently run FP8 and GGUF supervisors."""
import csv
from statistics import mean
from common import CLOCKS, EXPERTS, HERE, MODELS, baselines, tasks, settled, load, utc, write
from report import aggregate, distribution

def overlap(a,b):
    # The two streams are independently paced, so compare all active episode intervals.
    return sum(max(0.,min(x['finished_unix_s'], y['finished_unix_s'])-
                      max(x['started_unix_s'], y['started_unix_s'])) for x in a for y in b)

def compare():
    old=baselines()
    pairs=[]
    for c in tasks():
        base=old[c['tag']]
        for arm in CLOCKS:
            pair={}
            for key,name in MODELS.items():
                r=load(settled(arm,c,key))
                assert r['model']==name and r['seed']==100 and r['takeovers']==0
                assert r['arm']==arm and all(r[k]==c[k] for k in ('tag','group','episode','expert'))
                r.update(baseline_success=int(base['success']),baseline_spl=float(base['spl']))
                pair[key]=r
            pairs.append(pair)
    assert len(pairs)==120
    wall_overlap=overlap(*[[p[k] for p in pairs] for k in MODELS])
    result={'overlapping_episode_seconds':wall_overlap,'paired':len(pairs),'groups':{}}
    lines=['# FP8 与 UD-Q4_K_M 在线耗时','',utc(),'',
           f'两版各 120 局，计时区间实际重叠 {wall_overlap:.2f} 秒。按任务、导航专家、激活方式及 seed 100 配对，包含导航失败。时间单位为秒。','',
           '单局总耗时包含拟停和收尾。专家等待只计下一监督窗口或拟停时确实在等待上一轮的时间。重叠为导航策略调用和监督请求两个时间区间的交集，按单局取均值。监督单次均值包含图像准备和进程通信。','',
           '|专家|激活|监督权重|原始 SR|原始 SPL|在线 SR|在线 SPL|单局均值|P95|专家等待|等待占比|收尾|单次监督|重叠|监督期间继续移动的局数|',
           '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    differences=[]
    for expert in ['all',*EXPERTS]:
        for arm in ['all',*CLOCKS]:
            sub=[p for p in pairs if expert in ('all',p['fp8']['expert']) and arm in ('all',p['fp8']['arm'])]
            same=[p for p in sub if p['fp8']['actions']==p['gguf']['actions']]
            data={}
            for k in MODELS:
                rows=[p[k] for p in sub]
                v=aggregate(rows)
                data[k]=v
                v['with_motion']=sum(r['moves_during_review']>0 for r in rows)
                def sr(prefix):
                    return f"{v[prefix+'success']}/{v['n']} ({v[prefix+'sr']:.1%})"
                lines.append('| '+' | '.join([expert,arm,'FP8' if k=='fp8' else 'UD-Q4_K_M',
                    sr('baseline_'),f"{v['baseline_spl']:.4f}",sr(''),f"{v['spl']:.4f}",
                    f"{v['wall_s']['mean']:.2f}",f"{v['wall_s']['p95']:.2f}",
                    f"{v['expert_wait_s']['mean']:.2f}",f"{v['expert_wait_share']:.1%}",
                    f"{v['after_expert_s']['mean']:.2f}",
                    f"{v['supervisor_s_per_call']:.3f}" if v['calls'] else '暂无',
                    f"{v['policy_overlap_s']['mean']:.3f}",f"{v['with_motion']}/{len(rows)}"])+' |')
            def delta(items):
                return distribution([p['gguf']['wall_s']-p['fp8']['wall_s'] for p in items]) if items else None
            data['same_actions']=len(same)
            data['gguf_minus_fp8_s']=delta(sub)
            data['same_actions_gguf_minus_fp8_s']=delta(same)
            data['fp8_wall_over_gguf']=data['fp8']['wall_s']['total']/data['gguf']['wall_s']['total']
            result['groups'][expert+'/'+arm]=data
            differences.append('| '+' | '.join([expert,arm,str(len(sub)),str(len(same)),
                f"{data['gguf_minus_fp8_s']['mean']:+.2f}",
                f"{data['same_actions_gguf_minus_fp8_s']['mean']:+.2f}" if same else '暂无',
                f"{data['fp8_wall_over_gguf']:.3f}"])+' |')
    lines.extend(['','## 逐局配对差值','','差值为 UD-Q4_K_M 减 FP8，负值说明 UD-Q4_K_M 耗时更短。另列动作序列完全一致的子集。硬件并行度和推理框架不同，比较的是端到端部署方案。','',
                  '|专家|激活|配对|动作一致|平均耗时差|动作一致时平均耗时差|FP8 总耗时 / UD-Q4_K_M 总耗时|',
                  '|---|---|---|---|---|---|---|',*differences])
    detail=[]
    for p in pairs:
        f,q=p['fp8'],p['gguf']
        row={k:f[k] for k in ('group','tag','episode','expert','seed','arm','baseline_success','baseline_spl')}
        row.update(same_actions=int(f['actions']==q['actions']),gguf_minus_fp8_s=q['wall_s']-f['wall_s'])
        for k,r in p.items():
            row.update({k+'_'+name:r[name] for name in ('success','spl','steps','checks','calls','wall_s',
                'expert_s','expert_wait_s','expert_waits','after_expert_s','policy_s','supervisor_s',
                'policy_overlap_s','moves_during_review','started_unix_s','finished_unix_s')})
        detail.append(row)
    with (HERE/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(detail[0]))
        w.writeheader()
        w.writerows(detail)
    write(HERE/'comparison.json',result)
    (HERE/'comparison.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':compare()
