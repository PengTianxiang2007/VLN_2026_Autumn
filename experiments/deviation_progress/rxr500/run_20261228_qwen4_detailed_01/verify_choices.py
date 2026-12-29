"""One extra blind check on previously unseen picked records of T and the selected design."""
import sys
import random
from stats import HERE,OUT,load,split,read
from panel import show

def prepare(v):
    origins = ['control/T', load(HERE/'final'/'plan.json')[v][-1] + '/' + v]
    draws = []
    for origin in origins:
        prior = {(row['tag'],int(row['at'])) for i in (1,2,3)
                 for row in read(HERE/f'wave{i}'/f'mix{i}_rows.csv') if row['source']==origin}
        assert len(prior)==50
        phase, variant = origin.split('/')
        group = load(OUT/phase/(variant+'.json'))
        pool = [dict(f,origin=origin) for key in sorted(group) if key in split['test']
                for f in group[key]['records'] if f['choice'] and (key,f['at']) not in prior]
        assert len(pool)>=50
        draws.extend(random.Random(20261230).sample(pool,50))
    random.Random(20261247).shuffle(draws)
    show('picked',draws)

if __name__=='__main__':
    prepare(sys.argv[1])
