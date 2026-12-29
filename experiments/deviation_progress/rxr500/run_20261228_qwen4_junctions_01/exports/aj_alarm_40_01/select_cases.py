"""Select once from AJ records, with no inference or resampling based on content."""
import csv, json, random, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
EXP=HERE.parents[1]
ROOT=HERE.parents[5]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
SOURCE=OUT.parents[2]/'run_20261227_qwen4_gguf_01'/'inputs.json'
def load(p):return json.loads(p.read_bytes())
def table(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 src=EXP/'final/at_alarm_AJ.csv'
 rows=table(src)
 paired={r['轨迹']:r for r in table(EXP/'final/paired_500.csv')}
 good={k for k,r in paired.items() if r['导航成功']=='0' and r['AJ · 全程报警']=='1'}
 assert len(rows)==len(good)==153 and {r['轨迹'] for r in rows}==good
 rng=random.Random(20261228)
 chosen=[]
 for wanted,n,real in [(True,30,130),(False,10,23)]:
  group=sorted((r for r in rows if bool(int(r['全程记录数']))==wanted),key=lambda r:r['轨迹'])
  assert len(group)==real
  chosen.extend(rng.sample(group,n))
 raw={r['group']+'_'+r['key']:r for r in load(SOURCE)}
 entries=[]
 for i,r in enumerate(chosen,1):
  key=r['轨迹']; rec=raw[key]; paired_row=paired[key]
  phase={'dev':'dev8','valid':'valid2','test':'test1'}[r['分组']]
  res=OUT.parents[1]/phase/'AJ'/key/'result.json'
  d=load(res)
  assert d['sha']==rec['sha'] and d['first']['end']==int(r['首次报警窗口结束步'])
  assert paired_row['AJ · 分叉记录数']==r['全程记录数'] and int(paired_row['导航成功'])==0
  entries.append(dict(n=i,id=key,phase=phase,first=int(r['首次报警窗口结束步']),stop=bool(int(r['是否拟停'])),prior=int(r['报警前已有记录数']),through=int(r['含报警当轮已有记录数']),stored=int(r['全程记录数']),at=list(map(int,r['全程帧号'].split())),spl=float(paired_row['SPL']),result_sha256=sha(res)))
 assert len(set(e['id'] for e in entries))==40
 selected=dict(seed=20261228,population=153,source_sha256=sha(src),entries=entries)
 target=HERE/'selection.json'
 if target.exists():assert load(target)==selected
 else:target.write_text(json.dumps(selected,indent=2,ensure_ascii=False)+'\n')
 print('n  id  actions  alarm  prior  incl  all')
 for e in entries:
  print(e['n'],e['id'],len(raw[e['id']]['actions']),e['first'],e['prior'],e['through'],e['stored'])
 print('total frames',sum(len(raw[e['id']]['actions'])+1 for e in entries),'marks',sum(e['stored'] for e in entries))
if __name__=='__main__':main()
