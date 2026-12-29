"""Make the Markdown download page and local zip file. No recordings are included."""
from pathlib import Path
import base64
import shutil
import zipfile
from score import HERE, OUT

doc=HERE/'EvoRecoveryNav_M15.md'
out=OUT/'markdown'
out.mkdir(exist_ok=True)
shutil.copy2(doc,out/doc.name)
with zipfile.ZipFile(out/'Markdown.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write(doc,doc.name)
source=(HERE.with_name('run_20261217_diff_01')/'markdown.py').read_text()
page='<!doctype html>'+source.split('page="""<!doctype html>')[-1].split('"""')[0]
page=page.replace('M13-diff','M15').replace('导航记忆与偏航识别','三类记忆与偏航识别').replace('真实窗口记录和消融表','真实记录和记忆回读对照').replace('Navigation memory and deviation detection','Three kinds of memory and deviation detection').replace('archived windows and ablations','examples and a memory ablation')
assert 'PAYLOAD' in page and doc.name in page
(out/'index.html').write_text(page.replace('PAYLOAD',base64.b64encode(doc.read_bytes()).decode()))
