import build as b
from diff_runner import attach_bank
import os, json
from pathlib import Path
from unittest.mock import patch
class Prefix(b.Prefix):
    def __init__(self, instruction, expert,budget,*args):
        super().__init__(instruction,expert,budget,*args)
        attach_bank(self,instruction,budget)
records={x['key']:x for x in b.rows(b.LITE/'cases_open.csv') if x['version']==b.VERSION}
cases=dict(b.sources.fronts('open'))
with patch.object(b,'Prefix',Prefix),patch.object(b,'encode_image',lambda p:None):
    d=[b.bundle(k,cases[k],records[k],False) for k in b.SAMPLE]
    p='streamvln-191'
    pair=b.bundle(p,cases[p],records[p],False,[45,118])
    print(pair)
    for w in d[0]['windows'][4:6]:print(w['t'],w['travel'],w['place'],w['view'],w['visit'],w['evidence'])
    for c in d[1:]:print(c['key'],c['windows'][-1]['evidence']['advanced_since_goal'])
    Path(os.environ['DST'],'raw.json').write_text(json.dumps(dict(cases=d,returnPair=pair)))
