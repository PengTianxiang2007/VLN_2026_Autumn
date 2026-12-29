"""Track outstanding warnings separately from the first report."""
from policy import decisions

def alarms(windows,version):
    recent=[]
    conflicts=0
    for w,base in zip(windows,decisions(windows,50)):
        result=base
        if version==50:
            yield result
            continue
        if 'segment' in w:
            if w['segment']['verdict']=='OFF_ROUTE':conflicts+=1
            else:conflicts=0
        if not w['stop']:
            if base==1 and not any(recent):
                result=0
            if version>=58 and w.get('continued_after_wait') and base==1:
                result=1
            # Repeated disagreement that spans several movement windows
            # can corroborate a weak primary warning.
            if 53<=version<=55 and base==1 and conflicts>=2 and w['initial']:
                result=2
        else:
            # STOP is a new decision. A fresh negative verdict requires
            # corroboration before escalating a weak movement warning.
            position=w['endpoint']['position']
            status=w['read']['stop']
            goal=w.get('final_review',{}).get('judgment')
            near=w.get('neighborhood',{}).get('assessment')
            if version>=52 and base==1 and conflicts==0 and not any(recent):
                if status in ('met','short') and goal!='wrong' and near not in ('substantial','incompatible'):
                    result=0
            if 54<=version<=56 and base==2 and position=='wrong_place' and not conflicts:
                if goal not in ('wrong','unfinished') and w.get('proximity',{}).get('location') in ('here','ahead','unclear'):
                    result=1
            if version>=55 and conflicts>=2 and status=='elsewhere' and position!='arrived':
                result=max(result,2 if base else 1)
        recent=(recent+[base])[-2:]
        yield result
