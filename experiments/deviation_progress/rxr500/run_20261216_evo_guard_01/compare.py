from meter import *
from evidence import components,facts
from collections import defaultdict

def profile(data):
    return [(info,[*facts(hist,c['actions'],extra)]) for info,hist,c,extra in data]
def grade(rows,fn):
    results=[]
    for info,steps in rows:
        flags=[fn(x) for x in steps]
        hist=[dict(stop=x['stop'],end=x['t']) for x in steps]
        results.append(describe(info,hist,flags))
    return summary(results)
def channels(data):
    result={}
    for stop in (False,True):
        for key in components(next(x for i,w in data for x in w if x['stop']==stop)):
            v=grade(data,lambda x:x['stop']==stop and components(x)[key])
            result[('stop_' if stop else 'moving_')+key]=(v['hit'],v['alert'])
    return result

if __name__=='__main__':
    counts={group:channels(profile(loaded(group))) for group in ['dev','a','b']}
    for key in counts['dev']:print(key,*[d[key] for d in counts.values()])
