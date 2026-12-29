"""Compact print layout. All charts derive from the registered evaluation records."""
from io import BytesIO
from pathlib import Path
from textwrap import wrap
import json
import re
import reportlab
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
import pymupdf as fitz

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
ROOT=BASE.parents[2]
PROJECT=ROOT.parents[2]/'EvoRecoveryNav'
WORK=ROOT/'outputs'/HERE.relative_to(ROOT/'experiments')
INK='#142B3D'
DARK='#183850'
TEAL='#006E66'
BLUE='#1C5791'
RUST='#A84220'
DIM='#465E69'
GRAY='#6C818A'
LINE='#CFDBDC'
FOG='#F3F7F8'
MIST='#E9F5F2'
CREAM='#FBF3ED'
WHITE='#FFFFFF'
W,H=A4
X=43.
R=W-X
LEN=R-X
cn=TTFont('CN',BytesIO(fitz.Font('china-s').buffer))
pdfmetrics.registerFont(cn)
for font,file in [('Reg','Vera.ttf'),('Bd','VeraBd.ttf')]:
    pdfmetrics.registerFont(TTFont(font,str(Path(reportlab.__file__).parent/'fonts'/file)))


def read(p):
    return json.loads(Path(p).read_bytes())


def run(number):
    d,=BASE.glob(f'run_*_{number}_*')
    return d


def width(s,size,font):
    return pdfmetrics.stringWidth(s,font,size)


def pieces(s):
    return re.findall(r"[A-Za-z0-9]+(?:[.,%+/@_=-][A-Za-z0-9]+)*(?:[%°])?|.",s)


def lines(s,size,L,font='CN'):
    val=''
    for part in pieces(s):
        trial=val+part
        if width(trial,size,font)>L and val and part not in '，。！、？％’）】”》.,)':
            if val.endswith(('（','“','《','‘','【','(')):
                yield val[:-1].rstrip()
                val=val[-1]+part
            else:
                yield val.rstrip()
                val=part.lstrip()
        else:val=trial
    if val.strip():yield val.rstrip()


class Doc:
    def __init__(self,title='EvoRecoveryNav | 研究报告'):
        self.buffer=BytesIO()
        self.canvas=Canvas(self.buffer,pagesize=A4,pageCompression=1,invariant=True)
        self.canvas.setTitle(title)
        self.canvas.setAuthor('EvoRecoveryNav')
        self.added=[]
        self.number=0
        self.headings=[]
        self.dest={}
        self.missing=set()
        self.notes=[]
        self.top=40

    def line(self,x,y,x2,y2,color=LINE,lw=.6):
        c=self.canvas
        c.setLineWidth(lw)
        c.setStrokeColor(HexColor(color))
        c.line(x,H-y,x2,H-y2)

    def rect(self,x,y,w,h,color):
        c=self.canvas
        c.setFillColor(HexColor(color))
        c.rect(x,H-y-h,w,h,stroke=0,fill=1)

    def text(self,x,y,s,size=10.6,color=INK,bold=False,align='left',font='CN',url=None):
        txt=str(s)
        if font=='CN':
            self.missing.update(ch for ch in txt if ord(ch) not in cn.face.charWidths)
        elif bold:font='Bd'
        length=width(txt,size,font)
        if align=='center':x-=length/2
        if align=='right':x-=length
        if x+length>W-14 or x<14:
            self.notes.append(('margin',self.number,txt,x+length))
        c=self.canvas
        c.saveState()
        c.setFillColor(HexColor(color))
        c.setStrokeColor(HexColor(color))
        t=c.beginText(x,H-y-size)
        t.setFont(font,size)
        if font=='CN' and bold:
            c.setLineWidth(max(.22,size*.023))
            t.setTextRenderMode(2)
        t.textOut(txt)
        c.drawText(t)
        c.restoreState()
        if url:c.linkURL(url,(x,H-y-size*1.3,x+length,H-y),relative=0,thickness=0)
        return length

    def para(self,s,x=X,w=LEN,y=None,size=10.8,lh=None,color=INK,gap=9,bold=False):
        at=self.top if y is None else y
        if lh is None:lh=size*1.66
        for v in lines(s,size,w):
            self.text(x,at,v,size,color,bold)
            at+=lh
        if y is None:self.top=at+gap
        return at

    def h(self,s,gap=7):
        self.top+=4
        self.text(X,self.top,s,14.2,DARK,True)
        self.top+=18+gap

    def page(self,tag,title,summary=None,cover=False):
        if self.number:self.finish()
        self.number+=1
        self.headings.append([1,title,self.number])
        self.text(X,22,'EvoRecoveryNav',10,INK,True,font='Bd')
        self.text(R,23,tag,8.8,TEAL,True,'right')
        self.line(X,43,R,43,LINE,.85)
        self.line(X,43,X+83,43,TEAL,2.3)
        fs=24 if cover else 21
        while width(title,fs,'CN')>LEN-1:fs-=.35
        self.text(X,60,title,fs,INK,True)
        self.top=60+fs+14
        if summary:self.para(summary,size=11.3,color=DIM,lh=18.5,gap=12)
        self.bottom=H-64

    def finish(self):
        if self.top-8>H-56:self.notes.append(('bottom',self.number,round(self.top,1)))
        self.line(X,H-46,R,H-46)
        if getattr(self,'links',None) and self.number>1:
            self.text(X,H-36,'返回阅读导引',8.4,TEAL,True)
            self.text(X+73,H-36,'RESEARCH NOTES',7.4,GRAY,True,font='Bd')
        else:
            self.text(X,H-36,'VLN    /    RESEARCH NOTES',7.4,GRAY,True,font='Bd')
        self.text(R-26,H-36,'2026.12',7.9,DIM,False,'right',font='Reg')
        self.text(R,H-37,f'{self.number:02d}',8.6,TEAL,True,'right',font='Bd')
        print('page',self.number,'ends at',round(self.top,1),'of',round(self.bottom,1))
        self.canvas.showPage()

    def note(self,title,body,warn=False):
        bg=CREAM if warn else MIST
        mark=RUST if warn else TEAL
        at=self.top+3
        size=10.3
        lh=16.5
        rows=list(lines(body,size,LEN-30))
        height=39+lh*len(rows)
        self.rect(X,at,LEN,height,bg)
        self.rect(X,at,2.5,height,mark)
        self.text(X+13,at+9,title,11,mark,True)
        for j,row in enumerate(rows):self.text(X+13,at+28+lh*j,row,size,INK)
        self.top=at+height+12

    def caption(self,s):
        self.para(s,size=9.25,color=DIM,lh=14.6,gap=11)

    def figure(self,name,maxheight=None):
        doc=PROJECT/'figures'/f'{name}.pdf'
        with fitz.open(doc) as f:box=f[0].rect
        h=(LEN*box.height/box.width)
        if maxheight:h=min(h,maxheight)
        self.added.append((self.number-1,fitz.Rect(X,self.top,R,self.top+h),doc))
        self.top+=h+6

    def table(self,labels,rows,widths=None,aligns=None,highlight=(),fontsize=9.7,row=23.5,gap=12):
        at=self.top+1
        widths=widths or [1]*len(labels)
        aligns=aligns or ['left']+['right']*(len(labels)-1)
        sizes=[LEN*s/sum(widths) for s in widths]
        first=[X+sum(sizes[:i]) for i in range(len(sizes))]
        for i,items in enumerate([labels]+rows):
            assert len(items)==len(labels)==len(sizes)
            bold=(i-1 in highlight) or i==0
            bg=DARK if not i else MIST if bold else WHITE if i%2 else FOG
            self.rect(X,at,LEN,row,bg)
            for j,(item,start,dim,choice) in enumerate(zip(items,first,sizes,aligns)):
                size=fontsize
                txt=str(item)
                font=('Bd' if bold else 'Reg') if txt.isascii() else 'CN'
                while width(txt,size,font)>dim-11:size-=.15
                if size<7.5:self.notes.append(('small_cell',self.number,txt,size))
                x=start+(dim/2 if choice=='center' else dim-7 if choice=='right' else 7)
                self.text(x,at+(row-size)/2-1,txt,size,WHITE if not i else TEAL if bold else INK,bold,choice,font)
            at+=row
        self.line(X,at,R,at)
        self.top=at+gap

    def source(self,name,citation,url):
        self.top+=1
        self.text(X,self.top,name,13,DARK,True,font='Bd' if name.isascii() else 'CN')
        self.text(R,self.top+1,citation,9.1,TEAL,False,'right',url=url)
        self.top+=22

    def save(self,out):
        self.finish()
        self.canvas.save()
        with fitz.open(stream=self.buffer.getvalue(),filetype='pdf') as doc:
            for i,box,path in self.added:
                with fitz.open(path) as asset:
                    doc[i].show_pdf_page(box,asset,0,keep_proportion=True,overlay=True)
            doc.set_toc(self.headings)
            if getattr(self,'links',None):
                from reading import add_links
                add_links(doc,self)
            doc.set_metadata(dict(doc.metadata,creationDate='D:20261226000000Z',modDate='D:20261227000000Z'))
            doc.save(out,garbage=4,deflate=True)
        print('Warnings',self.notes,'missing',self.missing)
