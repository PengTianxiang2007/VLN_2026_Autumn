import csv,os,itertools
from pathlib import Path
labels=dict(full='固定版',no_stop='去拟停整窗',stop_only='只看拟停窗',no_route='去路线核对及其历史分',last_route='路线评分只取最新一次',no_segment='去分段冲突及其争议和投票通道',no_segment_read='去争议与显式分段计数，保留原联合票',no_dual='去强疑点联合票',no_raw_vote='联合票去原始强信号',no_stall='去停滞报警信号',no_stage='ASENA 去阶段分和依赖分支',no_approach='ASENA 去仍在接近规则',no_stream_filter='StreamVLN 去弱报警过滤',base_only='只沿用底层报警',base_stop='拟停只沿用底层报警',no_memory='关闭新增记忆判定分支',no_move_extra='关闭途中新增记忆分支',no_place='屏蔽跨地点与重访证据',no_link='关闭跨到访关联（既有配对对照）',no_travel='屏蔽规则读取的前移量',no_continuity='去连续性及无进展信号',no_dispute='关闭依赖指令争议的升级',no_goal_history='去目标词历史和离开证据',skip_place='免除跨地点门槛',skip_duration='免除三窗争议门槛',skip_confirmation='免除新轨迹或连续性门槛',skip_travel='免除两项前移门槛')
data=list(csv.DictReader(open('summary.csv')))
frames=list(csv.DictReader(open(Path(os.environ['ABL_OUT'])/'frames.csv')))
def exact(g,e,v,label,prefix):
    shifts={}
    for a in frames:
        if a['group']==g and e in ('both',a['expert']) and a['success']==label:
            k=a['scene']
            shifts[k]=shifts.get(k,0)+int(bool(a[prefix+'full']))-int(bool(a[prefix+v]))
    ds=[i for i in shifts.values() if i]
    n=abs(sum(ds))
    if not n:return 1.
    return round(sum(abs(sum(z))>=n for z in itertools.product(*[(d,-d) for d in ds]))/2**len(ds),5)
for x in data:
    g,e,v=[x[k] for k in ['group','expert','version']]
    x['消融说明']=labels[v]
    for l,j in [('hit','0'),('alert','1')]:
        for pre in ('','early_'):
            x[pre+l+'_p']=exact(g,e,v,j,pre)
with open('paired.csv','w',encoding='utf-8-sig') as f:
    w=csv.DictWriter(f,fieldnames=['消融说明']+list(data[0])[:-1]);w.writeheader();w.writerows(data)
with open('REPORT.md','w') as f:
    print('''# M13-lite 偏航识别模块消融
固定 Qwen 问答、窗口和轨迹，仅重算判定。F 已公开，本次为回顾分析。两位专家共用路线，按场景整组翻转配对差值求双侧 p 值，未校正多重比较。表内为失败检出、成功报警、拟停前检出、拟停前成功报警的条数。最后一列为总检出的 p 值。原版和每个监督对照的导航成绩一致。
''',file=f)
    for g in ['F','open','D','E']:
        for e in ['both','asena','streamvln']:
            rows=[x for x in data if x['group']==g and x['expert']==e]
            a=rows[0]; n=int(a['n']);s=int(a['sr'])
            print(f"\n## {g} · {e} · 失败 {n-s}，成功 {s}，SR {s}/{n} ({100*s/n:.2f}%)，平均 SPL {a['spl']}\n\n|处理|检出|报警|早检|早报|p|\n|---|---:|---:|---:|---:|---:|",file=f)
            for x in rows:
                row='|'+'|'.join(str(x[k]) for k in ['消融说明','hit','alert','early_hit','early_alert','hit_p'])+'|'
                print(row,file=f)
                if g=='F' and e=='both':print(row)
