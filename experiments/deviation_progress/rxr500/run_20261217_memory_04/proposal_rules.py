"""Classify only from evidence available at the current STOP. Each read is billed once."""
def direct_final(answer):
    return answer['judgment'] in ('unfinished','wrong')

def decide(name,read,complete=False):
    if name=='M160':return read('notes_approach')>1.5
    if name=='M161':return read('notes_radius')['assessment'] in ('substantial','incompatible')
    if name=='M162':return read('notes_stage')!='B'
    if name=='M163':
        stage=read('notes_stage')
        if stage=='A':return read('radius')['assessment'] in ('substantial','incompatible')
        return stage!='B'
    if name in ('M155','M156'):
        # A local positive can stand on its own. Check other claims against the final relation.
        if read('radius')['assessment']=='nearby':return False
        if name=='M155':return direct_final(read('local'))
        return read('spatial_goal')['result'] in ('unfinished','bypassed','relation')
    if name=='M157':
        where=read('local')['judgment']
        if where=='local':return False
        if where=='wrong':return True
        return read('radius')['assessment'] in ('substantial','incompatible')
    if name in ('M153','M154'):
        stage=read('stage_stop')
        if name=='M154' and stage=='A':
            return read('radius')['assessment'] in ('substantial','incompatible')
        return stage!='B'
    if name in ('M148','M149','M150','M151'):
        stage=read('stage_motion' if name in ('M148','M150') else 'stage_scale')
        if name in ('M150','M151') and stage=='A':
            return read('radius')['assessment'] in ('substantial','incompatible')
        return stage!='B'
    if name in ('M146','M147'):
        rec=read('camera_first' if name=='M146' else 'camera_only')
        return rec['assessment'] in ('substantial','incompatible')
    if name in ('M137','M138'):
        gap=read('radius')['assessment']
        if gap=='uncertain':return read('global')>(1.5 if name=='M137' else 0)
        return gap!='nearby'
    if name in ('M134','M135','M136'):
        gap=read('radius')['assessment']
        if name=='M136' and gap=='incompatible':return read('stage')!='B'
        if gap!='uncertain':return gap!='nearby'
        if name=='M135':return read('whole')>1.5
        return read('stage') in ('C','D')
    if name in ('M128','M129'):
        result=read('joint_route' if name=='M128' else 'joint_turn')
        return result['stage'] in ('C','D') or (result['stage']=='A' and
            result['assessment'] in ('substantial','incompatible'))
    if name in ('M119','M120','M121','M122'):
        if name in ('M120','M122'):
            stage=read('stage')
            if stage!='A':return stage in ('C','D')
        key='radius' if name in ('M119','M120') else 'turn_gap'
        return read(key)['assessment'] in ('substantial','incompatible')
    if name=='M113':
        return read('guided_spatial')['result'] in ('unfinished','bypassed','relation')
    if name=='M114':
        return read('guided_gap')['assessment'] in ('substantial','incompatible')
    if name=='M115':return read('guided_stage')!='B'
    if name in ('M109','M110','M111','M112'):
        def local():
            if name in ('M109','M111'):
                return read('vicinity')['assessment'] in ('substantial','incompatible')
            return read('spatial_goal')['result'] in ('unfinished','bypassed','relation')
        if name in ('M111','M112'):
            return local() and read('stage_support')<=1.5
        return read('stage') in ('C','D') or (read('stage_support')<=1.5 and local())
    if name in ('M99','M100'):
        return read('ground' if name=='M99' else 'approach_stage')['stage'] in ('A','C','D')
    if name in ('M101','M102'):
        return read('at_goal' if name=='M101' else 'at_last')>1.5
    if name in ('M94','M95'):
        result=read('spatial_goal')['result']
        if result!='unfinished':return result in ('bypassed','relation')
        if name=='M94':return read('stage')!='B'
        return read('vicinity')['assessment'] in ('substantial','incompatible')
    if name in ('M90','M91'):
        if name=='M90' and read('stage') in ('C','D'):return True
        return direct_final(read('local')) and read('vicinity')['assessment'] in ('substantial','incompatible')
    if name=='M92':
        gap=read('vicinity')['assessment']
        return gap=='incompatible' or (gap=='substantial' and read('stage')!='B')
    if name=='M93':
        m=read('whole')
        if abs(m)>1.5:return m>0
        return read('vicinity')['assessment'] in ('substantial','incompatible')
    if name in ('M88','M89'):
        if name=='M89':
            stage=read('stage')
            if stage!='A':return stage in ('C','D')
        return read('tolerant')['result'] in ('unfinished','bypassed','relation')
    if name in ('M85','M86','M87'):
        if name=='M86':
            stage=read('stage')
            if stage!='A':return stage in ('C','D')
        return read('entire' if name=='M87' else 'interval')['assessment'] in ('substantial','incompatible')
    if name in ('M81','M82','M83','M84'):
        if name in ('M82','M84'):
            stage=read('stage')
            if stage!='A':return stage in ('C','D')
        if name in ('M81','M82'):
            return read('vicinity')['assessment'] in ('substantial','incompatible')
        return read('spatial_goal')['result'] in ('unfinished','bypassed','relation')
    if name in ('M74','M75'):
        m=read('whole')
        if m>1.5 or m<0:return m>0
        return direct_final(read('local')) if name=='M74' else read('stage')!='B'
    if name=='M76':
        return read('stage') in ('C','D') or (read('whole')>0 and direct_final(read('local')))
    if name=='M77':
        return read('whole')>0 and direct_final(read('local'))
    if name=='M78':
        return read('stage') in ('C','D') or read('whole')>0
    if name=='M79':
        return read('whole')>0 and (read('stage') in ('C','D') or direct_final(read('local')))
    if name=='M80':
        return read('stage') in ('C','D')
    if name in ('M69','M70','M71','M72','M73'):
        if name in ('M70','M73'):
            stage=read('stage')
            if stage!='A':return stage in ('C','D')
        if name=='M71':
            m=read('whole')
            if abs(m)>1.5:return m>0
        return read('distance' if name in ('M69','M70','M71') else 'distance_turn')<0
    if name=='M66':
        return read('near')['proximity'] in ('far','different')
    if name in ('M65','M67','M68'):
        category=read('stage')
        if category!='A':return category in ('C','D')
        if name=='M65':return not complete
        if name=='M68' and not complete:return True
        return read('near')['proximity'] in ('far','different')
    if name=='M39':
        return read('whole')>1.5
    if name in ('M52','M55'):
        return direct_final(read('local' if name=='M52' else 'approach'))
    if name=='M60':
        return read('relation')['relation'] in ('short','elsewhere','past')
    if name in ('M61','M62','M63','M64'):
        margin=read('global' if name=='M63' else 'whole')
        if abs(margin)>1.5:return margin>0
        if name=='M62':return read('stage')!='B'
        return direct_final(read('current' if name=='M64' else 'local'))
    if name in ('M51','M53','M54','M56','M57','M58','M59'):
        key='boundary' if name in ('M56','M57') else 'turn_stage' if name in ('M58','M59') else 'stage'
        category=read(key)
        if category=='A':
            if name in ('M53','M57','M59'):return direct_final(read('local'))
            if name=='M54':return read('global')>0
            return True
        return category in ('C','D')
    raise KeyError(name)
