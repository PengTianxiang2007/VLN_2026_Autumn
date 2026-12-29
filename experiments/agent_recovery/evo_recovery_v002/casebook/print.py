"""Print an offline, fully linked, local workbook. Inputs are CPU verified paths only."""
from argparse import ArgumentParser
import math,sys,json
from pathlib import Path
from statistics import mean
from collections import Counter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'document'))
from layout import (Doc,X,R,LEN,H,W,INK,DARK,TEAL,BLUE,RUST,DIM,GRAY,LINE,FOG,MIST,CREAM,WHITE,
                    PROJECT,WORK,read,lines,width,HexColor,fitz,cn)
RESULT=WORK.parent/'casebook'
LABEL={'A':'原生','C':'冷启','H':'八帧历史','D':'原地冷启','R':'重复当前帧','N':'未干预'}
MODE={'A':'无报警','C':'反走后冷启','H':'反走后传入历史','D':'原地冷启','N':'无报警'}
GOLD='#BD730A'
MUTE='#91A3AD'
PURPLE='#745499'
DANGER='#B44F2A'
PAGE=25
START=6

def metric(q):
    return '成功' if q['success'] else '失败'

def sr(rows,baseline=False):
    return [v['variants']['A' if baseline else v['selected']] for v in rows]

def brief(rows,baseline=False):
    v=sr(rows,baseline)
    return f"{sum(q['success'] for q in v)}/{len(v)}",f"{mean(q['spl'] for q in v):.4f}"

def flag(r):
    if r['diff']>0:return '救回',TEAL
    if r['diff']<0:return '损失',RUST
    return ('均成功',BLUE) if r['variants']['A']['success'] else ('均失败',DIM)

def pred(r):
    if not r['alarm']:return '无报警'
    if not r['plan']:return '未反走'
    a,b=r['at'],r['after']
    if a['route']<=1:return '报警时在路线附近'
    if b['route']>1:return '仍在线外'
    if b['goal']<3:return '回到目标区'
    return '回线后仍需导航'

class Pages(Doc):
    def __init__(self,records,source,preview):
        super().__init__('EvoRecoveryNav  /  OpenNav-100 逐题复盘')
        self.records=records
        self.source=source
        self.preview=preview
        self.links=[]
        self.widths=[]
        self.risk_low=min(-5.,min(q[1] for r in records for q in r['checks']))
        self.risk_high=max(5.,max(q[1] for r in records for q in r['checks']))

    def link(self,x,y,w,h,dest):
        assert 1<=dest<=105
        self.links.append((self.number,fitz.Rect(x,y,x+w,y+h),dest))

    def cell(self,x,y,w,s,size=9,color=INK,bold=False,align='left',font='CN'):
        s=str(s)
        f='Bd' if font=='Reg' and bold else font
        while width(s,size,f)>w-.1:size-=.1
        self.widths.append((size,s))
        self.text(x+(w if align=='right' else w/2 if align=='center' else 0),y,s,size,color,bold,align,font)

    def heading(self,tag,title,level=1):
        self.number+=1
        self.headings.append([level,title,self.number])
        self.text(X,21,'EvoRecoveryNav',10.2,INK,True,font='Reg')
        self.text(X+104,22,'/    O P E N N A V   1 0 0',8.1,TEAL,True,font='Reg')
        self.text(R,22,('试排    /    ' if self.preview else '')+tag,9,TEAL,True,'right')
        self.line(X,41,R,41)
        self.line(X,41,X+86,41,TEAL,2)
        if self.number>1:self.link(X,16,212,23,1)

    def footer(self,n=None):
        self.line(X,H-48,R,H-48)
        self.text(X,H-37,'回首页',9,TEAL,True)
        self.link(X-4,H-41,42,20,1)
        if n is None:
            for i in range(4):
                x=X+84+i*85
                self.text(x,H-36,f'{i*25+1:02} - {i*25+25:02}',8.5,TEAL if self.number!=i+2 else INK,True,font='Reg')
                self.link(x-4,H-41,59,20,i+2)
        else:
            for i,(name,no) in enumerate((('上一题',self.number-1 if n else 0),('返回本组目录',2+n//25),('下一题',self.number+1 if n<99 else 0))):
                if not no:continue
                x=X+117+i*108
                self.text(x,H-37,name,9,TEAL,True,'center')
                self.link(x-41,H-41,82,20,no)
        self.text(R,H-36,f'{self.number:03}   /   105',8.2,DIM,True,'right',font='Reg')
        self.canvas.showPage()

    def circle(self,x,y,r,color,edge=WHITE,lw=.9):
        c=self.canvas
        c.saveState()
        c.setFillColor(HexColor(color))
        c.setStrokeColor(HexColor(edge))
        c.setLineWidth(lw)
        c.circle(x,H-y,r,stroke=1,fill=1)
        c.restoreState()

    def poly(self,pts,color,w=1.3,style=(),fill=None):
        if len(pts)<2:return
        c=self.canvas
        c.saveState()
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(w)
        c.setLineCap(1)
        c.setLineJoin(1)
        if style:c.setDash(style)
        p=c.beginPath()
        p.moveTo(pts[0][0],H-pts[0][1])
        for x,y in pts[1:]:p.lineTo(x,H-y)
        if fill:
            c.setFillColor(HexColor(fill))
            p.close()
        c.drawPath(p,stroke=1,fill=int(bool(fill)))
        c.restoreState()

    def row(self,x,y,w,label,value,c=INK):
        self.text(x,y,label,9,DIM)
        self.cell(x,y+15,w,value,16,c,True,font='Reg')


    def front(self):
        data=self.records
        self.heading('本地研究用    /    seed 100','读图与结果')
        self.text(X,68,'回到路线以后，专家走向哪里？',24,INK,True)
        self.text(X,110,'100 条英文导航指令，100 份可核对的轨迹。每个目录行都可以点击。',11.6,DIM)
        a=sr(data,True)
        y=sr(data)
        recover=sum(v['diff']>0 for v in data)
        harm=sum(v['diff']<0 for v in data)
        v1,v2=brief(data,True),brief(data)
        self.rect(X,144,LEN,74,FOG)
        for i,(k,t,c) in enumerate([('原生成功',v1[0],INK),('在线成功',v2[0],TEAL),
                                      ('救回 / 损失',f'{recover} / {harm}',RUST),('在线平均 SPL',v2[1],INK)]):
            self.row(X+14+i*126,160,108,k,t,c)
        self.text(X,238,'先选分母，再看结局',14.3,INK,True)
        self.text(R,242,'成功数 / 样本数     ·     SPL 计入失败',8.9,DIM,False,'right')
        alarm=[r for r in data if r['alarm']]
        turn=[r for r in alarm if r['plan']]
        elig=[r for r in turn if pred(r)=='回线后仍需导航']
        other=[r for r in data if not r['alarm']]
        items=[('全部任务',data),('未报警',other),('已报警',alarm),('有实际反走',turn),
               ('回线后仍需导航',elig)]
        cols=[('任务范围',0,139),('原生成功',150,71),('SPL',228,51),('在线成功',299,70),('SPL',375,56),('救回 / 损失',438,LEN-438)]
        self.rect(X,266,LEN,23,DARK)
        for j,(title,x,w) in enumerate(cols):
            self.cell(X+x+6,271,w-12,title,9.3,WHITE,True,'left' if j==0 else 'right')
        for k,(name,rows) in enumerate(items):
            loc=289+k*24
            if k%2==0:self.rect(X,loc,LEN,24,MIST if k==4 else FOG)
            fields=[name,*brief(rows,True),*brief(rows),f"{sum(v['diff']>0 for v in rows)} / {sum(v['diff']<0 for v in rows)}"] if rows else [name]+['--']*5
            for j,(t,x,w) in enumerate(cols):
                self.cell(X+x+6,loc+5,w-12,fields[j],9.6,TEAL if j==3 else INK,j in (0,3),
                          'left' if not j else 'right','CN' if not j else 'Reg')
        self.line(X,409,R,409)
        self.para('最后一行要求报警时距参考线超过 1 米，反走结束回到 1 米内，距目标仍有至少 3 米。距离来自事后复算。报警时可能已经接近目标，反走也可能把机器人带离路线。各行有包含关系。',y=421,size=10.2,lh=16,color=DIM)
        self.text(X,476,'按任务编号查找',14.3,INK,True)
        for i in range(4):
            block=data[25*i:25*(i+1)]
            x=X+130*i
            self.rect(x,506,119,54,MIST)
            self.text(x+11,515,'第 '+str(25*i+1)+' 至 '+str(25*i+25)+' 条',9,TEAL)
            self.cell(x+11,532,101,block[0]['eid']+' - '+block[-1]['eid'],11.5,DARK,True,font='Reg')
            self.link(x,506,119,54,2+i)
        self.text(X,586,'一页怎么读',14.3,INK,True)
        notes=[
            ('路径','左侧为实际决策。若实走纠偏，右图让专家在相同 RGB、深度、朝向和剩余步数下改用另一个输入。两图同尺度。方框是目标，圆环是末位置。多层轨迹按平面投影。'),
            ('报警','检查点来自 MOON 对未执行动作的打分。最近至多三次的均值首次大于 2.54 时接管。未报警时保留原会话，右图给出距离变化。'),
            ('交还','统一使用原指令。C 只给当前观察，H 追加八个历史槽，R 在相同槽重复当前画面。D 在原地冷启。原生 A 沿本来的轨迹继续。成功要求发出停止且目标测地距离小于 3 米。')]
        for i,(label,t) in enumerate(notes):
            y=615+i*51
            self.text(X,y,label,10.1,TEAL,True)
            self.para(t,x=X+44,w=LEN-44,y=y,size=9.9,lh=15.3,color=DIM)
        self.text(X,773,'来源为 36 原生复跑与 55 在线实验。OpenNav-100 属于开发集，未用于评估跨楼泛化。',8.5,DIM)
        self.footer()

    def index(self,i):
        data=self.records[25*i:25*(i+1)]
        name=f'任务 {data[0]["eid"]} 至 {data[-1]["eid"]}'
        self.heading(f'查找任务    /    {i+1}  共 4 组',name)
        self.text(X,61,name,20,INK,True)
        self.text(X,99,'点击任一行打开该题。左列是任务编号，所有成绩均用同一个 seed 100。',10.4,DIM)
        columns=[('编号',44),('输入',42),('原生',46),('SPL',51),('在线',46),('SPL',51),
                 ('反走步',53),('总步',45),('总秒',49),('变化',49),('页',33)]
        self.rect(X,131,LEN,23,DARK)
        for irow in range(-1,25):
            loc=131+23.6*(irow+1)
            x=X
            if irow>=0:
                r=data[irow]
                v=r['variants']
                k=r['selected']
                q,a=v[k],v['A']
                tag,col=flag(r)
                page=START+i*25+irow
                if r['diff']:self.rect(X,loc,LEN,23.6,MIST if r['diff']>0 else CREAM)
                elif irow%2==0:self.rect(X,loc,LEN,23.6,FOG)
                self.link(X,loc,LEN,23.5,page)
                row=[r['eid'],k,metric(a),f"{a['spl']:.3f}",metric(q),f"{q['spl']:.3f}",
                     len(r['plan']),q['steps'],f"{r['seconds']:.1f}",tag,str(page)]
            else:row=[t for t,w in columns]
            for j,(_,w) in enumerate(columns):
                hl=irow>=0 and j in (0,1,9,10)
                color=WHITE if irow<0 else col if j==9 else TEAL if hl else INK
                self.cell(x+3,loc+5,w-6,row[j],8.8 if irow<0 else 9,color,irow<0 or hl,'center',
                          'CN' if irow<0 or j in (2,4,9) else 'Reg')
                x+=w
        self.line(X,745,R,745)
        self.text(X,754,'A 未报警     D 原地重启     C 反走后冷启     H 反走后加八帧     总秒含监控和实际导航，剔除对照复跑。',8.65,DIM)
        self.text(X,771,'“损失”指原生成功而在线失败。最后两列可直接跳转，页脚的数字对应 100 题中的顺序。',8.65,DIM)
        self.footer()


    def map(self,r,label,x,y,L):
        q=r['variants'][label]
        x0,z0,side=r['box']
        def xy(p):
            return x+(p[0]-x0)*L/side,y+(p[2]-z0)*L/side
        if r['multiple']:
            self.rect(x,y,L,L,FOG)
            for i in range(1,5):
                self.line(x+i*L/5,y,x+i*L/5,y+L,'#DBE4E7',.44)
                self.line(x,y+i*L/5,x+L,y+i*L/5,'#DBE4E7',.44)
        else:
            self.canvas.drawImage(str(self.source/(r['eid']+'.png')),x,H-y-L,L,L)
        self.poly([(x,y),(x+L,y),(x+L,y+L),(x,y+L),(x,y)],LINE,.55)
        def path(points,col,weight=1.4,style=(),halo=0):
            pts=[xy(q) for q in points]
            if halo:self.poly(pts,WHITE,weight+halo,style)
            self.poly(pts,col,weight,style)
        def point(p,color,rr=3):self.circle(*xy(p),rr,color)
        route=q['xyz']
        main=r['selected']==label
        col=TEAL if main else PURPLE
        t,h=r['t'],r['h']
        if r['alarm'] and label!='A':
            path(route[:t+1],GOLD,3.6,halo=1.6)
            if r['plan']:path(route[t:h+1],BLUE,1.8,halo=.8)
            path(route[h:],col,2.3,halo=1.45)
        else:path(route,col,2.3,halo=1.3)
        path(r['ref'],INK,1,(2.5,3.2),.66)
        point(route[0],DARK,3.2)
        if r['alarm'] and t<len(route):
            point(route[t],RUST,3.5)
            if r['plan'] and label!='A':
                u,v=xy(route[h])
                a,b=r['yaw']
                self.poly([(u+9*a,v+9*b),(u-4*a-4.8*b,v-4*b+4.8*a),(u-1.8*a,v-1.8*b),
                           (u-4*a+4.8*b,v-4*b-4.8*a)],WHITE,1.1,fill=BLUE)
        u,v=xy(r['goal'])
        self.rect(u-4.8,v-4.8,9.6,9.6,WHITE)
        self.rect(u-4,v-4,8,8,INK)
        self.rect(u-1.9,v-1.9,3.8,3.8,WHITE)
        u,v=xy(route[-1])
        self.circle(u,v,4.1,WHITE,col,1.6)
        if math.dist((u,v),xy(r['goal']))<4:self.circle(u,v,1.4,INK,INK,.25)
        meters=1 if side<10 else 2 if side<23 else 5
        size=meters*L/side
        self.rect(x+5,y+L-18,12+size+22,14,WHITE)
        self.line(x+10,y+L-11,x+10+size,y+L-11,INK,1.4)
        self.text(x+15+size,y+L-16,str(meters)+' m',7.5,INK,font='Reg')

    def graph(self,x,y,w,h,arr,lo,hi,length,gates):
        self.rect(x,y,w,h,FOG)
        xx=lambda z:x+w*z/max(1,length)
        yy=lambda z:y+h-(z-lo)*h/(hi-lo)
        for v,s in gates:
            self.poly([(x,yy(v)),(x+w,yy(v))],RUST,.85,(3,3))
        for seq,col,thick in arr:
            pts=[(xx(i),yy(z)) for i,z in seq]
            self.poly(pts,col,thick)
            if len(pts)<23:
                for i,j in pts:self.circle(i,j,1.51,col,col,0)
        self.line(x,y+h,x+w,y+h)
        self.text(x,y+h+2,'0',7.3,DIM,font='Reg')
        self.text(x+w,y+h+2,str(length),7.3,DIM,False,'right',font='Reg')

    def curves(self,r,x,y,L):
        q=r['variants'][r['selected']]
        N=q['steps']
        d=r['deviations']
        self.rect(x,y,L,L,WHITE)
        self.text(x,y+6,'到参考折线的三维距离',10.2,INK,True)
        self.text(x+L,y+6,f'最大 {max(d):.2f} m',9.1,RUST,True,'right')
        self.graph(x,y+27,L,60,[(list(enumerate(d)),TEAL,1.35)],0,max(1.4,max(d)*1.07),N,[(1,'')])
        self.text(x,y+107,'横轴为动作步，虚线为离线判据 1 米。',8.7,DIM)
        self.text(x,y+136,'在参考折线上的投影进度',10.2,INK,True)
        total=sum(math.dist(p,q) for p,q in zip(r['ref'],r['ref'][1:]))
        self.text(x+L,y+136,f'全长 {total:.2f} m',9.1,BLUE,True,'right')
        self.graph(x,y+158,L,54,[(list(enumerate(r['progress'])),BLUE,1.4)],0,max(1,total),N,[])
        self.text(x,y+231,'就近投影，折返、交叉和跨层可使进度跳变。',8.7,DIM)

    def detail_head(self,r,n):
        tag,col=flag(r)
        k=r['selected']
        self.heading(f"第 {n+1} / 100 题     ·     {r['scene']}     ·     seed 100",
                     f"{r['eid']}   {MODE[k]}   {tag}")
        self.text(X,55,'#'+r['eid'],19.5,INK,True,font='Reg')
        self.text(X+99,55,MODE[k],18,INK,True)
        self.text(R,59,tag,14.5,col,True,'right')
        en=' '.join(r['game'].split())
        font=9.6
        while len(list(lines(en,font,LEN,'Reg')))>3:font-=.15
        for i,phrase in enumerate(lines(en,font,LEN,'Reg')):
            self.text(X,91+12*i,phrase,font,INK,font='Reg')
        off=91+12*(i+1)+4
        sz=9.7
        while len(list(lines(r['zh'],sz,LEN)))>2:sz-=.1
        self.para(r['zh'],y=off,size=sz,lh=13,color=DIM)
        assert off+13*len(list(lines(r['zh'],sz,LEN)))<=161
        y=188
        L=246
        rhs=R-L
        self.text(X,166,'实走    /    '+k+'  '+LABEL[k],10.7,TEAL,True)
        self.map(r,k,X,y,L)
        other=('H' if k=='C' else 'C') if r['plan'] else 'A' if r['alarm'] else None
        if self.preview and other and other not in r['variants']:other='A'
        if other:
            self.text(rhs,166,('同点复跑' if other!='A' else '原生对照')+'    /    '+other+'  '+LABEL[other],10.7,PURPLE,True)
            self.map(r,other,rhs,y,L)
        else:
            self.text(rhs,166,'沿实走轨迹复算',10.7,BLUE,True)
            self.curves(r,rhs,y,L)
        legend=[('参考线',INK,(2,2))]
        if r['alarm']:legend.append(('报警前',GOLD,()))
        if r['plan']:legend.append(('反走',BLUE,()))
        legend.append(('实际',TEAL,()))
        if other:legend.append(('对照',PURPLE,()))
        for i,(name,col,dash) in enumerate(legend):
            x=X+60*i
            self.poly([(x,449),(x+14,449)],col,1.6,dash)
            self.text(x+18,443,name,8.6,DIM)
        self.text(R,443,'多层平面投影，省略底图' if r['multiple'] else '白色为交还层可行区域' if r['alarm'] else '白色为末位置所在层可行区域',8.6,DIM,False,'right')
        symbol='深点为起点，空方框为目标，圆环为末位置。'
        if r['alarm']:symbol+='橙红点为报警处。'
        if r['plan']:symbol+='蓝色箭头指交还朝向。'
        if r['multiple']:symbol+='不同楼层可重叠。'
        self.text(X,460,symbol,8.7,DIM)


    def detail_foot(self,r,n):
        k=r['selected']
        q=r['variants'][k]
        t,h=r['t'],r['h']
        self.line(X,481,R,481)
        self.text(X,491,'监控',10.5,DARK,True)
        a=r['checks']
        peak=max((r[2] for r in a),default=None)
        self.text(X+39,492,f"{len(a)} 次检查   |   "+(f"均值峰值 {peak:.2f}" if a else '未调用'),9.1,DIM)
        self.text(R,491,f"全程 {r['seconds']:.1f} 秒，其中监控 {r['monitor']:.1f} 秒",9.4,DIM,False,'right')
        self.graph(X,514,225,47,[([(v[0],v[1]) for v in a],MUTE,.8),
              ([(v[0],v[2]) for v in a],BLUE,1.5)],self.risk_low,self.risk_high,t,[(2.54,'')])
        self.text(X+112,564,'动作步',7.8,DIM,False,'center')
        self.text(X,580,'灰为单次分，蓝为至多三次均值，虚线为 2.54。',8.35,DIM)
        x=X+243
        if r['alarm']:
            loc,post=r['at'],r['after']
            self.text(x,512,pred(r),10.2,TEAL if pred(r)=='回线后仍需导航' else INK,True)
            self.text(R,512,('转角 '+str(r['beta'])+'°') if r['plan'] else '无外部位移',9.4,DIM,False,'right')
            self.cell(x,531,R-x,f"报警第 {t} 步   /   外部执行 {h-t} 步   /   交还第 {h} 步",9.4,INK)
            self.cell(x,548,R-x,f"距参考线从 {loc['route']:.2f} 到 {post['route']:.2f} 米，距目标 {post['goal']:.2f} 米。",9.3,DIM)
            slots=r['variants'].get('H',{}).get('slots')
            line='H 的帧号为 '+'  '.join(map(str,slots)) if slots else '原地重启只读当前观察和原指令。'
            self.cell(x,565,R-x,line,9.4,DIM)
            if r['plan']:
                num=sum(s>t for s in slots)
                self.cell(x,582,R-x,f"八帧中有 {num} 帧来自反走过程。R 在八个槽中重复第 {h} 帧。",8.7,DIM)
        else:
            self.text(x,512,'未触发接管',10.3,DARK,True)
            self.cell(x,531,R-x,('从未离参考线超过 1 米。' if r['first_off'] is None else
                      f"第 {r['first_off']} 步首次距参考线超过 1 米。"),9.5,INK)
            self.cell(x,548,R-x,f"最近距目标 {r['minimum']:.2f} 米，最终距目标 {q['goal']:.2f} 米。",9.5,DIM)
            self.cell(x,565,R-x,f"实际轨迹高差 {r['span']:.2f} 米。",9.5,DIM)
            same=q['actions']==r['variants']['A']['actions']
            self.cell(x,582,R-x,'两次的动作序列逐步相同。' if same else '两次未干预轨迹有差异，不能归因于接管。',8.9,DIM)
        colspec=[('专家输入',116),('结局',52),('SPL',51),('步数',44),('余距 m',62),('停下',42),
                 ('接续动作' if r['alarm'] else '末段动作',142)]
        self.rect(X,610,LEN,22,DARK)
        labels=list(dict.fromkeys(['A',k]+[j for j in 'CHR' if j in r['variants']]))
        for i in range(-1,len(labels)):
            y=610+(i+1)*22
            x=X
            if i<0:
                values=[v[0] for v in colspec]
            else:
                m=labels[i]
                v=r['variants'][m]
                name=m+'  '+LABEL[m]+('  · 实走' if m==k else '')
                step=h if m!='A' else t
                piece=v['actions'][step:step+12] if r['alarm'] else v['actions'][-12:]
                values=[name,metric(v),f"{v['spl']:.4f}",v['steps'],f"{v['goal']:.2f}",'是' if v['stop'] else '否',piece]
                if k==m:self.rect(X,y,LEN,22,MIST)
                elif i%2==0:self.rect(X,y,LEN,22,FOG)
            for j,(title,w) in enumerate(colspec):
                f='CN' if i<0 or j in (0,1,5) else 'Reg'
                c=WHITE if i<0 else TEAL if m==k else INK
                self.cell(x+5,y+5.2,w-10,values[j],8.8 if j!=6 or i<0 else 8.4,c,i<0 or m==k,
                          'left' if j in (0,6) else 'right',f)
                x+=w
        end=632+22*len(labels)
        self.line(X,end,R,end)
        if not r['alarm']:
            self.text(X,675,'无干预时，实际轨迹没有第二个交还分支。',10.3,TEAL,True)
            self.text(X,695,'此处展示同一任务在两次独立实跑中的原生表现，逐步比较结果见监控栏。',9.25,DIM)
        elif not r['plan']:
            self.text(X,691,'报警后原地重启，此时没有执行反走动作，不参与 C、H、R 比较。',9.3,DIM)
        self.text(X,732,('A 从报警时刻、其他输入从交还起，最多列前 12 步。' if r['alarm'] else '表中列最后 12 步。')+
                   'F 前进，L 左转，R 右转，S 停止。',8.8,DIM)
        note='余距按导航网格测地距离计算。动作预算 500 步，包含纠偏动作。成功条件以未舍入的原值为准。'
        self.text(X,751,note,8.8,DIM)
        if r['alarm'] and not r['aligned']:
            self.text(X,771,'原生与实走的报警前轨迹有差异。仅同点复跑可作交还输入对照。',8.85,RUST)
        elif r.get('follow'):
            f=r['follow']
            first=f[k]['new_at']
            detail=('第 '+str(first)+' 步比原先最远处多走了至少 1 米。' if first else '之后未在线内超过原先最远处 1 米。')
            self.cell(X,771,LEN,f"交还时落后已到最远处 {f['backlog']:.2f} 米。"+('交还后'+detail if first else detail),8.85,TEAL,True)
        else:self.text(X,771,'英文为原指令，中文仅供查阅。几何与终局数据对决策不可见。',8.85,DIM)
        self.footer(n)

    def render(self):
        self.front()
        for i in range(4):self.index(i)
        for n,r in enumerate(self.records):
            self.detail_head(r,n)
            self.detail_foot(r,n)
        self.canvas.save()
        target=(RESULT/'preview.pdf') if self.preview else (PROJECT/'OpenNav100_cases.pdf')
        with fitz.open(stream=self.buffer.getvalue(),filetype='pdf') as doc:
            assert self.number==len(doc)==105
            for page,rect,to in self.links:
                doc[page-1].insert_link(dict(kind=fitz.LINK_GOTO,page=to-1,to=fitz.Point(0,0),**{'from':rect}))
            doc.set_toc(self.headings)
            doc.set_metadata(dict(doc.metadata,creationDate='D:20261227000000Z',modDate='D:20261227000000Z'))
            doc.save(target,garbage=4,deflate=True)
        with fitz.open(target) as doc:
            assert len(doc)==105 and len(doc.get_toc())==105
            links=[v for p in doc for v in p.get_links()]
            assert len(links)==len(self.links)
            assert all(0<=v['page']<len(doc) for v in links)
            assert {q['page'] for q in links}==set(range(105))
            for k,r in enumerate(self.records):
                text=doc[5+k].get_text()
                assert '#'+r['eid'] in text and r['scene'] in text
                for q in r['variants'].values():assert f"{q['spl']:.4f}" in text
        print('output',target,'pages',self.number,'links',len(self.links),
              'notices',self.notes[:5],'missing',self.missing,'min size',min(self.widths))
        assert not self.notes and not self.missing and min(self.widths)[0]>=7.4

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--preview',action='store_true')
    preview=p.parse_args().preview
    src=RESULT/('preview' if preview else 'atlas')
    Pages(read(src/'paths.json'),src,preview).render()
