"""Synchronized camera and data display. Playback uses recorded simulator frames only."""
import argparse
from collections import namedtuple
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import subprocess

import imageio_ffmpeg
import matplotlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[4]
X=Path(__file__).resolve().parents[1]
PROJECT=ROOT.parents[2]/'EvoRecoveryNav'
W,H=1920,1080
FPS=24
BG='#0d202d'
PANEL='#142c3b'
LIGHT='#f6fafb'
DIM='#acc1cd'
MUTE='#6e8b9a'
RULE='#2c485b'
COLD='#89b9ff'
WARM='#53d7ba'
AMBER='#ffb867'
RED='#ff9270'
GRAY='#b8c7cc'
FONT=Path(matplotlib.get_data_path())/'fonts/ttf'
PathSpec=namedtuple('PathSpec','episode keys title subtitle start')


@lru_cache(None)
def font(size,bold=False,mono=False):
    family='DejaVuSansMono' if mono else 'DejaVuSans'
    style='-Bold' if bold else ''
    return ImageFont.truetype(str(FONT/(family+style+'.ttf')),size)


def label(canvas,x,y,s,size=28,color=LIGHT,bold=False,align='l',span=None,mono=False):
    text=str(s)
    f=font(size,bold,mono)
    while span and f.getlength(text)>span and size>16:
        size-=1
        f=font(size,bold,mono)
    if span:assert f.getlength(text)<=span, (s,size,span)
    box=canvas.textbbox((x,y),text,font=f,anchor=align+'a')
    assert box[0]>=0 and box[2]<=W and box[1]>=0 and box[3]<=H, (s,box)
    canvas.text((x,y),text,font=f,anchor=align+'a',fill=color)


def dot(c,pt,r,color):
    x,y=pt
    c.ellipse((x-r,y-r,x+r,y+r),fill=color)


def top(canvas,chapter,tag):
    label(canvas,64,36,'EvoRecoveryNav',29,LIGHT,True)
    label(canvas,361,40,chapter.upper(),21,WARM,True)
    label(canvas,1856,40,tag,21,DIM,True,'r')
    canvas.line((64,93,1856,93),RULE,width=2)
    canvas.line((64,93,300,93),WARM,width=4)


def bar(c,x,y,w,color):
    c.rectangle((x,y,x+w,y+4),fill=color)


def map_image(case,pair,j):
    scale=3
    wid,ht=456*scale,480*scale
    out=Image.new('RGB',(wid,ht),PANEL)
    c=ImageDraw.Draw(out)
    for y in range(0,ht,40*scale):c.line((0,y,wid,y),fill='#183443',width=scale)
    for x in range(0,wid,40*scale):c.line((x,0,x,ht),fill='#183443',width=scale)
    def xy(k):return (k[0],k[2])
    bounds=np.array([xy(p) for p in case['reference']]+[xy(q['xyz']) for a in case['arms'].values() for q in a['frames']])
    minimum=bounds.min(0)
    maximum=bounds.max(0)
    center=(maximum+minimum)/2
    unit=min((wid-2*40*scale)/max(.1,maximum[0]-minimum[0]),(ht-2*40*scale)/max(.1,maximum[1]-minimum[1]))
    def point(m):
        x,y=xy(m)
        return (int(wid*.5+unit*(x-center[0])),int(ht*.5+unit*(y-center[1])))
    def path(locations,color,width):
        if len(locations)>1:
            pts=[point(q) for q in locations]
            c.line(pts,fill=color,width=int(width*scale),joint='curve')
    path(case['reference'],'#68828d',6.0)
    goal=point(case['goal'])
    dot(c,goal,13*scale,LIGHT)
    dot(c,goal,8*scale,PANEL)
    t,h=case['t'],case['h']
    trail=[r['xyz'] for r in pair[0]['frames']]
    path(trail[:min(j,t)+1],LIGHT,3.)
    dot(c,point(trail[0]),5*scale,LIGHT)
    if j>=t:
        path(trail[t:min(j,h)+1],AMBER,3.8)
        dot(c,point(trail[t]),6*scale,AMBER)
    if j>=h:dot(c,point(trail[h]),7*scale,LIGHT)
    for i,a in enumerate(pair):
        frame=a['frames'][min(j,a['steps'])]
        if j<=h and i:continue
        clr=[COLD,WARM][i] if j>h else (AMBER if j>t else LIGHT)
        if j>h:path([r['xyz'] for r in a['frames'][h:j+1]],clr,4.)
        pt=point(frame['xyz'])
        dx,dy=xy(frame['direction'])
        c.line([pt,(pt[0]+dx*21*scale,pt[1]+dy*21*scale)],clr,width=4*scale)
        dot(c,pt,8*scale,BG)
        dot(c,pt,5.5*scale,clr)
    return out.resize((456,480),resample=Image.Resampling.LANCZOS)


def clock(a,j):
    now=min(j,a['steps'])
    status={'S':'STOP','F':'FORWARD','L':'LEFT','R':'RIGHT','':'START'}[a['frames'][now]['action']]
    return f'{now:03d}  /  {status}'


class Presenter:
    def __init__(self,work):
        self.work=work
        self.data=json.loads((work/'camera.json').read_bytes())['cases']
        self.films={}
        self.chapters=[
            PathSpec('498',('P','H'),'One physical return, two sessions','Real alarm   /   Paired alternatives',0),
            PathSpec('1136',('aligned_original','aligned_history'),'Facing along the route','Reference correction   /   Aligned',0),
            PathSpec('1136',('side_original','side_history'),'Same location, camera turned 90°','Reference correction   /   Side view',34)]
        for eid,case in self.data.items():
            for arm,a in case['arms'].items():
                frame=np.load(work/(arm+'.npy'),mmap_mode='r')
                self.films[arm]=frame
                assert frame.shape==(a['steps']+1,480,640,3)
                for i,q in enumerate(a['frames']):
                    assert hashlib.sha256(frame[i].tobytes()).hexdigest()==q['rgb']

    def show(self,k,j):
        spec=self.chapters[k]
        case=self.data[spec.episode]
        t,h=case['t'],case['h']
        pair=[case['arms'][a] for a in spec.keys]
        n=max(a['steps'] for a in pair)
        canvas=Image.new('RGB',(W,H),BG)
        c=ImageDraw.Draw(canvas)
        top(c,f'{k+1:02d}   /   Episode {spec.episode}',spec.subtitle)
        shared=j<h
        label(c,64,118,spec.title,45,LIGHT,True,span=1260)
        label(c,1856,135,f'Action  {j:03d}  /  500',27,DIM,False,'r',mono=True)
        if shared:
            refstep=34 if k==2 else (0 if j<t else t)
            left='BEFORE FINAL TURNS' if k==2 else ('START VIEW' if j<t else ('ALARM' if k==0 else 'DEPARTURE'))
            notes=[f'{left}    /    HELD',('EXPERT' if j<t else 'EXTERNAL CONTROL')]
            colors=[GRAY,AMBER if j>=t else LIGHT]
        else:
            notes=['FRESH SESSION   /   NO HISTORY','FRESH SESSION   /   EIGHT HISTORY SLOTS']
            colors=[COLD,WARM]
        for i,(key,a) in enumerate(zip(spec.keys,pair)):
            x=64+668*i
            at=refstep if shared and i==0 else min(j,a['steps'])
            z=a['frames'][at]
            label(c,x,212,notes[i],23,colors[i],True,span=638)
            canvas.paste(Image.fromarray(self.films[key][at]),(x,260))
            bar(c,x,256,639,colors[i])
            label(c,x,755,clock(a,at),26,colors[i],True,mono=True)
            if at==a['steps']:
                status='SUCCESS' if a['success'] else 'FAILURE'
                suffix=f"{status}   {z['goal']:.2f} m"
                color=WARM if a['success'] else RED
            else:
                suffix=f"{z['goal']:.2f} m to goal"
                color=DIM
            label(c,x+640,755,suffix,25,color,at==a['steps'],'r',span=340)
        label(c,1400,212,'TOP VIEW   /   OFFLINE',23,DIM,True)
        canvas.paste(map_image(case,pair,j),(1400,260))
        bar(c,1400,256,455,RULE)
        c.line((1402,773,1439,773),'#8ba3ab',width=6)
        label(c,1450,756,'Route',23,DIM)
        dot(c,(1570,773),10,LIGHT);dot(c,(1570,773),6,BG)
        label(c,1590,756,'Goal',23,DIM)
        c.line((1703,773,1735,773),AMBER,width=4)
        label(c,1747,756,'Helper',23,DIM)
        def tx(f):return int(64+1792*f/n)
        c.rectangle((64,823,1856,830),fill=RULE)
        for start,end,col in ((0,t,LIGHT),(t,h,AMBER),(h,n,WARM)):
            if j>start:c.rectangle((tx(start),823,tx(min(end,j)),830),fill=col)
        for at in (t,h):
            c.line((tx(at),816,tx(at),837),LIGHT,width=2)
        dot(c,(tx(j),827),8,LIGHT)
        if k==2:
            label(c,64,847,'First 34 shared',21,DIM)
        else:
            label(c,64,847,'Expert',21,DIM)
        label(c,tx(h)+13,847,'Handback',21,DIM)
        label(c,1856,847,'One step at a time   /   finished views held',21,DIM,False,'r')
        z=pair[0]['frames'][min(j,pair[0]['steps'])]
        if j==n:
            a,b=pair
            if k==0:
                title='The same recovery ends in failure or success.'
                info='Both local checks predicted another error. The online policy chose an in-place restart and failed.'
            elif k==1:
                title='Facing along the route, the expert succeeds with history.'
                info='The cold restart ends 15.59 m away. With the earlier images the expert stops 2.83 m from the goal.'
            else:
                title='Turning the camera reverses which session works.'
                info='The cold restart stops 2.28 m from the goal. The session with the same earlier images ends 18.01 m away.'
        elif j==t:
            title=('A frozen monitor interrupts the next action block.' if k==0 else 'The expert crosses the 1 m departure threshold.')
            info=(f"Distance from the reference route   {z['distance']:.2f} m.  " +
                  ('The next 52 physical actions are shared by both replayed branches.' if k==0 else 'An external helper uses the route to guide the robot back.'))
        elif j==h:
            title=f"Handback   /   {z['distance']:.2f} m from the route, {z['goal']:.2f} m from the goal"
            info=('Both sessions receive the same image, original instruction and 416 remaining actions. Four earlier views fill eight slots.'
                  if k==0 else 'Within each pair the image and remaining budget are identical. The final six turns never enter the history slots.')
        elif j<t:
            title='Follow the original instruction.'
            info=('Leave the dining room, walk down the hall to the right of the oven and stop in the doorway.' if k==0
                  else case['instruction'])
        elif j<h:
            title='The helper is moving the robot.'
            info=('Retrace to the earlier camera view. The map is used only for review.' if k==0 else
                  'Six final turns keep the action cost equal. Three left turns, then three right.' if k==1 and j>=34 else
                  'The last six actions turn left. Only the current view will change at handback.' if k==2 else
                  'This controlled correction uses a point ahead on the reference route.')
        else:
            title='The frozen expert is back in control.'
            info=('The last instruction asks for a stop in the doorway down the hall to the right of the oven.' if k==0
                  else 'Both sessions have the same instruction.   “'+case['instruction']+'”')
        label(c,64,897,title,34,LIGHT,True,span=1790)
        label(c,64,953,info,27,DIM,span=1790)
        return canvas

    def card(self,end):
        im=Image.new('RGB',(W,H),BG)
        draw=ImageDraw.Draw(im)
        top(draw,'Evidence' if end else 'Simulation replay','StreamVLN    /    R2R-CE    /    seed 100')
        if not end:
            label(draw,64,189,'After the robot returns',73,LIGHT,True)
            label(draw,64,306,'Which observations should the expert get back?',39,DIM)
            for i,(key,j,name,fact) in enumerate([
                    ('P',84,'01    Autonomous rewind','Compare two sessions at one location.'),
                    ('aligned_history',40,'02    Aligned view','Use a reference route to guide the robot.'),
                    ('side_history',40,'03    Side view','Keep the same budget and earlier views.')]):
                x=64+i*606
                frame=Image.fromarray(self.films[key][j])
                im.paste(frame.resize((576,432),Image.Resampling.LANCZOS),(x,403))
                bar(draw,x,399,575,[AMBER,COLD,WARM][i])
                label(draw,x,866,name,30,LIGHT,True,span=575)
                label(draw,x,922,fact,24,DIM,span=575)
            label(draw,64,968,'Selected examples from paired rollouts. Camera images are replayed from logged actions.',23,DIM)
        else:
            label(draw,64,157,'How common are these changes?',57,LIGHT,True)
            label(draw,64,267,'AUTONOMOUS REWIND',24,AMBER,True)
            label(draw,64,318,'26 / 47',77,LIGHT,True)
            label(draw,520,339,'Adding history flipped success at one or both headings.',35,LIGHT,True,span=1325)
            label(draw,520,404,'47 nonterminal returns across 297 tasks with a learned alarm and fixed reverse plan.',25,DIM)
            draw.line((64,493,1856,493),RULE,width=2)
            label(draw,64,550,'CONTROLLED RETURN   /   41 ADDITIONAL TASKS',24,WARM,True)
            for i,(k,cold,warm) in enumerate([('Aligned',17,26),('Side view',18,8)]):
                y=632+i*86
                label(draw,64,y,k,33,LIGHT,True)
                label(draw,405,y,str(cold)+'  /  41',33,COLD,True)
                label(draw,692,y,str(warm)+'  /  41',33,WARM,True)
                draw.rectangle((1038,y+6,1038+25*cold,y+18),fill=COLD)
                draw.rectangle((1038,y+26,1038+25*warm,y+38),fill=WARM)
            label(draw,405,802,'Cold start',25,COLD)
            label(draw,692,802,'With history',25,WARM)
            draw.line((64,876,1856,876),RULE,width=2)
            label(draw,64,911,'The interaction is 46.3 percentage points. Repeated views can also change the outcome.',30,LIGHT,True,span=1772)
            label(draw,64,962,'These are comparisons at matched handoffs. They cannot establish that experience improves later tasks.',25,DIM)
        return im


def timestamp(frame):
    secs=frame*1000//FPS
    return f'{secs//3600000:02d}:{secs//60000%60:02d}:{secs//1000%60:02d},{secs%1000:03d}'


def timetable(source):
    yield -1,0,5*FPS,'机器人已经回到路线上，交回哪些信息才有助于继续导航？'
    for k,s in enumerate(source.chapters):
        v=source.data[s.episode]
        n=max(v['arms'][a]['steps'] for a in s.keys)
        t,h=v['t'],v['h']
        for j in range(s.start,n+1):
            marks=5
            if j==s.start:marks+=FPS
            if j==n:marks+=4*FPS
            elif j==t:marks+=3*FPS
            elif j==h:marks+=4*FPS
            if j==n:
                line=['两条分支都判作复发，只有接回历史的专家成功。实际在线选择了原地重启，失败。',
                      '对齐时，全文冷启失败。加历史的专家停在距目标 2.83 米处。',
                      '侧转后，冷启成功，加历史失败。两次接入的八张历史图相同。'][k]
            elif j==h:
                line=('两边都还剩 416 步，当前画面、原文和位置一致。右侧多了八个历史槽。'
                      if not k else '两次回线的最终位置相同。左侧只看当前图，右侧补入末次六步转向以前的历史。')
            elif j==t:
                line='第 32 步，预警器打断了一个尚未执行的动作块。' if not k else '第 13 步首次离开参考线 1 米。外部助手可以访问参考路线。'
            elif j<t:
                line='题 498 要求经过厨房，在烤箱右侧走廊的门口停下。' if not k else '题 1136 要求转身离开食品储藏室，从柜台走到露台并停下。'
            elif j<h:
                line=['按已执行动作反走，共用 52 步实走纠偏。右侧地图仅供复核。',
                      '外援把机器人送回参考路线，最后左转三步再向右转回三步。',
                      '从同一个位置向左连转六次，朝向偏转 90 度，动作预算相同。'][k]
            else:
                line=['两边均由同一冻结专家继续执行。左边和右边是补跑的对照。',
                      '当前视野与下一段方向对齐。两边均交还相同的原文。',
                      '这次交还的视野转向侧面。两边仍由同一专家执行。'][k]
            yield k,j,marks,line
    yield -2,0,FPS*8,'自然回退的 47 题里，26 题换历史会改变成败。下方为受控纠偏。两组均未检验经验学习。'


def write_subtitles(path,cues):
    with path.open('w',encoding='utf-8') as f:
        for i,(start,end,line) in enumerate(cues,1):
            f.write(str(i)+'\n'+timestamp(start)+' --> '+timestamp(end)+'\n'+line+'\n\n')


def render(work,dest,preview=False):
    source=Presenter(work)
    specs=list(timetable(source))
    total=sum(row[2] for row in specs)
    zh=ImageFont.truetype(str(work/'china.ttf'),31)
    words={(k,j):line for k,j,count,line in specs}
    def display(k,i):
        im=source.card(k==-2) if k<0 else source.show(k,i)
        line=words[(k,i)]
        assert zh.getlength(line)<1785
        draw=ImageDraw.Draw(im)
        draw.text((64,1009),line,font=zh,fill='#D9F0EC')
        return im
    frames=0
    cues=[]
    if preview:
        for k,j in [(-1,0),(0,0),(0,32),(0,68),(0,84),(0,106),(0,155),(1,75),(2,34),(2,90),(2,95),(-2,0)]:
            display(k,j).resize((960,540),Image.Resampling.LANCZOS).save(work/f'proof-{k}-{j}.png')
        print(total,'frames',total/FPS,'seconds',len(specs),'states')
        return
    dest.mkdir(parents=True,exist_ok=True)
    incoming=work/'EvoRecoveryNav.mp4'
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    cmd=[ff,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-vcodec','rawvideo','-pix_fmt','rgb24',
         '-s:v',f'{W}x{H}','-r',str(FPS),'-i','pipe:0','-an','-c:v','libx264','-pix_fmt','yuv420p',
         '-threads','6','-preset','medium','-crf','17','-movflags','+faststart','-metadata',
         'title=EvoRecoveryNav | Paired simulator rollouts',str(incoming)]
    encoder=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for k,j,count,line in specs:
            raw=display(k,j).tobytes()
            if cues and cues[-1][2]==line:cues[-1][1]+=count
            else:cues.append([frames,frames+count,line])
            for _ in range(count):encoder.stdin.write(raw)
            frames+=count
        encoder.stdin.close()
        assert encoder.wait()==0
    finally:
        if encoder.poll() is None:encoder.terminate();encoder.wait()
    assert frames==total==cues[-1][1]
    subprocess.run([ff,'-v','error','-i',str(incoming),'-an','-f','null','-'],check=True)
    n,seconds=imageio_ffmpeg.count_frames_and_secs(str(incoming))
    assert n==frames and abs(seconds-frames/FPS)<.15
    # Use a distinct basename so a player will not draw a second set of captions.
    write_subtitles(dest/'transcript.zh.srt',cues)
    target=dest/incoming.name
    target.write_bytes(incoming.read_bytes())
    print(target,n,seconds,len(cues),hashlib.sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path)
    p.add_argument('--preview',action='store_true')
    args=p.parse_args()
    render(args.work,PROJECT/'video',args.preview)
