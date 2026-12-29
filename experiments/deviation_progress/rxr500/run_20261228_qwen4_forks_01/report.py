"""Post-run comparison of saved forks and downstream reads. Does not implement a detector."""
import csv,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def write(p,rows):
    with p.open('w',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

comparison=[]
for p in sorted(HERE.glob('dev*/summary.json')):
    for a,r in read(p).items():
        if a=='original' and p.parent.name!='dev':continue
        meta=p.parent/f'{a}_audit.json'
        if not meta.exists(): continue
        m=read(meta); reviewed=p.parent/f'{a}_inspection.csv'
        ok,ok_tags=('', '') if a!='original' else (0,0)
        if reviewed.exists():
            items=[x for x in csv.DictReader(reviewed.open()) if x['assessment']=='ok']
            ok,ok_tags=len(items),len({x['tag'] for x in items})
        comparison.append({'批次':p.parent.name,'版本':a,'轨迹':r['total'],'非空轨迹':r['with_forks'],
          '被后续回读的轨迹':m['read_trajectories'],'记录数(按at)':r['forks'],'有选路的记录':r['choices'],
          '后续被回读的at数':m['read_by_at'],'可见分岔窗口有记录(共45)':m.get('yes_logged',0),
          '单路窗口有记录(共42)':m.get('no_logged',0),'存疑窗口有记录(共23)':m.get('uncertain_logged',0),
          '逐条复核通过的轨迹(空白未全核)':ok_tags,'逐条复核通过的记录(空白未全核)':ok,
          '被拒绝':r['rejected'],'选路降级':r['downgraded'],'事实缺证据':r['unsupported'],
          '失败检出(共6)':r['alarm_failure'],'成功报警(共18)':r['alarm_success'],
          '拟停前失败检出':r['early_failure'],'拟停前成功报警':r['early_success'],
          '成功数':r['success'],'SR':r['success']/r['total'],'平均SPL':r['spl']})
write(HERE/'development.csv',comparison)
write(HERE/'diagnostics.csv',[dict(panel=p.parent.name,arm=a,**r) for p in sorted(HERE.glob('screen*/summary.json')) for a,r in read(p).items()])
