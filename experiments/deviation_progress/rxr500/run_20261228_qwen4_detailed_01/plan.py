"""Freeze a cohort and the full prompts before the phase starts."""
import json,re,sys
from experiment import HERE,OUT,base,digest,systems,load,utc
phase,panel,*names=sys.argv[1:]
assert re.fullmatch('[a-z]+[0-9]+',phase)
rules=load(HERE/'rules.json')
split=load(HERE/'split.json')
cohort=split[panel] if panel in split else load(HERE/(panel+'.json'))['ids']
assert len(set(cohort))==len(cohort) and set(cohort)<=set(split['all'])
modes={}
for name in names:
    assert name[-1] in 'RW' and name not in modes
    rule,position=rules[name[:-1]]
    modes[name]=dict(read=name.endswith('R'),rule=rule,placement=position,systems=systems(rule,position))
assert modes
spec=dict(created=utc(),source=digest(HERE/'experiment.py'),split=digest(HERE/'split.json'),panel=panel,include=cohort,modes=modes)
text=json.dumps(spec,ensure_ascii=False,indent=2)+'\n'
path=OUT/phase
path.mkdir()
with (HERE/(phase+'.json')).open('x') as f:f.write(text)
(path/'design.json').write_text(text)
print('Frozen',phase,panel,len(cohort),list(modes))
