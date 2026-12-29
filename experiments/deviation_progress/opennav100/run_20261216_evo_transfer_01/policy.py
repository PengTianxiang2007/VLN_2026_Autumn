"""Combine only evidence visible at this window. Levels are 0, 1, 2."""
def level(w,version):
    old=max(w['route_level'],w['stop_level'])
    a=w.get('review')
    if version==38 or not a or not a['grounded']:return old
    stop=w['stop']
    tag=a['transition']
    aligned=a['verdict']=='consistent' and tag in ('following','local')
    mismatch=a['verdict']=='wrong' and (tag in ('reverse','branch','overshoot') or (stop and tag=='short'))
    if aligned and stop and tag=='local':
        return max(0,old-1)
    if version>=40 and mismatch and not stop:
        if old or a['dispute'] is not None:return 2
    if version>=41 and mismatch and stop and old==1:return 2
    if version>=42 and aligned and not stop and old==1:return 0
    return old

def decisions(windows,version):
    strikes=0
    supported=False
    for w in windows:
        if version<43:
            yield level(w,version)
            continue
        old=level(w,38)
        if 'segment' in w:
            strikes=strikes+1 if w['segment']['verdict']=='OFF_ROUTE' else 0
            if not strikes:supported=False
        if strikes and w['initial'] and not w['stop']:supported=True
        if not w['stop']:
            if strikes>=3:
                r=w.get('review',{})
                corroborated=(r.get('grounded') and r['verdict']=='wrong'
                              and r['transition'] in ('reverse','branch','overshoot'))
                if version>=47:
                    if supported or strikes>=5:old=2
                    elif strikes>=3:old=max(old,1)
                elif version in (43,44) or corroborated:
                    old=2
                else:
                    old=max(1,old)
        elif version in (44,46,47,48,49,50):
            # A marginal STOP disagreement with a positive final-place match
            # is not evidence for a distinct branch.
            nearby=(w.get('final_review',{}).get('judgment')=='local'
                    or w.get('neighborhood',{}).get('assessment')=='nearby')
            if nearby and not w['route_level'] and old==1:old=0
            if version>=48 and old==2 and w['endpoint']['position']=='wrong_place':
                # Direct proximity or a modest shortfall contradicts a wrong
                # room when no independent incompatible location was found.
                local=w.get('proximity',{}).get('location')
                conflict=local=='here' or (local=='ahead' and w['read']['stop']=='short')
                if version==49:conflict=conflict or local=='ahead'
                if version==50:conflict=local in ("here","ahead") and w["read"]["stop"]=="short"
                if conflict and w.get('final_review',{}).get('judgment') not in ('unfinished','wrong'):
                    old=1
        yield old
