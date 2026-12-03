"""Clarify the alarm frame and reviewed interval on the frozen 31-case replay."""
import base64
import json
import re
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[5]
OUT=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
OLD=OUT.with_name('no_rules_alarm31_01')
RELEASE='rxr200_no_rules_alarm31_20261201_02'

def revised(page):
    def replace(old,new):
        nonlocal page
        assert page.count(old)==1,old
        page=page.replace(old,new,1)
    replace('<p id="alarmRouteInfo" class="small"></p>','')
    replace('<section class="progressNow"', '''<section class="alarmSummary" aria-live="polite"><strong id="alarmRouteInfo"></strong><span id="alarmRange"></span><span id="alarmNext"></span></section>
<section class="progressNow"''')
    replace('</style>','.alarmSummary{margin:8px 14px;padding:9px 12px;border-left:4px solid #b82040;background:#fff2f3;color:#49212b;display:flex;flex-wrap:wrap;align-items:center;gap:4px 20px}.alarmSummary strong{color:#9e1835}.alarmSummary span{font-size:14px}</style>')
    old=next(x for x in page.splitlines() if "set('alarmRouteInfo'" in x)
    replace(old,"""  const alarm=rows.at(-1);
  set('alarmRouteInfo',L('首次报警帧','First alarm')+' F'+alarm.node+(alarm.terminal?L('（终点）',' (terminal)'):''));
  set('alarmRange',L('报警所评审区间','Reviewed interval')+' F'+alarm.start+' → F'+alarm.node);
  set('alarmNext',item.nextNode===null?L('已到终点，无下一节点或后续红线。','End of trajectory. No next node or red path.'):L('后续红线','Subsequent red path')+' F'+alarm.node+' → F'+item.nextNode);""")
    replace('    marker(item.pose[end.node],"! F"+end.node,"#a0092b",7);','')
    replace('  const pos=item.pose[step];','''  if(end.deviated)marker(item.pose[end.node],L("报警 F","Alarm F")+end.node,"#a0092b",7);
  const pos=item.pose[step];''')
    # Move the terminal label away from the alarm label at their shared position.
    replace('L("终","T")+" F"+(item.pose.length-1),"#8d2672",7','L("终","T")+" F"+(item.pose.length-1),"#8d2672",end.terminal?-65:7')
    return page

def main():
    (OUT/'online').mkdir(parents=True,exist_ok=False)
    page=revised((OLD/'online_compact/index.html').read_text())
    page=page.replace('"assets/R','"../'+RELEASE+'/assets/R')
    assert len(re.findall(r'"\.\./'+RELEASE+r'/assets/R',page))==704
    (OUT/'online/index.html').write_text(page)
    original=revised((OLD/'online/index.html').read_text())
    with (OUT/'index.html').open('xb') as f:
        pos=0
        for m in re.finditer(r'assets/R\d{3}/(?:floor\.png|\d+\.jpg)',original):
            f.write(original[pos:m.start()].encode())
            name=m.group()
            f.write(b'data:image/'+(b'png' if name.endswith('.png') else b'jpeg')+b';base64,'+base64.b64encode((OLD/'online'/name).read_bytes()))
            pos=m.end()
        f.write(original[pos:].encode())

if __name__=='__main__':main()
