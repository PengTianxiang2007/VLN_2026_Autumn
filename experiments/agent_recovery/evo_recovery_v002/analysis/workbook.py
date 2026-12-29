"""A local XLSX companion to the paired tables. Uses cached cell values as well as formulas."""
import argparse
import csv
from datetime import datetime
import os
import sys
from collections import defaultdict,Counter
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name
from ledger import HERE,PROJECT,WORK,EARLY,FULL,build,path

INK='#183447'
DARK='#112B3E'
MUTED='#456373'
GREEN='#006D60'
BLUE='#245A91'
RED='#AC451E'
LIGHT='#E7F5F0'
COLD='#EBF2F9'
WARM='#FCEFE8'
PALE='#F2F6F8'
WHITE='#FFFFFF'
FMT={'p':'0.0%','s':'0.0000','i':'0','t':'#,##0.00','pp':'+0.0%;-0.0%;0.0%',
     'ds':'+0.0000;-0.0000;0.0000','e':'0.000000','d':'+0;-0;0','x':'General'}

def columns(s):
    return [tuple(x.split('/')) for x in s.split()]

GROUP=columns("""
code/组别/x/22 label/方式/x/17 cohort/任务集/x/18 method/协议/x/25
n/题数/i/10 buildings/建筑/i/10 base_s/原成功/i/12 base_sr/原SR/p/12 base_spl/原SPL/s/12
success/现成功/i/12 sr/现SR/p/12 spl/现SPL/s/12 won/救回/i/10 lost/损失/i/10
delta/SR差/pp/12 delta_spl/SPL差/ds/13 takeovers/接管数/i/12 physical/有移动/i/12
total_moves/外部总步/i/14 total_time/接管总秒/t/15 med/中位秒/t/12 p90/P90秒/t/12
sol_sr/Sol全程SR/p/15 sol_spl/Sol全程SPL/s/16 steps/平均步/t/12 original_steps/原平均步/t/13
expert/专家调用/t/13 monitor/判别调用/t/13 runtime/执行秒/t/12 diag_calls/对照调用/t/14 wall/实验秒/t/12
source/逐题表相对路径/x/53
""")

DETAIL=columns("""
code/组别/x/23 scene/建筑/x/16 eid/题号/i/12 seed/种子/i/9 outcome/结局/x/10
baseline/原成功/i/12 base_spl/原SPL/s/12 chosen/现成功/i/12 spl/现SPL/s/12
takeovers/接管数/i/11 moves_once/本次步/i/12 moves/累计步/i/12 elapsed/接管秒/t/13 how/计时方式/x/19
decision/选择或动作/x/30 sol_full/Sol成功/i/13 sol_spl/Sol全程SPL/s/16 sol_moves/Sol外部步/i/14 sol_seconds/Sol秒/t/13
steps/总动作/i/12 original_steps/原动作/i/12 expert/专家调用/i/13 monitor/判别调用/i/13 runtime/执行秒/t/13
diag_calls/对照调用/i/13 wall/实验秒/t/13 label/方式/x/17 method/协议/x/25 cohort/任务集/x/18
source/逐题表相对路径/x/54 lookup/查找键/x/40
""")
YAW=[('code','组别','x','18'),('scene','建筑','x','16'),('eid','题号','i','11'),('seed','种子','i','9'),
     ('native','原成功','i','11'),('native_spl','原SPL','s','12')]
for view,title in [('aligned','正'),('side','侧')]:
    for arm,label in [('original','冷启'),('history','历史'),('repeat','重复')]:
        for end,t in [('',label),('_spl',label+'SPL')]:
            YAW.append((view+'_'+arm+end,title+t,'s' if end else 'i','16' if end else '12'))
YAW+=columns('aligned_delta/正差/d/10 side_delta/侧差/d/10 interaction/交互/d/11')
EFFECTS=columns('group/统计组别/x/30 contrast/对比/x/42 n/题数/i/10 buildings/建筑/i/10 positive/正值/i/10 negative/负值/i/10 ties/相同/i/10 delta/效应/pp/13 delta_spl/SPL差/ds/14 p_building/整楼p/e/14 p_building_holm/楼Holm/e/14 p_task/逐题p/e/14 p_task_holm/题Holm/e/14 family/校正组/x/27')

def yaw_rows(final):
    tables=[('13',None,'paired.csv'),('41','asena','paired.csv')]
    if final:tables.extend([('43','replica','paired.csv'),('52','r2r','r2r_paired.csv'),('52','rxr','rxr_paired.csv'),
                            ('54','recipient','paired.csv')])
    out=[]
    for n,part,filename in tables:
        with (path(n)/filename).open() as f:
            for r in csv.DictReader(f):
                new={k:(r[k] if k=='scene' else float(r[k])) for k,_,_,_ in YAW[1:-3]}
                new['code']=n+'/'+(part or r['src'])
                for v in ('aligned','side'):new[v+'_delta']=new[v+'_history']-new[v+'_original']
                new['interaction']=new['aligned_delta']-new['side_delta']
                out.append(new)
    return out

def effects():
    with (PROJECT/'audit/effects.csv').open() as f:
        ans=[]
        for r in csv.DictReader(f):
            v={k:(x if k in ['group','contrast','family'] else float(x) if x else None) for k,x in r.items()}
            v['delta']=v['delta_pp']/100
            ans.append(v)
        return ans

class Book:
    def __init__(self,output):
        self.book=xlsxwriter.Workbook(str(output),{'strings_to_formulas':False,'strings_to_urls':False})
        self.book.set_properties({'title':'EvoRecoveryNav | 配对成绩与交还开销','author':'EvoRecoveryNav',
                                  'created':datetime(2026,12,27)})
        self.cache={}
        self.tabs={}
        for k in ('查一题','按组汇总','逐题','朝向干预','统计检验','口径'):
            page=self.book.add_worksheet(k)
            self.tabs[k]=page
            page.hide_gridlines(2)
            page.set_landscape()
            page.fit_to_pages(1,0)
            page.set_margins(.23,.23,.4,.35)
            page.set_header('&L EVORECOVERYNAV&R'+k)
            page.set_footer('&L R2R-CE    /    RxR-CE   ·   seed 100&R&P    /    &N')
            page.set_tab_color(GREEN if k in ('查一题','按组汇总') else BLUE if k in ('逐题','朝向干预') else MUTED)
    def style(self,c=INK,bg=WHITE,size=10,bold=False,align='left',form='x',wrap=False):
        key=(c,bg,size,bold,align,form,wrap)
        if key not in self.cache:
            self.cache[key]=self.book.add_format(dict(font_name='Microsoft YaHei',font_size=size,
                font_color=c,bg_color=bg,bold=bold,align=align,valign='vcenter',
                num_format=FMT[form],indent=0 if align=='center' else 1,text_wrap=wrap))
        return self.cache[key]
    def top(self,w,title,note,end):
        w.set_row(0,35)
        w.set_row(1,30)
        w.merge_range(0,0,0,end,title,self.style(WHITE,DARK,15,True))
        w.merge_range(1,0,1,end,note,self.style(MUTED,PALE,10,False,wrap=True))
    def data(self,tab,cols,title,note,rows,locked,tinted):
        w=self.tabs[tab]
        w.set_zoom(88)
        end=len(cols)-1
        self.top(w,title,note,min(12,end))
        w.set_row(2,25)
        w.freeze_panes(3,locked)
        w.repeat_rows(0,2)
        w.repeat_columns(0,locked-1)
        for j,(key,head,kind,wid) in enumerate(cols):
            colour=tinted.get(key,INK)
            w.set_column(j,j,float(wid),None,{'hidden':True} if key=='lookup' else {})
            w.write(2,j,head,self.style(WHITE,colour,10,True))
        w.autofilter(2,0,len(rows)+2,end)
        for i,r in enumerate(rows,3):
            w.set_row(i,19.5)
            for j,(key,head,kind,wid) in enumerate(cols):
                v=r[key]
                hue=tinted.get(key,INK)
                bg={BLUE:COLD,GREEN:LIGHT,RED:WARM}.get(hue,PALE if i%2==0 else WHITE)
                if key=='outcome' and v in ('救回','损失'):
                    hue,bg=(GREEN,LIGHT) if v=='救回' else (RED,WARM)
                if key in ('delta','interaction','delta_spl','side_delta','aligned_delta') and v:
                    hue,bg=(GREEN,LIGHT) if v>0 else (RED,WARM)
                if kind=='i' and v is not None:v=int(v)
                fmt=self.style(hue,bg,10,key in ('outcome','delta','interaction','code'),
                               'left' if kind=='x' else 'right',kind)
                if tab=='朝向干预' and key in ('aligned_delta','side_delta','interaction'):
                    k=i+1
                    body={'aligned_delta':f'=I{k}-G{k}','side_delta':f'=O{k}-M{k}',
                          'interaction':f'=S{k}-T{k}'}[key]
                    w.write_formula(i,j,body,fmt,v)
                else:w.write(i,j,v,fmt)
        return w
    def goto(self,w,row,col,tab,description):
        w.write_url(row,col,"internal:'"+tab+"'!A1",self.style(WHITE,GREEN,10,True,'center'),description)
    def lookup(self,cases,groups,final):
        w=self.tabs['查一题']
        self.top(w,'EvoRecoveryNav    /    从一组成绩查到一道题','更改下方两处蓝色单元格。按组别与题号精确匹配，种子固定为 100。每行最多接管一次。',7)
        w.set_zoom(92)
        w.set_column(0,7,17)
        for i in range(2,23):w.set_row(i,25)
        tab='55/open' if final else '36/open'
        number='447'
        g,=[q for q in groups if q['code']==tab]
        r,=[q for q in cases if q['code']==tab and q['eid']==number]
        tag=self.style(MUTED,PALE,10,True)
        field=self.style(WHITE,BLUE,12,True,'center')
        w.write('A4','实验与组别',tag)
        w.merge_range('B4:D4',tab,field)
        w.write('E4','任务题号',tag)
        w.write_number('F4',int(number),field)
        w.write('G4','种子',tag)
        w.write('H4',100,self.style(INK,WHITE,11,True,'center'))
        self.book.define_name('Cohorts',f"='按组汇总'!$A$4:$A${len(groups)+3}")
        w.data_validation('B4',{'validate':'list','source':'=Cohorts','input_title':'选择已有分组',
                                'input_message':'与逐题表第一列对应。'})
        w.data_validation('F4',{'validate':'integer','criteria':'>=','value':0})
        def find(what,label,where,key,t='x',b=False):
            detail=what=='逐题'
            cols,rows,init,ref=(DETAIL,cases,r,'$B$4&"|"&$F$4') if detail else (GROUP,groups,g,'$B$4')
            letters={v[0]:xl_col_to_name(i) for i,v in enumerate(cols)}
            def rng(k):
                col=letters[k]
                return f"'{what}'!${col}$4:${col}${len(rows)+3}"
            got=f"INDEX({rng(key)},MATCH({ref},{rng('lookup' if detail else 'code')},0))"
            s=f'=IFERROR(IF(ISBLANK({got}),"—",{got}),"无此题")'
            value=init[key]
            if value is None:value='—'
            x,y=where
            w.write(x,y,label,tag)
            w.write_formula(x,y+1,s,self.style(GREEN if b else INK,LIGHT if b else WHITE,
                            11 if b else 10.5,b,'center',t),value)
        def banner(row,text):
            w.merge_range(row-1,0,row-1,7,text,self.style(WHITE,INK,11,True))
        banner(6,'01    同一任务')
        for j,(label,key,kind) in enumerate([('建筑','scene','x'),('结局','outcome','x'),('原成功','baseline','i'),
                ('现成功','chosen','i'),('原 SPL','base_spl','s'),('现 SPL','spl','s'),('接管次数','takeovers','i'),
                ('外部步数','moves','i'),('接管秒数','elapsed','t'),('总动作','steps','i'),('Sol 成功','sol_full','i'),
                ('Sol SPL','sol_spl','s')]):
            find('逐题',label,(6+j//4,2*(j%4)),key,kind,j in (1,3,5))
        banner(11,'02    同一组别    /    失败样本计入平均 SPL')
        for j,(label,key,kind) in enumerate([('题数','n','i'),('建筑数','buildings','i'),('原成功数','base_s','i'),
                ('现成功数','success','i'),('原 SR','base_sr','p'),('现 SR','sr','p'),('原 SPL','base_spl','s'),('现 SPL','spl','s'),
                ('救回','won','i'),('损失','lost','i'),('SR 差','delta','pp'),('SPL 差','delta_spl','ds')]):
            find('按组汇总',label,(11+j//4,2*(j%4)),key,kind,j in (3,5,7,10,11))
        banner(16,'03    阅读提示')
        for j,t in enumerate(['显示「无此题」时，该题号不在所选组内。破折号表示未测量或不适用。空白的 Sol 列未计入汇总。',
                '相同题号可能出现在多项研究里。按组内同题、同种子作比较。每种朝向单列，不能相加当成独立任务。',
                '查一题按完整表查找。筛选和排序不改变本页分母。打开其他工作表可以逐楼核对救回、损失和动作成本。']):
            w.merge_range(j+16,0,j+16,7,t,self.style(MUTED,PALE if j%2==0 else WHITE,10))
        for j,name in enumerate(['按组汇总','逐题','朝向干预','统计检验','口径']):
            self.goto(w,20,j,name,'查看'+name)
        w.set_row(20,27)
        w.print_area('A1:H21')
        w.activate()

    def glossary(self):
        w=self.tabs['口径']
        w.set_column('A:A',22);w.set_column('B:G',18)
        self.top(w,'阅读口径    /    EvoRecoveryNav','统计来自已开分的逐题记录。每个表的测量范围不同，指标空白处不参与计算。',6)
        for i,(k,txt) in enumerate([
          ('选择实验','先选实验编号与样本分组，后选题号。可在逐题表使用筛选，按组别、楼、成败及接管情况看个例。搜索按相同题号与组别精确匹配。'),
          ('原版与当前版','原版始终从任务起点执行。当前是该实验先提交的策略或预先指定的固定分支。SR 为成功比例，平均 SPL 包括全部失败，逐条看是 0 或 1 与路径效率。'),
          ('怎样解读差值','同题原版失败、当前成功称救回。反向为损失。差值一律按当前减原版。受控助手可查标注路线，这类救回同时含物理纠偏的作用。'),
          ('整程与条件','36、45、51、55 各自独立运行。56、57 复用 36 的结果。43、52 至 54 使用受控纠偏。60 外测复用 52 至 55，补跑仅计反走开始后的耗时。训练组单列。'),
          ('开发与回放','12、17 记录从起点执行的选择。29、40、31b、39 复用已有原始报警数据。40 单列固定方案 V，目的是对照有无必要多转若干步。'),
          ('接管步数','前进、旋转均在 500 步预算内。单次交还使本次步数与累计相同。原地重启计 1 次、0 步。放行计 0 次，本次步数与接管耗时空白，累计步数为 0。'),
          ('接管耗时','从接受外部控制到任务评分，包含交还后专家继续导航的时间。受控实验用介入点开始的重放计时。31b 的部分时间来自等价重用估计，已标明。中位数与 P90 只在实际接管题上计。'),
          ('整程成本','执行秒指选定轨迹实测时间。36 用原生前缀、决策和实走耗时之和。受控回归使用含动作重放的耗时。不同协议、机器负载不同，不能直接给出加速比。'),
          ('额外成本','实验秒包含同一运行中补作的对照，已包含相应执行部分，不重复相加。旧运行中另购的对照、独立原生重测、加载及排队不一定包含。技术失败或重试在各实验原表和运行日志中另记。'),
          ('调用次数','专家调用指实际需要生成动作的次数，判别调用含额外复判，停止复核的提案归专家调用。对照调用只报该表中单独记录的额外专家生成。同一物理分支被多个策略选中时可能只执行一次。'),
          ('缺失项','Sol 完全接管的同协议逐题记录不足，四列留空。旧版多次接管、未完成的 G0 和不同的历史运行不能补齐。原始资料见对应实验目录和工作日志。'),
          ('朝向干预','正、侧表示与路线对齐及偏转 90°。冷启只看当前，历史增加 8 个早期观测槽，重复填 8 张当前图。正差和侧差都按历史减冷启。交互为正差再减侧差，范围是 −2 至 +2。'),
          ('显著性与重叠','逐题和整栋楼的双侧符号翻转分别报告。多组校正只在列出的同一校正组内。探索性多重比较不能当作独立验证。不同实验复用同一批轨迹，不能相加。'),
          ('样本范围','open 是 OpenNav 开发基准，transfer 和 holdout 各是另外一组验证任务。r2r、rxr 标记保留组，训练时与这些建筑隔离。历史工作曾接触部分验证建筑与同路线其他指令。'),
          ('来源','表末相对路径从 experiments/agent_recovery/evo_recovery_v002 读起。统计检验来自 EvoRecoveryNav/audit，标准库的 verify.py 可以无模型复算。')],2):
            w.set_row(i,44)
            w.write(i,0,k,self.style(GREEN,LIGHT,10,True))
            w.merge_range(i,1,i,6,txt,self.style(INK,PALE if i%2==0 else WHITE,10,wrap=True))
        self.goto(w,18,0,'查一题','返回查一题')

    def fill(self,cases,groups,final):
        for r in cases:
            r['lookup']=r['code']+'|'+str(int(r['eid']))
        assert len({q['lookup'] for q in cases})==len(cases)
        self.lookup(cases,groups,final)
        palette=lambda cold,warm,extra='':{**dict.fromkeys(cold.split(),BLUE),**dict.fromkeys(warm.split(),GREEN),
                                     **dict.fromkeys(extra.split(),RED)}
        self.data('按组汇总',GROUP,'01    各实验选择与原版的成对结果',
            '每行一个分组。百分数差值以百分点解读。耗时单位为秒，均值分母为全组，接管中位时间和 P90 的分母只含接管题。',
            groups,2,palette('base_s base_sr base_spl','success sr spl won','lost'))
        self.data('逐题',DETAIL,'02    逐题开销与结局',
            '用组别和题号查找。原地接管记 0 步，放行不计算接管秒数。Sol 完全接管缺少同协议对照，保留空列。',
            cases,3,palette('baseline base_spl','chosen spl'))
        self.data('朝向干预',YAW,'03    真实偏离后，六种交还条件的配对',
            '每个任务占一行，六个结局按同一物理回归轨迹配对。13 和 41 是最初两位专家的干预，43 和 52 是界面策略的验证。',
            yaw_rows(final),3,palette('aligned_original aligned_history aligned_repeat','side_original side_history side_repeat'))
        self.data('统计检验',EFFECTS,'04    离线复核包中的实验对比',
            '交互按每题做差后再汇总。正负值不能一概解释为救回和损失。整楼 p 值优先，Holm 只校正列出的对比家族。',
            effects(),2,palette('p_task p_task_holm','p_building p_building_holm'))
        self.glossary()
        self.book.close()

def check(file,cases,groups,final):
    from openpyxl import load_workbook
    book=load_workbook(file,read_only=True,data_only=True)
    view=book['查一题']
    target=next(q for q in cases if q['code']==('55/open' if final else '36/open') and q['eid']=='447')
    assert book['逐题'].max_row==len(cases)+3 and book['按组汇总'].max_row==len(groups)+3
    assert view['B4'].value==target['code'] and view['F4'].value==447
    assert view['H7'].value==target['chosen'] and view['D8'].value==target['spl'] and view['H9'].value=='—'
    sh=book['朝向干预']
    sample=[r for r in sh.iter_rows(min_row=4,values_only=True) if r[0]=='13/new']
    assert len(sample)==41 and sum(r[20] for r in sample)==19
    print(len(cases),'records,',len(groups),'groups,',sh.max_row-3,'orientation pairs,',
          book['统计检验'].max_row-3,'contrasts.',file.stat().st_size,'bytes')
    book.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--final',action='store_true')
    opt=p.parse_args()
    rows,groups=build(FULL if opt.final else EARLY)
    out=PROJECT/'EvoRecoveryNav.xlsx'
    tmp=WORK/'ledger.xlsx'
    WORK.mkdir(exist_ok=True,parents=True)
    Book(tmp).fill(rows,groups,opt.final)
    check(tmp,rows,groups,opt.final)
    new=out.with_suffix('.xlsx.part')
    new.write_bytes(tmp.read_bytes())
    new.replace(out)
