"""Build and verify a portable local report after the last worker exits."""
import json,sys,shutil,subprocess,zipfile
from pathlib import Path
from prepare import HERE,BASE,ROOT,OUT,read,sha
from workbook import book
from brief import create
from verify import records

DEST=ROOT.parents[2]/'EvoRecoveryNav/M192_VLM'
STAGE=OUT/'report'
BUNDLE='M192_VLM'
F=STAGE/BUNDLE
ARC=STAGE/'M192_VLM.zip'

def run_info():
    svc=read(OUT/'service01/status.json')
    log=read(OUT/'launch.json')
    workers=[read(p) for p in sorted(OUT.glob('worker-*.json'))]
    assert svc['phase']=='released'
    assert {r['gpu'] for r in workers}=={3,4,5,7} and svc['gpu']==1
    assert all(r['phase'] in ('completed','interrupted') for r in workers)
    assert len(list((OUT/'episodes').glob('*/scored.json')))==100
    facts=dict(service={k:svc[k] for k in ('gpu','start','ready','end','phase')},git=log['git'],
        nav_start=min(w['started'] for w in workers),nav_end=max(w['utc'] for w in workers),
        workers=[{k:v for k,v in w.items() if k in ('gpu','pid','started','utc','phase','peak_mib')} for w in workers])
    facts['analysis_code']={f.name:sha(f) for f in [HERE/n for n in
        ('report.py','geometry_check.py','brief.py','workbook.py','verify.py','examples.py','draw_examples.py','package.py')]+[BASE/'geometry.py',BASE/'paired.py',BASE/'document/layout.py']}
    return facts

def validate(path):
    import openpyxl,pymupdf
    wb=openpyxl.load_workbook(path/'M192_VLM.xlsx',read_only=True,data_only=True)
    g=records('paired')
    log=records('interventions')
    assert len(wb.sheetnames)==6
    for i,n in enumerate([None,100,400,len(log),48,10]):
        if n is not None:assert wb.worksheets[i].max_row==n+4,(i,n)
    for r,s in zip(g,wb.worksheets[1].iter_rows(min_row=5,values_only=True)):
        assert s[0]==r['eid'] and s[1]==r['scene'] and len(s)==25
        assert len(s[-4:])==4 and set(s[-4:])=={'NA'}
        for j,k in enumerate('ABCD'):
            assert int(r[k])==s[7+j*2] and abs(float(r[k+'_spl'])-s[8+j*2])<1e-7
    wb.close()
    with pymupdf.open(path/'M192_VLM.pdf') as doc:
        assert len(doc)==3
        for i,p in enumerate(doc):
            assert len(p.get_text())>300
            p.get_pixmap(matrix=pymupdf.Matrix(1.25,1.25)).save(str(path.parent/f'brief-{i+1}.png'))
    subprocess.run([sys.executable,'-B',str(path/'verify.py')],check=True)

def stage():
    info=run_info()
    F.mkdir(parents=True,exist_ok=True)
    for file in ['design.json','commitments.json','paired.csv','arms.csv','interventions.csv','geometry.csv',
                 'geometry.json','examples.json','rollback.csv','outcomes.csv','summary.json','verify.py']:
        shutil.copyfile(HERE/file,F/file)
    (F/'run.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
    note=HERE/'reading.md.in'
    if note.exists():shutil.copyfile(note,F/'README.md')
    book(F/'M192_VLM.xlsx')
    create(F/'M192_VLM.pdf')
    entries=sorted(x for x in F.iterdir() if x.name!='SHA256SUMS')
    (F/'SHA256SUMS').write_text(''.join(sha(p)+'  '+p.name+'\n' for p in entries))
    validate(F)
    with zipfile.ZipFile(ARC,'w',compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(F.iterdir()):zf.write(p,arcname=BUNDLE+'/'+p.name)
    print(F)

def deliver():
    assert (F/'README.md').read_bytes()==(HERE/'reading.md.in').read_bytes()
    validate(F)
    with zipfile.ZipFile(ARC) as z:
        assert z.testzip() is None
        assert sorted(z.namelist())==sorted(BUNDLE+'/'+p.name for p in F.iterdir())
        assert all(z.read(BUNDLE+'/'+p.name)==p.read_bytes() for p in F.iterdir())
    assert not DEST.exists() and not DEST.with_suffix('.zip').exists()
    shutil.copytree(F,DEST)
    shutil.copyfile(ARC,DEST.with_suffix('.zip'))
    assert sha(ARC)==sha(DEST.with_suffix('.zip'))
    subprocess.run([sys.executable,'-B',str(DEST/'verify.py')],check=True)
    print(DEST,sha(ARC))

if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ('stage','deliver')
    if sys.argv[1]=='stage':stage()
    else:deliver()
