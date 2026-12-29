from pathlib import Path
import os, csv, json, hashlib, re, zipfile
out=Path(os.environ['OUTDOC'])/'markdown'
out.mkdir(exist_ok=True)
a=json.loads((Path(os.environ['OUTDOC'])/'raw.json').read_text())
doc=[Path('intro.md').read_text()]
def add(s):doc.append(s+'\n')
def table(head,rows):
    def line(row):return '| '+' | '.join(str(x).replace('|','\\|').replace('\n',' ') for x in row)+' |'
    add('\n'.join([line(head),line(['---']*len(head))]+[line(row) for row in rows]))
fig={
'flow':'```text\n01 观察（前视画面与动作） → 02 核对（模型回答与记忆） → 03 记录（本窗判定与首次报警）\n```',
'bank':'```text\nOpenNav 454 · t=55\n  时间记录    5 次前进，均估计前移，累计前移 27\n  空间记录    P11 地点 → V11 到访 → #23 关键视图\n  原文要求    第 1 项“左转”仍有争议，锚点为第 0 帧\n  判断结果    continuing_on_disputed_route，首报 t=55\n```',
'pair':'```text\nP8（同一局部地点）\n├── V8  首次到访  →  视图 #15（帧 45） → 左转 → 视图 #16（帧 46）\n└── V28 再次到访  →  视图 #50（帧 118），匹配帧 45\n```',
'sequence':'```text\n动作号   1  2  3  4  5  6  7\n动作     F  F  L  F  R  F  F\n前进数   1  2  2  3  3  4  5   ← 达到阈值\n```',
'comparison':'两次观察都在长走廊中，左侧是展墙，右侧是玻璃门。到第 55 帧时，观察还提到正在接近尽头的窗与柜子。下表不需要对照图片即可阅读。',
'case1':'三条轨迹依次来自 ASENA、StreamVLN、ASENA。附录 E 列出关键窗口的模型原答、对应译文与实际请求。',
'bars':'严格口径下，原生失败的 110 条中，39 条在提出停止前已报警，26 条只在拟停时报警，45 条没有报警。',
'code':'```bash\npython -B scripts/run_memory_supervision.py recording.json \\\n  --expert streamvln --budget 500 --check-inputs\n\npython -B scripts/run_memory_supervision.py recording.json \\\n  --expert streamvln --budget 500 --version M13-diff \\\n  --port "$QWEN_PORT" --out outputs/memory_review\n```',
'link':'[旧版 M13-lite 交互页，运动算法与汇总数字以本文件为准](http://134.175.18.101/vln/evorecoverynav_m13_lite_memory_web_20261217_01/index.html)'}
for i,chapter in enumerate(Path('method.txt').read_text().split('\n# ')[1:],1):
    title,*lines=chapter.splitlines()
    add('## '+str(i)+'. '+title)
    pending=[]
    for l in lines+['']:
        if l.startswith('|'):
            pending.append([x.strip() for x in l[1:].split('|')]);continue
        if pending:table(pending[0],pending[1:]);pending=[]
        if not l:continue
        if l.startswith('@'):add(fig[l[1:]])
        elif l.startswith('## '):add('#'+l)
        elif l.startswith('! '):add('**'+l[2:]+'**')
        elif l.startswith('~ '):add('> 补充说明。'+l[2:])
        else:add(l)
add(Path('extra.md').read_text())
for i,c in enumerate(a['cases']):
    tr=json.loads((Path(os.environ['M13_WEB_DIR'])/'translations.json').read_text())[c['key']]
    assert tr['original']==c['instruction']
    c.update(zh=tr['zh'],clauseszh=tr['clauses'])
    for w in c['windows']:w['zh']=tr['rows'][str(w['t'])]
    add('### E.'+str(i+1)+'　OpenNav '+str(c['id'])+' · '+c['expert'])
    add('原始指令（原文）\n\n> '+c['instruction']+'\n\n中文译文\n\n> '+c['zh'])
    add('事后结果为'+('成功' if c['success'] else '失败')+'。共 '+str(len(c['windows']))+' 个检查窗口、'+str(c['requests'])+' 次请求。原始要求的实际分段如下。')
    table(['项','原文','译文'],[[k+1,x,y] for k,(x,y) in enumerate(zip(c['clauses'],c['clauseszh']))])
    def verdict(w):return '报警' if w['decision']['alarm'] else '仅存疑' if w['decision']['wide'] else '放行'
    table(['帧','已执行动作','拟停','前移','地点/到访/视图','活动项（从 1 起）','局部','分段','b','S','请求','本窗'],[
       [w['t'],w['moves'] or '—','是' if w['stop'] else '否',w['ok'],f"P{w['place']}/V{w['visit']}/#{w['view']}",w['active']+1,w['read']['route'],w['segment'],w['signals']['b'],w['signals']['seg'],len(w['requests']),verdict(w)] for w in c['windows']])
    for w in c['windows']:
        if w['t'] not in [[50,55,69,92],[52],[29,65],[40]][i]:continue
        add('#### 第 '+str(w['t'])+' 帧 · '+verdict(w))
        add('```json\n'+json.dumps(dict(read=w['read'],observed_zh=w['zh'][0],next_requirement_zh=w['zh'][1],states=w['states'],anchor=w['anchor'],signals={k:w['signals'][k] for k in ['route','track','past_t','consecutive','stage','near','position','g','stalled']},evidence=w['evidence'],decision=w['decision']),ensure_ascii=False,indent=2)+'\n```')
        table(['实际问题','图像截止帧','发送的帧号','服务秒数'],[[r['type'],r['at'],', '.join(map(str,r['ids'])),r['seconds']] for r in w['requests']])
    if i==0:add('注意第 69 帧，模型说“在玩偶陈列柜处左转”，而原文要求在那里右转。这里保留了模型的方向错误。原文并未被模型的猜测改写。')
add('在这些 JSON 节选中，read.route 是局部类别，signals.route 是数值路线分 R。past_t 是最近可用轨迹分的来源帧。null 表示当窗无相应字段或该项不适用。states 的顺序和上方实际分段一致，底层编号从 0 起。')
start,end=Path('tail.md').read_text().split('@ablation')
add(start)
items={(x['version'],x['group']):x for x in csv.DictReader((Path.cwd().parent/'run_20261217_ablation_01/paired.csv').open(encoding='utf-8-sig')) if x['expert']=='both'}
vs=list(dict.fromkeys(k for k,g in items))
def counts(x,p=''):return x[p+'hit']+' / '+x[p+'alert']
table(['对照','标识','OpenNav','D','E','F','F 早检 / 早报'],[[items[v,'F']['消融说明'],'`'+v+'`']+[counts(items[v,g]) for g in ('open','D','E','F')]+[counts(items[v,'F'],'early_')] for v in vs])
add(end)
body='\n'.join(doc).replace('沒有','没有').replace('页的','节的')
assert len(vs)==27 and len(re.findall(r'^## \d+\.',body,re.M))==19
assert body.count('```')%2==0 and 'data:image' not in body
for x in re.findall('```json\\n(.*?)\\n```',body,re.S):json.loads(x)
name='EvoRecoveryNav_M13-diff.md'
(out/name).write_text(body)
with zipfile.ZipFile(out/'Markdown.zip','w',zipfile.ZIP_DEFLATED) as z:z.write(out/name,name)
print(len(body),len(body.encode()),hashlib.sha256(body.encode()).hexdigest())

import base64
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EvoRecoveryNav · Markdown</title>
<style>body{margin:0;background:#f3f8f9;color:#163448;font:16px/1.8 system-ui,sans-serif}main{max-width:590px;margin:10vh auto;padding:32px}button{float:right;padding:6px;border:0;background:transparent;color:#036f67;cursor:pointer}b,a{color:#036f67}h1{font-size:30px;line-height:1.35}a{display:inline-block;margin:10px 18px 10px 0}#md{background:#03776f;color:white;padding:10px 20px;border-radius:9px;text-decoration:none}</style>
<main><button onclick="switchLang()">中文 / English</button><b>EvoRecoveryNav　·　M13-diff</b>
<h1>导航记忆与偏航识别</h1><p>给 AI 阅读的中文 Markdown 单文件。包含方法说明、字段、判定伪代码、真实窗口记录和消融表。下载后把 .md 文件上传给 AI 即可。</p>
<a id="md" download="EvoRecoveryNav_M13-diff.md">下载 Markdown 文件</a><a href="Markdown.zip" download>备用 ZIP</a></main>
<script>const nodes=[...document.querySelectorAll('h1,p,a')],cn=nodes.map(x=>x.textContent),en=['Navigation memory and deviation detection','One Chinese Markdown file for AI assistants, including the method, fields, decision pseudocode, archived windows and ablations. Upload the downloaded file to your assistant.','Download Markdown','ZIP alternative'];function switchLang(){let on=document.documentElement.lang==='en';document.documentElement.lang=on?'zh-CN':'en';nodes.forEach((n,i)=>n.textContent=(on?cn:en)[i])}
const a=document.getElementById('md');a.href=URL.createObjectURL(new Blob([Uint8Array.from(atob('PAYLOAD'),c=>c.charCodeAt(0))],{type:'text/markdown;charset=utf-8'}));if(location.hash==='#download')a.click()</script></html>"""
(out/'index.html').write_text(page.replace('PAYLOAD',base64.b64encode(body.encode()).decode()))
