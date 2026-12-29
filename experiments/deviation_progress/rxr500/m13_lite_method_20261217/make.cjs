const fs=require('fs'),{chromium}=require(process.env.PLAYWRIGHT_DIR||'/tmp/rsi-playwright/package');
const base=__dirname, dest=process.env.OUTDOC;
const d=JSON.parse(fs.readFileSync(process.env.M13_WEB_OUT+'/raw.json'));
const text=fs.readFileSync(base+'/method.txt','utf8').replaceAll('；','。');
const panels=text.split(/^# /m).slice(1);
const card=(a,b,c)=>'<div class="block"><strong>'+a+'</strong><br>'+b+'<br><small>'+c+'</small></div>';
const photo=(src,a,b)=>'<div class="photo"><img src="'+src+'"><b>'+a+'</b>　'+b+'</div>';
const frame=(i,t,lab)=>photo(d.cases[i].pics[t],lab,'第 '+t+' 帧');
const deck=(...p)=>'<div class="deck">'+p.join('')+'</div>';
const fig={
scene:'<div class="hero">'+fs.readFileSync(process.env.M13_WEB_DIR+'/scene.svg','utf8')+'<div><b>EvoRecoveryNav</b><h2>时间记忆 · 空间记忆<br>指令记忆 · 偏航判断</h2><small>StreamVLN　 /　 ASENA-VLN-4B<br>Qwen3.8-27B-FP8</small></div></div>',
flow:deck(card('01　观察','前视画面 + 动作','按已执行前缀读取'),card('02　核对','模型回答 + 记忆','按窗口汇集证据'),card('03　记录','放行 / 存疑 / 报警','独立记录第一处报警')),
bank:deck(card('时间　T','动作 → 图像变化','第 55 帧 · 确认前移'),card('空间　P','地点 → 到访 → 视图','P11 → V11 → #23'),card('指令　G','原文 → 状态 → 证据','第一项 · 争议'))+'<div class="bridge">↑　　同一观测时刻 · OpenNav 454 第 55 帧　　↑</div>',
pair:deck(...d.returnPair.frames.map((t,i)=>photo(d.returnPair.pics[i],'V'+d.returnPair.stays[i]+' · #'+d.returnPair.views[i],'第 '+t+' 帧'))),
sequence:'<div class="seq">'+[...'↑↑↰↑↱↑↑'].map((v,i)=>'<em>'+v+'<small>'+(i+1)+'</small></em>').join('')+'<b>→　首次检查</b></div>',
comparison:deck(frame(0,50,'仅存疑'),frame(0,55,'首次正式报警')),
case1:deck(frame(1,52,'1133 · 报警'),frame(2,29,'1051 · 存疑'),frame(3,40,'559 · 报警')),
bars:[['失败轨迹',38,26,110],['成功轨迹',10,8,190]].map(([l,a,b,n])=>'<div class="bar">'+l+'<div><i style="width:'+100*a/n+'%"></i><i style="width:'+100*b/n+'%"></i></div>途中 '+a+'　仅拟停 '+b+'　未报 '+(n-a-b)+'</div>').join(''),
code:'<pre>python -B scripts/run_memory_supervision.py recording.json \\\n  --expert streamvln --budget 500 --check-inputs\n\npython -B scripts/run_memory_supervision.py recording.json \\\n  --expert streamvln --budget 500 --version M13-lite \\\n  --port "$QWEN_PORT" --out outputs/memory_review</pre>',
link:'<a href="http://134.175.18.101/vln/evorecoverynav_m13_lite_memory_web_20261217_01/index.html">打开交互网页　↗　逐窗核对三类记忆、问答与判定</a>'};
function page(t,j){
 let lines=t.trim().split('\n'),title=lines.shift(),s='',table=false;
 for(let l of [...lines,'']){
 if(!l.startsWith('|')&&table){s+='</table>';table=false}
 if(!l)continue;
 if(l[0]==='|'){
 let el=table?'td':'th';if(!table)s+='<table>';table=true;
 s+='<tr>'+l.slice(1).split('|').map(v=>'<'+el+'>'+v.trim()+'</'+el+'>').join('')+'</tr>';continue;}
 if(l[0]==='@'){if(!fig[l.slice(1)])throw Error(l);s+=fig[l.slice(1)];continue;}
 const el={'#':'h2','!':'h3','>':'aside','~':'address'}[l[0]]||'p';
 s+='<'+el+'>'+l.replace(/^(##|!|>|~) /,'')+'</'+el+'>';
 }
 const label=j<3?'方法概览':j<8?'任务内记忆':j<13?'模型与判定':j<15?'案例复盘':'评估与复现';
 return '<section><header><span>◈　EvoRecoveryNav　 /　 M13-lite</span>'+label+'</header><main><h1>'+title+'</h1>'+s+'</main><footer>冻结专家 · 离线监督　　　 2026.12.17 <b>'+String(j+1).padStart(2,0)+'　/　19</b></footer></section>';
}
const css=fs.readFileSync(base+'/pdf.css','utf8');
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME||'/tmp/rsi-binary/chrome',args:['--no-sandbox','--disable-gpu','--use-gl=disabled','--disable-vulkan','--disable-software-rasterizer','--no-zygote','--disable-dev-shm-usage']});
try{
const p=await b.newPage({viewport:{width:794,height:1123}});
await p.setContent('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>导航记忆与偏航识别 · EvoRecoveryNav M13-lite 方法手册</title><style>'+css+'</style>'+panels.map(page).join('')+'</html>');
console.log(await p.evaluate(async()=>{
await document.fonts.ready;
if([...document.images].some(i=>!i.naturalWidth))throw Error('image');
return [...document.querySelectorAll('main')].map(m=>{
let f=16;
const gap=()=>m.nextElementSibling.getBoundingClientRect().top-m.getBoundingClientRect().bottom;
while(gap()<18&&f>13){f-=.25;m.style.fontSize=f+'px'}
while(gap()>85&&f<17.25){f+=.25;m.style.fontSize=f+'px'}
if(gap()<8||m.scrollWidth>m.clientWidth+2)throw Error(m.querySelector('h1').innerText+' '+gap());
return [f,Math.round(gap())];
})}));
await p.pdf({path:dest+'/EvoRecoveryNav_M13-lite.pdf',preferCSSPageSize:true,printBackground:true,outline:true});
for(const n of [1,14])await p.locator('section').nth(n-1).screenshot({path:dest+'/p'+n+'.png'});
}finally{await b.close()}
})();
