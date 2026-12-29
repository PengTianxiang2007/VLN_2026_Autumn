"""Clickable research index. Keep study order and figure numbering stable."""
from layout import *

# A short label links to the corresponding study. Page order may grow at build time.
SECTIONS=[
    ('从论文到实验',('literature','五篇论文'),('neighbors','最接近的工作'),('old_runs','已有系统')),
    ('交还的因果对照',('case','真实个案'),('interactions','朝向与输入'),('turning','只转向')),
    ('历史从哪里起效',('first_action','首动作'),('initial','固定首批'),('stopping','到站后')),
    ('进度与语言',('language','早晚换位'),('semantics','偏航后换位'),('suffix','自动截断')),
    ('偏航与纠偏',('alarms','何时报警'),('selectivity','误伤'),('natural','自行回线')),
    ('反馈改变什么',('input_rule','八个计数'),('split','收益上限'),('opportunity','翻转下界')),
    ('交还条件的迁移',('training','学习分界'),('transfer','外测'),('angle_test','学习朝向')),
    ('端到端证据',('deployment','从头实走'),('beyond','超越旧进度'),('retry','同题重试')),
]

def reading(d,pages,sections=SECTIONS):
    loc={fn.__name__:i+2 for i,fn in enumerate(pages)}
    assert len(loc)==len(pages), 'Use unique function names for page anchors'
    d.page('阅读导引   /   点击条目跳页','回到路线上，专家还知道下一步吗？',
        '机器人偏航后，外部系统把它送回同一个位置。朝向、给它看的历史和它要继续执行的那一段指令，可能分别改变结果。我们把这三件事拆开，再检查闭环经验能否改善下一次交还。',cover=True)
    d.links=[]
    d.text(X,d.top,'先区分三个问题',13,DARK,True)
    d.top+=26
    size=(LEN-14)/3
    for j,(short,detail) in enumerate([
        ('物理回线','偏离参考线超过一米后，能否靠真实动作回到一米以内？'),
        ('专家接续','返回时仍需前进，专家能否超过曾经走到的地方，最后停对？'),
        ('经验更新','同样的报警、动作预算和重试机会，使用新经验能多解几题？')]):
        pos=X+j*(size+7)
        d.rect(pos,d.top,size,98,MIST if j==1 else FOG)
        d.text(pos+11,d.top+9,'0'+str(j+1),9,TEAL,True,font='Bd')
        d.text(pos+11,d.top+25,short,12,DARK,True)
        txt=list(lines(detail,9.65,size-22))
        assert len(txt)<=3
        for i,ln in enumerate(txt):d.text(pos+11,d.top+43+14*i,ln,9.65,DIM)
    d.top+=115
    d.h('按研究问题找证据')
    d.caption('下列条目可直接跳到相应的图表和对照。点击每页页脚返回本页。完整目录见 PDF 书签。')
    row=min(40.,(675-d.top)/len(sections))
    assert row>=28
    for k,(title,*targets) in enumerate(sections):
        d.rect(X,d.top,LEN,row,WHITE if k%2 else FOG)
        d.text(X+7,d.top+row/2-6.7,title,10.6,INK,True)
        w=(LEN-121)/len(targets)
        for j,(fn,tag) in enumerate(targets):
            x=X+121+w*j
            dest=loc[fn]
            d.text(x,d.top+row/2-6.6,tag,10,TEAL,False)
            d.text(x+w-13,d.top+row/2-5.2,f'{dest:02d}',8.8,TEAL,True,'right','Bd')
            d.links.append((0,fitz.Rect(x-4,d.top+1,x+w-6,d.top+row-2),dest-1))
        d.top+=row
    d.line(X,d.top,R,d.top)
    d.top+=14
    d.note('如何读下文的分母',
        '一条指令在两个视角有两次终局，推断时仍按同一道题配对。受控交还需要参考路线。整程测试从起点开始，未报警、无可行回退、误伤和失败均保留。所有 SPL 含失败零分。同一批任务可能出现在多个诊断中。',warn=True)


def add_links(doc,d):
    if not getattr(d,'links',None):return
    for i in range(1,len(doc)):
        d.links.append((i,fitz.Rect(X,H-47,X+183,H-17),0))
    for i,b,j in d.links:
        doc[i].insert_link(dict(kind=fitz.LINK_GOTO,**{'from':b},page=j,to=fitz.Point(0,0)))
