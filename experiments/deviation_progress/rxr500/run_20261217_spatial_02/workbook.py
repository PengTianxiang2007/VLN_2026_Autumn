"""Package sealed counts in a compact, filterable Chinese workbook."""
from pathlib import Path
import argparse,csv
import xlsxwriter
from openpyxl import load_workbook

HERE=Path(__file__).resolve().parent
NEXT=HERE.with_name('run_20261217_spatial_03')
LITE=HERE.with_name('run_20261217_spatial_04')
NAMES={'open':'OpenNav','D':'RxR D','E':'RxR E','F':'RxR F'}
EXPERT={'asena':'ASENA','streamvln':'StreamVLN','both':'两位合计'}
ORDER=('v106','M9','M13-lite','M12-lite','M14-lite','M12','M13','M14','M19','M6','M7','M8','M10','M11',
       'M9_even','M9_no_sequence','recalibrated','M13_no_map','M19_even','M13_no_link')
ROLE={'M12-lite':'精简','M13-lite':'精简主对照','M14-lite':'精简','v106':'暂定版','M9':'首选假设','M12':'补充','M13':'补充','M14':'补充','M19':'地标增强'}
TITLES={'M13_no_link':'M13 去关联','M9_even':'M9 均匀','M9_no_sequence':'M9 去持续','recalibrated':'仅校准',
        'M13_no_map':'M13 去记忆','M19_even':'M19 均匀'}


def fmt_name(name):
    return TITLES.get(name,name)


def firsts(root,group,versions):
    folder=NEXT if (NEXT/f'cases_{group}.csv').is_file() else root
    all_rows={}
    for f in dict.fromkeys([root/f'cases_{group}.csv',root/f'support_cases_{group}.csv',folder/f'cases_{group}.csv',LITE/f'cases_{group}.csv']):
        if not f.exists():continue
        with f.open() as fp:
            for x in csv.DictReader(fp):
                if x['version'] in versions:all_rows[x['key'],x['version']]=x
    return all_rows


def create(src,output):
    with (src/'paired_summary.csv').open() as file:
        records=list(csv.DictReader(file))
    index={(x['group'],x['version'],x['expert']):x for x in records}
    groups=[g for g in ['F','open','D','E'] if any(r['group']==g for r in records)]
    test=groups[0]
    versions=[v for v in ORDER if (test,v,'both') in index]
    assert set(versions)=={r['version'] for r in records}
    summary=index[test,'v106','both']
    output.parent.mkdir(exist_ok=True,parents=True)
    book=xlsxwriter.Workbook(output,{'strings_to_urls':False})
    book.set_properties(dict(title='EvoRecoveryNav 偏航识别对照',comments='冻结监督，未改变专家轨迹'))
    def style(**data):
        return book.add_format(dict(font_name='Microsoft YaHei',font_size=10,valign='vcenter',**data))
    nav='#173654'
    teal='#117C72'
    pale='#E9F5F4'
    dark='#162F46'
    title=book.add_format(dict(font_name='Microsoft YaHei',font_size=16,font_color='white',bold=True,
                               bg_color=nav,indent=1,valign='vcenter'))
    caption=style(bg_color='#E9EFF6',font_color=nav,text_wrap=True,indent=1)
    header=style(bold=True,bg_color=teal,font_color='white',text_wrap=True,align='center')
    good=style(bold=True,bg_color='#D1F1DF',font_color='#12533A',align='center')
    bad=style(bold=True,bg_color='#FCE6DA',font_color='#983E19',align='center')
    formats={}
    for k,color in enumerate(('#FFFFFF','#F2F6FA',pale,'#FFF1D2')):
        for typ,pattern in [('0','0'),('p','0.0%'),('s','0.0000'),('n','0.00'),('d','+0.00;-0.00;0.00'),('t','@')]:
            formats[k,typ]=style(bg_color=color,font_color=dark,align='center',num_format=pattern)
    def sheet(name,heading,note,cols,widths,left=2):
        ws=book.add_worksheet(name)
        ws.hide_gridlines(2)
        ws.set_tab_color(teal if '总览' in name else nav)
        ws.freeze_panes(3,left)
        ws.set_zoom(90)
        ws.set_landscape()
        ws.fit_to_pages(1,0)
        ws.repeat_rows(0,2)
        ws.set_margins(.22,.22,.4,.38)
        ws.merge_range(0,0,0,len(cols)-1,heading,title)
        ws.set_row(0,37)
        ws.merge_range(1,0,1,len(cols)-1,note,caption)
        ws.set_row(1,41)
        ws.set_row(2,37)
        for j,(k,width) in enumerate(zip(cols,widths)):
            ws.set_column(j,j,width)
            ws.write(2,j,k,header)
        return ws
    def line(ws,i,values,patterns,version=''):
        assert len(values)==len(patterns)
        tint=3 if version=='v106' else 2 if version=='M9' else i%2
        ws.set_row(i,23)
        for j,(value,kind) in enumerate(zip(values,patterns)):
            if kind=='b':
                ws.write(i,j,'通过' if value else '未通过',good if value else bad)
            else:ws.write(i,j,value,formats[tint,kind])
    def finish(ws,i,num):
        ws.autofilter(2,0,i-1,num-1)
    def integer(r,k):return int(r[k])
    def pct(r,k):return float(r[k])/100
    def ratio(r,k,den):return f"{r[k]}/{r[den]}"
    def passes(batch,v):
        return all(integer(index[batch,v,q],'under_20') for q in ('asena','streamvln'))
    note=(f"本页按 {summary['routes']} 条路线、{summary['trajectories']} 条专家轨迹统计。原版与各监督版 SR 为 "
           f"{ratio(summary,'sr_n','trajectories')}（{float(summary['sr_pct']):.1f}%），平均 SPL 为 {float(summary['mean_spl']):.5f}。"
           f"必须两位专家各自的成功报警率都严格低于 20%。浅黄为暂定版，浅绿为原定主试验 M9。名称带 lite 的版本不加载 SigLIP。")
    ws=sheet('总览',f"{NAMES[test]}  ·  冻结偏航识别",note,
             ['版本','定位','检出失败','检出率','成功报警','报警率','ASENA\n成功报警率','StreamVLN\n成功报警率',
              '本批门槛','全部批次\n门槛','拟停前\n检出失败','平均请求'],
             [18,14,14,13,14,13,17,17,13,15,14,13])
    i=3
    for v in versions:
        r=index[test,v,'both']
        line(ws,i,[fmt_name(v),ROLE.get(v,'对照' if v in TITLES else '候选'),ratio(r,'hits','failures'),pct(r,'hit_pct'),
             ratio(r,'alerts','sr_n'),pct(r,'alert_pct'),pct(index[test,v,'asena'],'alert_pct'),
             pct(index[test,v,'streamvln'],'alert_pct'),passes(test,v),all(passes(g,v) for g in groups),
             ratio(r,'early_hits','failures'),float(r['calls'])],'tttptpppbbtn',v)
        i+=1
    finish(ws,i,12)
    if 'F' in groups:
        ws=sheet('样本用途','哪些数据参与过调整，哪些数据检验泛化',
                 '路线数按唯一指令计。每条路线分别由两个专家导航，每个版本都使用这两条录制。D、E 的旧问答和新增问答在下表单列。F 的旧实验重叠见去重检查。',
                 ['批次','用途','路线','专家轨迹','房屋','原生导航','是否用于这轮改规则','v106 原有请求','三轮补问含对照','SR','平均 SPL'],
                 [14,18,11,12,10,16,26,17,18,13,14])
        data=[('open','开发','沿用','是',None,None),('D','回顾','沿用','看过汇总',10336,70),
              ('E','回顾','沿用','看过汇总',10965,92),('F','本轮留出','新采','否',None,None)]
        for i,(g,role,use,adjust,logged,added) in enumerate(data,3):
            r=index[g,'v106','both']
            vals=[NAMES[g],role,int(r['routes']),int(r['trajectories']),int(r['scenes']),use,adjust,
                  logged,added,pct(r,'sr_pct'),float(r['mean_spl'])]
            line(ws,i,vals,'tt000tt00ps')
        finish(ws,7,11)
        for pos,t in enumerate([
            'D 与 E 共 300 条不同路线、600 条录制，21,301 次 v106 请求有历史记录。记忆改动涉及新的问法或取图，三轮共补了 162 份回答。空格表示本表不统计该批的复用量。',
            'F 的规则、备选顺序和保留条件在读取测试成绩前固定。M9 是原定主比较。附加的精简对照在 F 计分前锁定，主对照是 M13-lite。看过 F 后挑选的版本仍需日后独立确认。',
            '这里按路线留出。F 排除近期 A 至 E 及备选、在线 500 和 OpenNav 的重复路线，仍与 11 月旧实验共享部分路线。使用同一批房屋，不能据此推断全新场景的效果。',
            '原生导航和各监督版本共用原轨迹。SR 和平均 SPL 计入失败任务。成功报警和失败检出按整条轨迹统计，不能代替人工评定的一次次偏航。'
        ],8):
            ws.set_row(pos,39)
            ws.merge_range(pos,0,pos,10,t,caption)
    for tab,subject,blurb,head,widths,spec in [
        ('逐专家','各批次与专家的严格口径','每条轨迹最多计一次。合计行按轨迹加总，不能取代逐专家的 20% 判据。原版与各监督版没有动作差异，SR 和 SPL 共用原轨迹。',
         ['轨迹','SR','平均 SPL','检出失败','检出率','成功报警','报警率','报警中失败比例'],
         [10,12,14,14,13,14,13,19],'0pstptpp'),
        ('拟停前与宽口径','途中发现及弱提示','拟停前严格报警单列。宽口径含仅需复核的疑点。余五次前进按首次严格报警后原轨迹剩余的前进动作统计，只用于事后审计。',
         ['拟停前检出','拟停前检出率','拟停前\n成功报警','仅拟停检出','余五次前进\n检出数','宽检出','宽检出率','宽成功报警','宽报警率'],
         [15,16,15,14,15,14,13,15,13],'tpt00tptp'),
        ('逐条配对变化','相对 v106 的配对变化','增减按轨迹计，差值单位为百分点。区间对整场景配对重采样 4,000 次，保留同一路线的两位专家。区间只描述本批波动，未校正多版本筛选。',
         ['新增检出','漏掉原检出','新增报警','消除报警','检出差','区间下界','区间上界','报警差','区间下界','区间上界'],
         [13,14,13,13,12,13,13,12,13,13],'0000dddddd'),
        ('模型成本','每条轨迹的 Qwen 请求与耗时','请求含重试。时间为逐条请求耗时之和，含各自等待，未加专家仿真、模型冷启动、SigLIP 和本地计算。复用问答按各版实际需要独立计数。',
         ['轨迹','附加复核\n总请求数','平均请求','平均秒数','中位秒数','P90 秒数'],
         [14,18,17,18,18,18],'00nnnn')]:
        ws=sheet(tab,subject,blurb,['批次','版本','专家']+head,[14,18,16]+widths,3)
        i=3
        for g in groups:
            for v in versions:
                for expert in ('both','asena','streamvln'):
                    r=index[g,v,expert]
                    if tab=='逐专家':
                        values=[int(r['trajectories']),pct(r,'sr_pct'),float(r['mean_spl']),ratio(r,'hits','failures'),
                                pct(r,'hit_pct'),ratio(r,'alerts','sr_n'),pct(r,'alert_pct'),pct(r,'flagged_failure_pct')]
                    elif tab=='拟停前与宽口径':
                        values=[ratio(r,'early_hits','failures'),pct(r,'early_hit_pct'),ratio(r,'early_alerts','sr_n'),
                                int(r['stop_only_hits']),int(r['early_five']),ratio(r,'wide_hits','failures'),
                                pct(r,'wide_hit_pct'),ratio(r,'wide_alerts','sr_n'),pct(r,'wide_alert_pct')]
                    elif tab=='逐条配对变化':
                        values=[int(r[k]) for k in ('newly_hit','no_longer_hit','newly_alerted','no_longer_alerted')]
                        values+=[float(r[k]) for k in ('hit_pp','hit_lo','hit_hi','alert_pp','alert_lo','alert_hi')]
                    else:
                        values=[int(r['trajectories']),int(r['extra_calls'])]+[float(r[k]) for k in
                                ('calls','mean_service_s','p50_service_s','p90_service_s')]
                    line(ws,i,[NAMES[g],fmt_name(v),EXPERT[expert]]+values,'ttt'+spec,v)
                    i+=1
        finish(ws,i,3+len(head))
    if (src/'components.csv').is_file():
        ws=sheet('记忆作用','在相同轨迹上逐项拆解',
                 '表中均为改动后的净变化。失败检出增加为正，成功报警减少为负。均匀对照沿用判定条件和图像数，取图与提示同时改变。每位专家分别可筛选。',
                 ['批次','专家','对照','改后','改动','净增检出','净增报警','拟停前净增检出','拟停前净增报警','额外请求总数'],
                 [13,15,18,16,44,13,13,18,18,16],2)
        i=3
        with (src/'components.csv').open() as file:
            for r in csv.DictReader(file):
                values=[NAMES[r['group']],EXPERT[r['expert']],fmt_name(r['before']),fmt_name(r['after']),r['contrast']]
                values+=[int(r[k]) for k in ('net_hits','net_alerts','net_early_hits','net_early_alerts','net_requests')]
                line(ws,i,values,'ttttt00000')
                i+=1
        finish(ws,i,10)
    if (src/'sensitivity_F.csv').is_file():
        ws=sheet('去重检查','固定 F 后，按历史重叠情况复核',
                 '主表仍使用完整 F。这里按预定的元数据规则，剔除 11 月旧 30 条或 400 条有关的路线。两行子集互相嵌套，不能当成两个独立测试。更小的子集波动较大。',
                 ['剔除范围','版本','专家','路线','轨迹','SR','平均 SPL','检出失败','检出率','成功报警','报警率'],
                 [18,18,16,10,10,12,13,14,13,14,13],3)
        i=3
        with (src/'sensitivity_F.csv').open() as file:
            for r in csv.DictReader(file):
                tag='去旧 30' if r['group']=='F_without_legacy30' else '去旧 400'
                data=[tag,fmt_name(r['version']),EXPERT[r['expert']],int(r['routes']),int(r['trajectories']),
                      pct(r,'sr_pct'),float(r['mean_spl']),ratio(r,'hits','failures'),pct(r,'hit_pct'),
                      ratio(r,'alerts','sr_n'),pct(r,'alert_pct')]
                line(ws,i,data,'ttt00pstptp',r['version'])
                i+=1
        finish(ws,i,11)
    ws=sheet('请求拆分','M12 的 Qwen 时间花在哪里',
             '按实际使用的请求计费，重试也计入。不同版本共享可以精确复用的问答。基础观察、分段进度和趋势复核分开计。单条时间为该类累计秒数除以全部轨迹数。',
             ['样本','专家','请求环节','轨迹数','平均窗口','平均请求','单条秒数','占全部请求时间'],
             [14,18,27,13,14,14,15,21],2)
    i=3
    meaning=dict(movement='基础观察',segment_progress='分段进度',trend='趋势复核',hypothesis='备选解释',
                 endpoint='终点',final_review='最终复核',global_='全程',stage='阶段',
                 trace_event='轨迹事件',place='场所',local_area='局部区域',track='路线检查',
                 exit='出口',proximity='邻近程度',relation='相对关系',wait_review='停步复核',
                 neighborhood='周围环境',turn_order='转弯次序',visible_now='当前可见性',
                 boundary='边界',spatial='空间关系',target_room='目标房间')
    meaning['global']='全程复核'
    for g in groups:
        with (HERE/f'timing_{g}.csv').open() as file:
            for r in csv.DictReader(file):
                values=[NAMES[g],EXPERT[r['expert']],meaning.get(r['job'],r['job']),int(r['trajectories']),
                        int(r['review_windows'])/int(r['trajectories']),float(r['mean_calls']),
                        float(r['mean_seconds']),float(r['time_pct'])/100]
                line(ws,i,values,'ttt0nnnp')
                i+=1
    finish(ws,i,8)
    ws=sheet('本地开销','单窗处理的本地开销  ·  每条轨迹平均秒数',
             '每批按固定哈希选 10 条路线、每条跑两位专家。图像读取和 SigLIP 为实际执行，Qwen 使用已存回答。单列测量，不能和多卡吞吐量直接相加。模型加载和预热未计。',
             ['样本','专家','轨迹','窗口数','关键帧','解码读图','视觉编码','记忆与规则','本地合计','本地中位数','本地 P90'],
             [14,17,10,11,12,14,14,15,14,15,13])
    i=3
    with (HERE/'local_means.csv').open() as file:
        for r in csv.DictReader(file):
            values=[NAMES[r['group']],EXPERT[r['expert']],int(r['n'])]
            values+=[float(r[k]) for k in ('windows','keyframes','decode_s','encode_s','bank_rules_s',
                                         'local_s','local_median','local_p90')]
            line(ws,i,values,'tt0nnnnnnnn')
            i+=1
    finish(ws,i,11)
    if (LITE/'links.csv').is_file():
        ws=sheet('删减实验','SigLIP 对首次报警的影响',
                 '将 SigLIP 替换为灰度小图，仍需经过光流、局部特征和几何核验。“去关联”保留局部地点和出口，关闭跨到访地点合并。与完整版逐条比较。',
                 ['批次','专家','完整规则','改动','轨迹','首报帧变化','有无报警变化','首报原因变化','失败检出差','成功报警差','拟停前检出差'],
                 [13,16,14,22,12,15,17,18,15,15,16],2)
        i=3
        for g in groups:
            with (LITE/f'paired_{g}.csv').open() as fp:
                for r in csv.DictReader(fp):
                    vals=[NAMES[g],EXPERT[r['expert']],r['against'],fmt_name(r['version'])]
                    vals.extend(int(r[k]) for k in ('rows','changed_first','changed_alarm','changed_reason',
                                'hits_delta','alerts_delta','early_hits_delta'))
                    line(ws,i,vals,'tttt0000000')
                    i+=1
        finish(ws,i,11)
        ws=sheet('空间核查','不同检索方案找到了多少次重访',
                 '仅在离线核查时读取仿真位置。近距指两帧相距不超过 1 米，离开指中途曾走出 1 米。一次重访可能涉及多对画面，事件数不能代表重访召回率。',
                 ['批次','轨迹','完整\n关联对数','完整\n涉及轨迹','完整\n近距对数','完整\n离开对数','精简\n关联对数','精简\n涉及轨迹','精简\n近距对数','精简\n离开对数','相同帧对'],
                 [14,11,15,14,14,14,14,14,14,14,14],1)
        i=3
        with (LITE/'links.csv').open() as fp:
            for r in csv.DictReader(fp):
                vals=[NAMES[r['group']]]+[int(r[k]) for k in ('trajectories','full_links','full_trajectories',
                      'full_near','full_left','lite_links','lite_trajectories','lite_near','lite_left','same_pair')]
                line(ws,i,vals,'t0000000000')
                i+=1
        finish(ws,i,11)
        ws=sheet('精简耗时','去掉独立视觉模型后的本地耗时',
                 '对同样的 40 条录制逐窗计时，使用保存的 Qwen 回答。原版为带 SigLIP 的 M12，精简版为 M12-lite。两次计时的磁盘缓存与并发状态可能不同。单位为秒。',
                 ['批次','专家','轨迹','观察窗','关键帧','Qwen 请求','精简读图与描述','精简记忆与判断','精简总时间','精简中位数','精简 P90','完整本地时间'],
                 [14,16,10,12,12,13,17,17,15,15,13,16],2)
        i=3
        with (LITE/'local_means.csv').open() as fp:
            for r in csv.DictReader(fp):
                vals=[NAMES[r['group']],EXPERT[r['expert']],int(r['n'])]
                vals.extend(float(r[k]) for k in ('windows','keyframes','calls','view_s','bank_s',
                            'local_s','median','p90','old_local_s'))
                line(ws,i,vals,'tt0nnnnnnnnn')
                i+=1
        finish(ws,i,12)
    shown=[v for v in ('v106','M9','M12-lite','M13-lite','M14-lite','M12','M13','M14','M19') if v in versions]
    cases=firsts(HERE,test,shown)
    ws=sheet('首报帧','同一轨迹上的首次报警',
             '各版本列为首次正式报警的帧号，空白表示从未正式报警。拟停也是判定时点。同一 episode 的两位专家独立导航。所有记录 seed 为 100。',
             ['路线 ID','专家','场景','结果','SPL']+shown,[15,16,20,12,14]+[13]*len(shown),2)
    i=3
    keys=sorted((k for k,v in cases if v=='v106'),key=lambda k:(cases[k,'v106']['episode'],k))
    assert len(keys)==int(summary['trajectories'])
    for k in keys:
        r=cases[k,'v106']
        entries=[int(cases[k,v]['first']) if cases[k,v]['first'] else None for v in shown]
        line(ws,i,[r['episode'],EXPERT[r['expert']],r['scene'],'成功' if int(r['success']) else '失败',float(r['spl'])]+entries,
             'tttts'+'0'*len(shown))
        i+=1
    finish(ws,i,5+len(shown))
    book.close()
    wb=load_workbook(output,read_only=True,data_only=True)
    assert wb['总览'].max_row==len(versions)+3 and wb['首报帧'].max_row==len(keys)+3
    assert wb['总览']['C4'].value==ratio(summary,'hits','failures')
    assert wb['逐专家'].max_row==len(records)+3
    wb.close()
    print('Checked',output,len(records),'metric rows and',len(keys),'paired trajectories')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out',type=Path)
    cli.add_argument('--source',type=Path,default=HERE)
    args=cli.parse_args()
    create(args.source,args.out)
