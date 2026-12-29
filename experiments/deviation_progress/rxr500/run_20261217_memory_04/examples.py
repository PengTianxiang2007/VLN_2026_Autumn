"""Render OpenNav examples straight from the confirmed policy's input and output logs."""
from report import HERE,OUT,score
import json,sys

def block(x):
    fence=chr(96)*3
    return fence+'json\n'+json.dumps(x,ensure_ascii=False,indent=2)+'\n'+fence

def render(v):
    pool=[]
    for x in score('confirm',v):
        folder=OUT/(v+'_confirm')/('open_'+x['key'])
        m=json.loads((folder/'result.json').read_text())['memory']
        pool.append((x,m,folder))
    spans=['案例取自 OpenNav-100 确认轮，顺序沿用录制清单。图像编号只在该条录制内有效。观察文字来自真实模型回答，模型对现场的描述可能有误。']
    for x,m,folder in pool:
        logs=[json.loads(line) for line in (folder/'requests.jsonl').read_text().splitlines()]
        found=False
        for i,z in enumerate(logs):
            data=z.get('data',{})
            prior=data.get('prior',{})
            f=prior.get('latest_fork')
            if not (f and f['choice'] and prior.get('proof') and prior.get('last_fact')):continue
            t=m['temporal'][i]
            before=m['temporal'][i-1]
            spans.extend(['### 6.1 真实的连续两次监督',
                f"在 `{x['key']}` 的第 {before['end']} 帧和第 {t['end']} 帧，两次判定分别为 `{before['verdict']}` 和 `{t['verdict']}`。以下是后一次调用实际看到的文本、图像编号和返回值。图片本身没有嵌入 Markdown。",
                block(dict(data=data,frames=z['frames'],answer=z['answer'])),
                f"此前的岔口记录在第 {f['at']} 帧，后续选择由第 {f['via']} 帧支持。选择序号 {f['choice']} 对应 `{f['exits'][f['choice']-1]}`。检查 `frames` 就能区分本轮重新看过的照片和只从先前记录中带过来的描述。"])
            found=True;break
        if found:break
    used=set()
    kinds=[('在途中抓到后来失败的轨迹',lambda x:x['early'] and not x['success']),
           ('到拟停才发现异常',lambda x:x['terminal'] and not x['early'] and not x['success']),
           ('成功轨迹也可能触发报警',lambda x:x['alarm'] and x['success']),
           ('没有报警也可能失败',lambda x:not x['success'] and not x['alarm'] and x['stop'])]
    for i,(title,choose) in enumerate(kinds,2):
        x,m,folder=next(item for item in pool if choose(item[0]) and item[0]['episode'] not in used)
        used.add(x['episode'])
        t=m['temporal'];p=m['progress']
        alarm=next((j for j,r in enumerate(t) if r['alarm']),None)
        if alarm is None:desc='整条轨迹没有报警'
        else:desc='首次报警在第 '+str(t[alarm]['end'])+' 帧，发生在'+('拟停时' if t[alarm]['stop'] else '途中')
        outcome='成功' if x['success'] else '失败'
        spans.append(f'### 6.{i} {title}')
        spans.append(f"`{x['key']}` 原版最终{outcome}，SPL {x['spl']:.4f}。{desc}。")
        spans.append('> '+p['instruction'].replace('\n',' '))
        if alarm is not None and not t[alarm]['stop']:
            seq=[{k:r[k] for k in ('end','fact','evidence','verdict','proof','alarm')} for r in t[alarm-1:alarm+1]]
            spans.append(block(dict(goals=p['goals'],successive_checks=seq)))
        elif p.get('arrival'):
            spans.append(block(dict(last_proof=p['proof'],goals=p['goals'],arrival=p['arrival'])))
        else:spans.append('这条轨迹没有提出 STOP。')
        if x['success']:
            note=('第一次报警已经在拟停帧，之后没有继续走。' if t[alarm]['stop'] else
                  '途中暂时偏离后又自行纠正、监督器读错位置都可能造成这种结果。')
            spans.append('这次按整轨口径计入成功报警。'+note)
        if not x['alarm']:spans.append('这次计入漏检。原专家最终失败的事实不能反推出它在某一帧已经偏航，需要另外检查沿途视觉证据。')
    return '\n\n'.join(spans)

if __name__=='__main__':
    v=sys.argv[1]
    path=HERE/(v+'_examples.md')
    path.write_text(render(v)+'\n')
    print(path.name,path.stat().st_size)
