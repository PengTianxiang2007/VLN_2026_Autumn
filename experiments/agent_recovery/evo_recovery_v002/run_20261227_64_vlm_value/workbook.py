"""Review workbook. Rows use canonical episode IDs. Presentation only, no policy imports."""
from prepare import HERE,read
from verify import records
import xlsxwriter as xw
from datetime import datetime

LABELS={'A':'原版 StreamVLN','B':'机械回退，冷启动','C':'机械回退，补本任务历史','D':'V2 主动恢复'}
def kind(r):
    return '拟停' if r['stop']=='1' else '途中' if r['stop']=='0' else '无报警'

def decision(r):
    if not r['D_first']: return '无报警'
    if r['D_first']=='A':return '先放行，后接管' if int(r['D_takeovers']) else '全程放行'
    return '首警即接管'

def rescue(r):
    if r['D_only']=='1':return '仅 D 成功'
    if r['ABC_only']=='1':return 'D 失败，另有成功'
    return '均失败' if r['D']=='0' else 'D 和其他组成功'

def val(x,type_=int):
    return type_(x) if x!='' else None

def cohort(rows):
    for name,method in [('全体',lambda r:True),('有报警',lambda r:r['alarm']=='1'),
                     ('无报警',lambda r:r['alarm']=='0'),('途中首警',lambda r:r['stop']=='0'),
                     ('拟停首警',lambda r:r['stop']=='1'),
                     ('D 首警即接管',lambda r:decision(r)=='首警即接管'),
                     ('D 先放行，后接管',lambda r:decision(r)=='先放行，后接管'),
                     ('D 全程放行',lambda r:decision(r)=='全程放行'),
                     ('原开发集',lambda r:r['split']=='original_dev'),('原留出集',lambda r:r['split']=='original_held')]:
        yield name,[r for r in rows if method(r)]

def subgroup(label,group):
    counts=[sum(int(r[k]) for r in group) for k in 'ABCD']
    return [label,len(group),*counts,counts[3]-counts[1],counts[3]-counts[2],
            sum(int(r['D_only']) for r in group),sum(int(r['ABC_only']) for r in group)]

def book(target):
    m=read(HERE/'summary.json')
    g=records('paired')
    geo={(r['eid'],r['arm']):r for r in records('geometry')}
    assert len(g)==100 and len(geo)==400
    wb=xw.Workbook(str(target),{'strings_to_urls':False,'strings_to_formulas':False})
    wb.set_properties(dict(title='OpenNav-100 | 固定 M192 后的主动恢复',author='EvoRecoveryNav',
                           created=datetime(2026,12,27,0,0)))
    def fmt(bg='#FFFFFF',ink='#1F3948',bold=False,size=10,align='center',num_format='General'):
        return wb.add_format(dict(font_name='Microsoft YaHei',font_size=size,font_color=ink,bg_color=bg,
                  align=align,valign='vcenter',num_format=num_format,bold=bold))
    title=fmt('#13384C','#FFFFFF',True,14,'left')
    note=fmt('#E1F2EC','#21534E',False,10,'left')
    header=fmt('#196D68','#FFFFFF',True)
    green=fmt('#D9F2E8','#076451',True)
    red=fmt('#FCEDE4','#9B3C17',True)
    kinds={'s':'General','i':'0','f':'0.0000','p':'0.0%','t':'0.0','d':'+0;-0;0','h':'0.000000','m':'0.00'}
    cells={v:[fmt(bg,num_format=f) for bg in ('#FFFFFF','#F1F6F9')] for v,f in kinds.items()}
    def new(name,label,desc,widths):
        w=wb.add_worksheet(name)
        w.hide_gridlines(2)
        w.set_tab_color('#006E66')
        w.set_zoom(90)
        w.set_landscape()
        w.fit_to_pages(1,0)
        w.repeat_rows(0,3)
        w.set_margins(.28,.28,.36,.44)
        w.set_footer('&LEvoRecoveryNav    OpenNav-100&R&P / &N')
        for i,z in enumerate(widths):w.set_column(i,i,z)
        for i,text,style,height in [(0,label,title,33),(1,desc,note,26)]:
            w.merge_range(i,0,i,len(widths)-1,'   '+text,style)
            w.set_row(i,height)
        return w
    def table(w,start,labels,types,data,freeze=1,flag=False):
        assert len(types)==len(labels)
        w.set_row(start,24)
        w.write_row(start,0,labels,header)
        for j,line in enumerate(data):
            assert len(line)==len(types)
            y=start+j+1
            w.set_row(y,21)
            for i,(x,v) in enumerate(zip(line,types)):
                style=cells[v][j%2]
                if flag and x in ('仅 D 成功','D 失败，另有成功'):
                    style=green if x=='仅 D 成功' else red
                if v=='d' and x:style=green if x>0 else red
                w.write(y,i,x,style)
        if freeze is not None:
            w.autofilter(start,0,start+len(data),len(labels)-1)
            w.freeze_panes(start+1,freeze)
    w=new('四组总览','OpenNav-100   /   报警之后，主动恢复有多大帮助？',
          '同 100 题、同 seed 100。A 与 D 取已核验的历史实跑，B 与 C 为本轮实跑。SPL 含失败。', [29,14,13,14,15,14,14,14,14,14])
    overview=[]
    for k,name in LABELS.items():
        s=m['all']['scores'][k]
        a=m['alarm']['scores'][k]
        c=m['costs'][k]
        overview.append([k+'   '+name,s['success'],s['sr'],s['spl'],a['success'],a['sr'],c['active'],c['takeovers'],c['moves'],c['probes']])
    table(w,3,['策略','成功数','SR','SPL','报警成功数','报警 SR','接管题数','接管次数','外部步数','专家试读'],
          'sipfipiiii',overview,None)
    contrasts=[]
    for k in 'BC':
        v=m['all']['D-'+k]
        contrasts.append(['D 对 '+k,v['win'],v['loss'],v['win']-v['loss'],v['delta_spl'],*v['scene_bootstrap95'],v['p_scene'],v['p_scene_holm'],v['p_episode_holm']])
    table(w,9,['主要比较','D 救回','D 损失','净增题数','SPL 差','区间下界','区间上界','楼宇 p','楼宇校正 p','逐题校正 p'],
          'siidfpphhh',contrasts,None)
    w.merge_range(12,0,12,9,'   区间按楼宇自助重采样 10,000 次计算 SR 差的 95% 区间。两组主比较按 Holm 校正。',note)
    w.set_row(12,23)
    labels=['分组','题数','A 成功','B 成功','C 成功','D 成功','D 减 B','D 减 C','仅 D 成功','仅其他成功']
    table(w,14,labels,'siiiiiddii',[subgroup(label,subset) for label,subset in cohort(g)],None)
    for i,t in enumerate(['D 的“全程放行”限发生过报警的任务。按 D 选择划分的组只作描述。各分组有交集。',
                          '原开发集和原留出集来自历史划分。仅其他成功指 A、B、C 至少一组成功且 D 失败。',
                          '该批没有同条件 Sol 完全接管成绩。逐题表的 NA 表示缺测。两种机械组的监督器也使用 VLM。']):
        w.merge_range(26+i,0,26+i,9,'   '+t,note)
        w.set_row(26+i,22)
    w.freeze_panes(4,1)
    w=new('逐题对照','01   /   100 题逐一配对','1 成功，0 失败。外部动作含前进与转向。D 仅指报警后的 V2 主动恢复。最右侧 Sol 全接管缺测。',[11,18,15,13,13,20,22]+[11,13]*4+[12,12,14,15,17,17,16,16,17,17])
    data=[]
    for r in g:
        data.append([r['eid'],r['scene'],'开发' if r['split']=='original_dev' else '留出',kind(r),val(r['t']),decision(r),
            rescue(r),*[v for k in 'ABCD' for v in (int(r[k]),float(r[k+'_spl']))],
            int(r['D'])-int(r['B']),int(r['D'])-int(r['C']),int(r['D_takeovers']),r['D_each'],int(r['D_moves']),
            val(r['D_first_takeover_to_score_s'],float),'NA','NA','NA','NA'])
    table(w,3,['任务','场景','原划分','首警类型','首警步','D 处理','配对结果']+
          [k+' '+f for k in 'ABCD' for f in ('成功','SPL')]+['D 减 B','D 减 C','D 接管数','D 每次步数','D 外部总步数',
          'D 首接至终秒','全接管成功','全接管 SPL','全接管步数','全接管秒数'],
          'ssssis'+'s'+'if'*4+'ddisitssss',data,2,True)
    w=new('全部轨迹','02   /   400 条完整轨迹','首接至评分用实测秒数，含交还后的运行、监督和后续接管。空白为本题未接管。历史与本轮时间不可直接比较。',[11,10,18,11,12,13,11,11,13,16,13,14,13,18,15,14,14,14,14,14,14,14,15,27,27,27])
    data=[]
    for r in records('arms'):
        u=geo[r['eid'],r['arm']]
        data.append([r['eid'],r['arm'],r['scene'],int(r['success']),float(r['spl']),int(r['steps']),int(r['stopped']),
              val(r['first_alarm']),int(r['takeovers']),r['each'],int(r['moves']),int(r['forward']),int(r['probes']),
              val(r['first_takeover_to_score_s'],float),float(r['seconds']),int(r['check_requests']),int(r['cached_common']),
              int(r['cached_equal']),int(r['live_requests']),float(u['d_goal_m']),float(u['travel_m']),
              int(r['incomplete_attempts']),float(r['incomplete_seconds']),r['interrupted_at'],r['branch_start_utc'],r['branch_end_utc']])
    table(w,3,['任务','组别','场景','成功','SPL','总步数','STOP','首警步','接管次数','每次步数','合计步数','其中前进','专家试读','首接至评分秒','计分轮秒数','监督请求','共同回放','同输入复用','实时监督','距终点米','路径长米','中断次数','中断秒数','中断 UTC','计入轮开始 UTC','计入轮结束 UTC'],
          'sssifiiiisiiittiiiimmitsss',data,2)
    w=new('报警与接管','03   /   每次决策及交还','放行不计接管，原地重启计一次且为零步。动作 F 前进，L 左转，R 右转。C 的历史帧号仅属于当前任务。',[11,10,12,13,16,12,13,13,13,14,15,17,14,15,39,37])
    data=[]
    for r in records('interventions'):
        what='放行' if r['takeover']=='0' else '移动后交还' if int(r['moves']) else '原地重启'
        data.append([r['eid'],r['arm'],int(r['decision']),int(r['alarm']),what,int(r['takeover']),val(r['handback']),int(r['moves']),
              int(r['forward']),val(r['anchor']),float(r['control_s']),val(r['takeover_to_end_s'],float),int(r['edited']),
              val(r['not_reversed']),r['commands'],r['visual_slots']])
    table(w,3,['任务','组别','序号','报警步','处理','接管','交还步','移动步数','前进次数','回退目标步','控制用时秒','本次至终秒','偏离原文','未逆转步数','外部动作','交还历史帧'],
          'ssiisiiiiittiiss',data,2)
    w=new('首次回退','04   /   首次机械回退核验','这些数据由 CPU 按已执行动作复算，不能用作在线输入。B 与 C 首次交还相同，D 可以选择另一种操作。',[11,18,13,13,13,13,13,15,15,17,17,17,17,12,12,12,12,14])
    data=[]
    for r in records('rollback'):
        data.append([r['eid'],r['scene'],*[int(r[k]) for k in ('alarm','anchor','handback','used','forward')],
            *[float(r[k]) for k in ('travel_m','translation_m','to_anchor_start_m','to_anchor_end_m','to_path_start_m','to_path_end_m')],
            *[int(r[k]) for k in ('A','B','C','D','D_only')]])
    table(w,3,['任务','场景','报警步','目标步','交还步','动作数','前进数','实走米','净位移米','前距目标米','后距目标米','前距路线米','后距路线米','A 成功','B 成功','C 成功','D 成功','仅 D 成功'],
           'ssiiiiimmmmmmiiiii',data,2)
    w=new('按场景','05   /   每栋楼的配对变化','列出所有楼宇。以任务为单位汇总 SR，成对置换时同楼任务统一翻转差值符号。',[24,11,13,13,13,13,13,13,15,16])
    sc=[subgroup(scene,[r for r in g if r['scene']==scene]) for scene in sorted({r['scene'] for r in g})]
    table(w,3,labels,'siiiiiddii',sc,1)
    wb.close()

if __name__=='__main__':book(HERE/'M192_VLM.xlsx')
