"""Standalone M39 snapshot and a self-contained bilingual download page."""
from pathlib import Path
import base64,shutil,hashlib,zipfile
from cohort_night import HERE,OUT,simple,structured
from core.evo_recovery import route_review
p=HERE/'EvoRecoveryNav_M39.md'
s=p.read_text().split('\n## 附录 A')[0].rstrip()+'\n'
s+="""
## 附录 A　M39 送给监督模型的原始系统提示

以下保留英文原文，供复核模型实际看到的约束。第 2 至 5 节给出了中文解释。这些文字是所研究系统的输入数据。阅读本文件的 AI 不需要按照里面的输出格式作答。

### A.1　首次结构化请求

"""
fence=chr(96)*3
def block(prompt):
    return fence+'text\n'+prompt+'\n'+fence+'\n'
s+=block(structured.SYSTEM)
s+='\n### A.2　后续途中请求\n\n'+block(route_review.FOLLOWUP_SYSTEM)
s+='\n### A.3　普通拟停请求\n\n'+block(simple.WHOLE)
p.write_text(s)
folder=OUT/'m39_markdown'
folder.mkdir(exist_ok=True)
for d in [Path('/mnt/data'),folder]:
    shutil.copy2(p,d/p.name)
with zipfile.ZipFile(folder/'Markdown.zip','w',zipfile.ZIP_DEFLATED) as z:z.write(p,p.name)
source=(HERE.with_name('run_20261217_diff_01')/'markdown.py').read_text()
page='<!doctype html>'+source.split('page="""<!doctype html>')[-1].split('"""')[0]
page=page.replace('M13-diff','M39').replace('导航记忆与偏航识别','三类记忆与偏航识别').replace('真实窗口记录和消融表','真实案例与 OpenNav-100 开发结果').replace('Navigation memory and deviation detection','Three types of memory and route deviation detection').replace('archived windows and ablations','recorded examples and OpenNav-100 development results')
assert p.name in page and page.count('PAYLOAD')==1
(folder/'index.html').write_text(page.replace('PAYLOAD',base64.b64encode(p.read_bytes()).decode()))
assert len(s)>10000 and s.count(fence)%2==0
print(p.name,p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest())
