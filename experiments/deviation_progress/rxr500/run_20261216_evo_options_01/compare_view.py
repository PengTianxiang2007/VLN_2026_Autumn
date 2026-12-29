"""Build a portable, offline comparison from already scored aggregate tables."""
import json

from cohorts import HERE
from report import load


PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EvoRecoveryNav | 监督版本比较</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1210px;padding:30px 16px 60px;
background:#f6f7f9;color:#172438;font:15px/1.55 system-ui,sans-serif}
h1{font-size:clamp(23px,3vw,32px);margin:0 0 10px;letter-spacing:-.035em}
.mark{color:#1c6889;font-size:13px;font-weight:650;letter-spacing:.05em}
p{margin:7px 0;color:#4e5e72}nav{margin:22px 0 8px;display:flex;flex-wrap:wrap;gap:15px;align-items:center}
select{margin-left:5px;border-radius:6px;border:1px solid #c5cfdc;background:white;
padding:7px 8px;font:inherit;color:inherit}input{accent-color:#166783}
article{overflow-x:auto;border:1px solid #dce0e7;border-radius:12px;background:white;margin:15px 0}
table{width:100%;border-spacing:0;font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}
td,th{text-align:right;padding:11px 14px;border-bottom:1px solid #e5e9ef}
tr:last-child td{border-bottom:none}th{background:#eff3f8;font-size:13px;color:#3d5168}
td:first-child,th:first-child,td:nth-child(2),th:nth-child(2){text-align:left}
td:first-child,th:first-child{position:sticky;left:0;background:#f3f6f9;z-index:1}
tbody tr:hover td{background:#f2faff}small{display:block;color:#657388;font-size:12px}
.pass{color:#05705e}.fail{color:#ae371c}.bar{display:block;height:4px;border-radius:2px;
background:#257897;margin-top:4px}.alarm{background:#c25435}.safe{background:#289a7d}
.bars{background:#eff2f6;border-radius:3px}.tag{font-weight:bold}#nav{font-weight:550}
.bottom{font-size:14px;max-width:940px}a{color:#165f81}
</style>
<main><div class="mark">EvoRecoveryNav　/　Qwen3.8-27B-FP8</div>
<h1>两位冻结导航专家的监督版本比较</h1>
<p id="top"></p>
<p>达标要求为每批 RxR 验证和新配对集的每位专家，成功轨迹报警率分别低于 20%。判定始终含拟 STOP，按整条轨迹计一次。</p>
<nav>
<label>数据<select id="batch">
<option value="paired">新 RxR 配对集 D</option><option value="clean">D 去掉重合路线</option>
<option value="dev">OpenNav-100 开发集</option>
<option value="validation">RxR A · ASENA 验证</option>
<option value="a">RxR A · StreamVLN 验证</option><option value="b">RxR B · StreamVLN 验证</option>
</select></label>
<label>专家<select id="expert"><option value="combined">合计</option>
<option value="asena">ASENA</option><option value="streamvln">StreamVLN</option></select></label>
<label>排序<select id="sort"><option value="hit">失败检出优先</option>
<option value="alert">成功组报警少</option><option value="version">版本号</option></select></label>
<label><input type="checkbox" id="qualified"> 仅看达标</label>
<label><input type="checkbox" id="early"> 仅看拟 STOP 前</label>
</nav>
<p id="nav"></p>
<article><table>
<thead><tr><th>版本</th><th>方法</th><th>失败检出 ↑</th><th>成功组报警 ↓</th>
<th>报警中失败占比</th><th>请求 / 条</th><th>RxR 总判定</th></tr></thead>
<tbody id="rows"></tbody></table></article>
<section class="bottom">
<p id="note"></p>
<p>成功和失败依据原版终局评分。途中偏离后自行纠正的任务也可能成功。单条报警能否归因于真正的偏航，需要另做语义核验。</p>
<p>验证数据用于候选筛选。新配对集按路线留出，房屋可重叠。两位专家在同一批起点和指令上各走一次。去重分析另剔除预先标记的反向共路或相同起终点。</p>
<p>请求数对应独立运行这个版本所需的整轨请求，含重试。每条路线的运动不会被报警改变。切换到仅看拟 STOP 前时，请求总数与最终判定均保持原口径。</p>
<p><a href="README.md">实验说明</a>　<a href="comparison.csv">完整比较表</a>　<a href="paired_scene_intervals.csv">分场景不确定性</a></p>
</section></main>
<script>
const db=DATA_PLACEHOLDER;
const el=id=>document.getElementById(id);
const pct=x=>(x*100).toFixed(1)+'%';
const primary=db.summary.find(r=>r.pre_test_primary==='True');
const accepted=db.summary.filter(r=>r.candidate==='True' && r.eligible==='True').length;
el('top').textContent='冻结新方案 '+db.summary.filter(r=>r.candidate==='True').length+' 个，跨批次达标 '+accepted+' 个。评分前首选为 '+primary.version+'。';
const bar=(k,n,bad)=>'<b>'+pct(k/n)+'</b><small>'+k+' / '+n+'</small><div class="bars"><span class="bar '+(bad?(5*k<n?'safe':'alarm'):'')+'" style="width:'+pct(k/n)+'"></span></div>';
function draw(){
  const batch=el('batch').value, single=['a','b','validation'].includes(batch);
  el('expert').disabled=single;
  if(single) el('expert').value=batch==='validation'?'asena':'streamvln';
  const expert=el('expert').value, lead=el('early').checked?'early_':'';
  const rows=db.metrics.filter(r=>r.group===batch && r.expert===expert);
  const m=rows[0];
  el('nav').textContent='原版与仅监督版相同　SR '+m.success+'/'+m.n+'（'+pct(+m.sr)+'）　平均 SPL '+Number(m.spl).toFixed(5)+'，含失败轨迹';
  const order=el('sort').value;
  const hits=r=>+r[lead+'hit'], alarms=r=>+r[lead+'alert'];
  const number=r=>+r.version.slice(1);
  rows.sort((a,b)=>(order==='version'?0:order==='hit'?hits(b)-hits(a)||alarms(a)-alarms(b):alarms(a)-alarms(b)||hits(b)-hits(a))||number(a)-number(b));
  let html='';
  for (let r of rows){
    const s=db.summary.find(x=>x.version===r.version);
    const pass=s.eligible==='True';
    if (el('qualified').checked && !pass) continue;
    const k=hits(r), a=alarms(r);
    const prec=(k+a)?pct(k/(k+a)):'—';
    html+='<tr><td><b>'+r.version+'</b>'+(r.version===primary.version?'<small>评分前首选</small>':'')+'</td>';
    html+='<td>'+s.label+'</td><td>'+bar(k,r.fail,false)+'</td><td>'+bar(a,r.success,true)+'</td>';
    html+='<td>'+prec+'</td><td>'+(r.calls?Number(r.calls).toFixed(1):'—')+'</td>';
    html+='<td class="tag '+(pass?'pass':'fail')+'">'+(pass?'达标':'超限')+'<small>新集两位专家 '+pct(+s.test_asena_rate)+' / '+pct(+s.test_stream_rate)+'</small></td></tr>';
  }
  el('rows').innerHTML=html;
  el('note').textContent='总判定下方依次列出新集 ASENA 和 StreamVLN 的成功组报警率。'+(batch==='paired'?'':'此处不列分版本请求，完整成本见新 RxR 配对集 D。');
}
for(const field of ['batch','expert','sort','qualified','early']) el(field).onchange=draw;
draw();
</script></html>
"""


def build():
    records = []
    for name, group in [('paired_metrics','paired'),('no_overlap_metrics','clean'),
                         ('screened_metrics',None)]:
        for r in load(name):
            item = {k:r[k] for k in ('expert','version','hit','fail','early_hit','alert',
                                      'early_alert','success','n','sr','spl')}
            item.update(group=group or r['group'], calls=r.get('calls'))
            records.append(item)
    data = json.dumps(dict(summary=load('comparison'),metrics=records),
                      ensure_ascii=False).replace('<',r'\u003c')
    (HERE/'comparison.html').write_text(PAGE.replace('DATA_PLACEHOLDER',data))


if __name__=='__main__':
    build()
