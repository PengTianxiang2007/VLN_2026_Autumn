"""A research proof sheet. Each panel embeds the archived RGB, without annotations on the image."""
from tarfile import open as taropen
from reportlab.lib.utils import ImageReader
from layout import *


def page(d):
    folder=ROOT/'outputs'/run('12').relative_to(ROOT/'experiments')/'first/episode-498'
    s=read(folder/'scored.json')
    summary=read(BASE/'figures/case498.json')
    assert s['eid']=='498' and s['choice']==summary['selected']=='D' and s['steps']==32
    window=s['outcomes']
    for k in 'PH':
        assert window[k]['handback']==84
        assert window[k]['actions'][:84]==window['P']['actions'][:84]
    d.page('内部观测记录   /   498','相同视角交还后，第三个动作出现分歧',
        '下图来自当前仿真的原始相机记录。下两行每列帧号相同。两次交还从第 84 帧开始都先前进两步。接下来，冷启动的专家先右转，带历史的专家再向前一步。')
    d.para(s['instruction'].strip(),size=10.4,lh=15.8,color=BLUE,gap=10)
    pane=(LEN-16)/3
    y0=d.top
    with taropen(folder/s['archive']) as file:
        def grab(k,t):
            name=(k+'/' if k else '')+'rgb/'+f'{t:04d}.png'
            return file.extractfile(name).read()
        assert grab('P',84)==grab('H',84)
        assert grab('P',88)!=grab('H',88)
        for r,entries in enumerate([
            [('',4,'锚点记录  /  04'),('',32,'报警时的视角  /  32'),('P',84,'共同交还视角  /  84')],
            [('P',88,'冷启  /  +4'),('P',92,'冷启  /  +8'),('P',100,'冷启  /  +16')],
            [('H',88,'历史  /  +4'),('H',92,'历史  /  +8'),('H',100,'历史  /  +16')]]):
            for col,(k,t,label) in enumerate(entries):
                x=X+col*(pane+8)
                rgb=ImageReader(BytesIO(grab(k,t)))
                w,h=rgb.getSize()
                pic=pane*h/w
                y=y0+r*(pic+26)
                d.text(x,y,label,9.4,[DIM,RUST,TEAL][r],True)
                d.canvas.drawImage(rgb,x,H-y-17-pic,width=pane,height=pic,mask=None)
    d.top=y0+3*(pic+26)
    d.caption('首行是锚点、报警和交还画面。两个分支在第 84 帧的 PNG 逐字节相同。')
    d.table(['交还方式','首 16 个专家动作','16 步复核','任务结果','终点误差'],
            [[name,window[k]['actions'][84:100],'复发','成功' if window[k]['success'] else '失败',
               f"{summary['replayed_arm'][k]['distance']:.2f} m"] for name,k in [('重启全文','P'),('全文与 8 个槽位','H')]],
             widths=[1.7,2.5,1.3,1.15,1.2],aligns=['left','left','right','right','right'],highlight=(1,),row=21)
    d.caption('F 代表前进，L、R 代表左右转。实验 12 的开发反事实。实际提交的是报警处原地清空，最终失败。原始图像来自项目本地 Matterport3D 环境，仅用于工作区内研究核对。')


if __name__=='__main__':
    d=Doc('EvoRecoveryNav | 交还图像核对')
    page(d)
    d.save(WORK/'views.pdf')
