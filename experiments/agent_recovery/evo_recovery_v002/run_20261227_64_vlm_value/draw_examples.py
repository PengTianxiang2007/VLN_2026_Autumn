"""Paired top-down trajectories in fixed within-episode coordinate systems."""
from prepare import HERE,read
from reportlab.lib.colors import HexColor
from layout import X,LEN,H,INK,DARK,TEAL,RUST,DIM,FOG,MIST,LINE,WHITE
from verify import records

NAV='#235F9F'
REF='#87999E'
WARN='#B44416'
OK='#00766A'

def dot(d,x,y,kind):
    c=d.canvas
    c.saveState()
    c.setLineWidth(1.15)
    if kind=='alarm':
        c.setFillColor(HexColor(WARN))
        c.setStrokeColor(HexColor(WHITE))
        c.circle(x,H-y,3.1,fill=1,stroke=1)
    if kind=='back':
        c.setStrokeColor(HexColor('#782572'))
        c.setFillColor(HexColor(WHITE))
        c.setLineWidth(1.2)
        p=c.beginPath()
        p.moveTo(x,H-y+3.6)
        p.lineTo(x+3.6,H-y)
        p.lineTo(x,H-y-3.6)
        p.lineTo(x-3.6,H-y)
        p.close()
        c.drawPath(p,fill=1,stroke=1)
    if kind=='goal':
        c.setStrokeColor(HexColor(OK))
        c.setLineWidth(1.6)
        c.circle(x,H-y,5.4,fill=0,stroke=1)
    if kind=='stop':
        c.setStrokeColor(HexColor(WHITE))
        c.setLineWidth(.65)
        c.setFillColor(HexColor('#142437'))
        c.rect(x-2.45,H-y-2.45,4.9,4.9,stroke=1,fill=1)
    c.restoreState()

def poly(d,vec,ink,dash=False,width=1.45):
    c=d.canvas
    c.saveState()
    c.setLineJoin(1)
    c.setLineCap(1)
    c.setStrokeColor(HexColor(ink))
    c.setLineWidth(width)
    if dash:c.setDash(2.25,2.35)
    p=c.beginPath()
    p.moveTo(vec[0][0],H-vec[0][1])
    for x,y in vec[1:]:p.lineTo(x,H-y)
    c.drawPath(p,fill=0,stroke=1)
    c.restoreState()

def maps(d,g,height):
    a=g['arms']
    pts=g['reference']+[g['goal']]+[p for v in a.values() for p in v['xyz']]
    x0=min(p[0] for p in pts)
    x1=max(p[0] for p in pts)
    z0=min(p[2] for p in pts)
    z1=max(p[2] for p in pts)
    gap=5.
    w=(LEN-3*gap)/4
    scale=min((w-20)/(x1-x0),(height-14)/(z1-z0))
    top=d.top
    labels=['A   原版','B   回退冷启','C   回退补历史','D   主动恢复']
    for i,k in enumerate('ABCD'):
        px=X+(w+gap)*i
        cx=px+w/2
        v=a[k]
        accent=OK if v['success'] else DARK
        def pt(p):
            return (cx+scale*(p[0]-(x0+x1)/2),top+23+height/2+scale*(p[2]-(z0+z1)/2))
        d.rect(px,top,w,height+45,FOG if not v['success'] else MIST)
        d.rect(px,top,w,19,accent)
        d.text(cx,top+3.8,labels[i],9.5,WHITE,True,'center')
        poly(d,list(map(pt,g['reference'])),REF,dash=True,width=1.3)
        xy=list(map(pt,v['xyz']))
        poly(d,xy,NAV,width=1.45)
        dot(d,*xy[g['alarm']],'alarm')
        if k in 'BC':dot(d,*xy[v['first_handback']],'back')
        dot(d,*pt(g['goal']),'goal')
        dot(d,*xy[-1],'stop')
        status='成功' if v['success'] else '失败'
        d.text(cx,top+height+28,f"{status}    {v['final_distance_m']:.2f} 米",9.4,accent,True,'center')
    d.top=top+height+53

def cases(d):
    ex=read(HERE/'examples.json')
    pos,neg=ex['156'],ex['1056']
    v=next(z for z in records('rollback') if z['eid']=='156')
    assert [r['frame'] for r in pos['D_decisions'] if r['choice']!='A']==[66,107]
    assert len(neg['D_decisions'])==1 and neg['D_decisions'][0]['choice']=='A'
    d.page('03    /    OpenNav-100     ·     两个实例','原地改写后成功的一题，放行后失败的一题',
        '两行各选一个胜负方向相反的例子。图下数字为专家 STOP 时到目标的可行走距离。同一行采用相同的俯视坐标和比例。')
    y=d.top+6
    for dx,t in [(0,'实际轨迹'),(89,'参考路线')]:
        poly(d,[(X+dx,y),(X+dx+23,y)],NAV if not dx else REF,dash=bool(dx),width=1.6)
        d.text(X+dx+31,y-6,t,9.6,DIM)
    for dx,k,s in [(188,'alarm','首次报警'),(268,'back','机械首次交还'),(367,'goal','目标'),(435,'stop','停止位置')]:
        dot(d,X+dx,y,k)
        d.text(X+dx+12,y-6,s,9.6,DIM)
    d.top+=26
    d.h('156  /  回到路线附近后，两种机械组都未到达终点')
    maps(d,pos,78)
    d.para(f"指令要求经过厨房，在吧台尽头两次左转，进右侧房间，停在衣柜与水槽之间。第 66 步报警。B 和 C 用 {v['used']} 步把机器人到参考路线的距离从 {float(v['to_path_start_m']):.2f} 米缩短至 {float(v['to_path_end_m']):.2f} 米，交还后均未成功。",
           size=10.35,lh=16.1,gap=5)
    d.para('D 在第 66、107 步原地改写指令并重启专家，先让它回到抽象画旁的岔口，后来补充吧台尽头、磨砂双门等线索。外部模型没有执行移动，专家最后停在距目标 0.32 米处。',size=10.35,lh=16.1,gap=8)
    d.h('1056  /  V2 放行后失败，补历史的机械组成功')
    maps(d,neg,102)
    d.para('任务要求沿泳池前进，右转后停在门口。第 27 步报警，D 让原专家继续，轨迹和 A 一致。B 和 C 执行相同的 24 步回退。B 最后距目标 3.19 米，超过 3 米门槛。C 距目标 0.44 米。',size=10.35,lh=16.1,gap=6)
    d.caption('1056 的 C 分支曾因请求计数校验中断，保留 B，按原配置补齐 C。两例均为评分后选取，用来解释行为。参考路线只用于离线绘图和距离复算。')
    roll=records('rollback')
    before=sum(float(r['to_path_start_m'])>1. for r in roll)
    back=sum(float(r['to_path_start_m'])>1.>=float(r['to_path_end_m']) for r in roll)
    d.note('有多少次机械回退真正回到了参考路线附近？',
           f"首次报警时有 {before} 题离参考路线超过 1 米。机械回退首次交还时，其中 {back} 题进入了 1 米范围。V2 可以在其他位置交还。因此这组对照衡量整套恢复方式，无法单独估计同一地点改写指令的作用。",warn=True)
