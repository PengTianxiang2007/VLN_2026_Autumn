"""A bilingual landing page for the single Chinese Markdown file. Keep row-level tables local."""
import base64,hashlib,json,shutil,zipfile
from pathlib import Path
from cohort_night import HERE,OUT

def package():
    import holdout
    lock=holdout.check()
    v=lock['method']
    assert json.loads(holdout.SEALED.read_text())['lock']==holdout.sha(holdout.LOCK)
    md=HERE/('EvoRecoveryNav_'+v+'_validated.md')
    text=md.read_text()
    assert md.stat().st_size>32000
    fence=chr(96)*3
    assert text.count(fence)%2==0
    for block in text.split(fence+'json\n')[1:]:
        json.loads(block.partition(fence)[0])
    assert '§' not in text and text.count('## 附录 A')==1
    folder=OUT/'validated_markdown'
    folder.mkdir(exist_ok=True)
    old=HERE/'EvoRecoveryNav_M39.md'
    html=(OUT/'m39_markdown/index.html').read_text()
    payload=base64.b64encode(old.read_bytes()).decode()
    assert html.count(payload)==1
    html=html.replace(payload,'__REPORT__').replace(old.name,'__DOWNLOAD__')
    html=html.replace('M39',v).replace('__DOWNLOAD__',md.name)
    html=html.replace('真实案例与 OpenNav-100 开发结果','真实案例、OpenNav-100 读回消融、耗时与 RxR F 冻结验证')
    html=html.replace('recorded examples and OpenNav-100 development results','recorded examples, OpenNav-100 memory ablations, timing and frozen RxR F results')
    assert html.count('RxR F')==2
    assert html.count('__REPORT__')==1 and md.name in html
    html=html.replace('__REPORT__',base64.b64encode(md.read_bytes()).decode())
    (folder/'index.html').write_text(html)
    with zipfile.ZipFile(folder/'Markdown.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(md,md.name)
    dest=Path('/mnt/data')
    shutil.copy2(md,dest/md.name)
    tables=dest/('EvoRecoveryNav_'+v+'_tables.zip')
    names=['confirm_metrics','confirm_effects','rxr_metrics','rxr_effects','confirm_trace','rxr_trace',
           'confirm_early_effects','rxr_early_effects','confirm_rules','rxr_rules','open_read_deltas',
           'confirm_reads','rxr_reads','confirm_branches','rxr_branches','frozen_panels',
           v+'_memory_effects',v+'_development_metrics',v+'_rerun',v+'_latency',
           'historical_open','historical_F','historical_deltas','historical_F_deltas',
           'M13-simple_latency','M16_latency','M39_latency','separation','confirm_pairs','rxr_pairs',
           'stop_comparison','repeat_effects','confirm_memory_effects','M189_memory_effects',
           'M189_development_metrics','M189_rerun','M189_latency','M191_development_metrics']
    names=list(dict.fromkeys(names))
    with zipfile.ZipFile(tables,'w',zipfile.ZIP_DEFLATED) as z:
        for name in names:
            p=HERE/(name+'.csv')
            z.write(p,p.name)
        z.write(HERE/'selection.md','selection.md')
        z.write(HERE/'locked.json','locked.json')
        z.write(HERE/'table_notes.md','README.md')
    with zipfile.ZipFile(tables) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    print(md.name,hashlib.sha256(md.read_bytes()).hexdigest(),tables.name,tables.stat().st_size)

if __name__=='__main__':package()
