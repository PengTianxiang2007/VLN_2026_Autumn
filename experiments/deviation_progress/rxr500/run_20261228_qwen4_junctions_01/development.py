"""Compare prompts on the same 24 recordings and reference points."""
from dev_report import HERE,table,write
from variants import PROMPTS,BATCHES

def develop():
    dev=[]
    for phase in ['control',*[p for p,(panel,_) in BATCHES.items() if panel=='dev']]:
        f=HERE/phase/'quality.csv'
        if not f.exists():continue
        for r in table(f):
            row={k:(int(v) if v.isdigit() else v) for k,v in r.items()}
            total=row['records']
            useful=row['confirmed']
            visible=useful+row['repeat']
            dev.append(dict(phase=phase,**row,supported=visible,share=round(visible/total,3) if total else '',coverage=round(useful/row['events'],3),prompt=PROMPTS.get(r['variant'],'')))
    write(HERE/'development.csv',dev)
    print('v writtenTraj marks goodTraj  distinct/31  verified   repeat wrong ambiguous  tp fp early_tp early_fp   tokens')
    for x in dev:
        print('%-9s %2d %3d %2d    %2d/%d   %3d/%3d   %2d %2d %2d    %d %d %d %d     %s'%
              (x['variant'],x['stored_tasks'],x['records'],x['confirmed_tasks'],x['confirmed'],x['events'],x['supported'],x['records'],x['repeat'],x['wrong'],x['uncertain'],x['alarm_tp'],x['alarm_fp'],x['early_tp'],x['early_fp'],x['out']))
if __name__=='__main__':develop()
