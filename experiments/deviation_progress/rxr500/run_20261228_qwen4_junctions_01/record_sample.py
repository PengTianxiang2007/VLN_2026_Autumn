"""Pick final saved records uniformly, including different views of one physical point."""
from panels import HERE,OUT,review
from pathlib import Path
import random,sys,json

def create(phase,v,n):
    items=[]
    for file in sorted((OUT/phase/v).glob('*/result.json')):
        rows=review.load(file)['memory']['spatiotemporal']
        by_at={f['at']:row for row in rows for f in row['forks']}
        for at,row in sorted(by_at.items()):
            items.append((file.parent.name,dict(start=row['start'],end=row['end'],views=row['views'],executed='at='+str(at)+'  '+row['executed'],forks=[dict(at=at)])))
    assert len(items)==review.load(HERE/phase/'summary.json')[v]['forks']
    chosen=random.Random(20261228).sample(items,min(n,len(items)))
    review.sheet(phase+'_'+v+'_points',chosen,166)
    print('Population',len(items),'Sample',len(chosen))

if __name__=='__main__':
    create(sys.argv[1],sys.argv[2],int(sys.argv[3]))
