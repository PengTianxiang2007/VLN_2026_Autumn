"""Two physical handoffs and two verbatim suffixes from the same instruction."""
from contexts import X,Y,DEST,INK,PALE,GRID,BLUE,TEAL,SIGNAL,plt,json,Line2D
from matplotlib.patches import Rectangle


def main():
    info=json.loads((X/'run_20261226_04_crossed/summary.json').read_bytes())['all']
    assert info['n']==109
    fig=plt.figure(figsize=(11.4,6.05),facecolor='white')
    def text(x,y,s,sz=10,c=INK,bold=False,ha='left'):
        fig.text(x,y,s,fontsize=sz,color=c,fontweight='bold' if bold else 'normal',ha=ha,va='center')
    def line(y,x=.045,u=.955,c=GRID):
        fig.add_artist(Line2D([x,u],[y,y],lw=.8,color=c,transform=fig.transFigure))
    def block(x,y,w,h,color,edge):
        fig.add_artist(Rectangle((x,y),w,h,linewidth=.8,facecolor=color,edgecolor=edge,transform=fig.transFigure,zorder=-1))
    text(.044,.945,'EVORECOVERYNAV    /    INSTRUCTION PROGRESS',10,TEAL,True)
    text(.044,.875,'Which instruction belongs at each handoff?',20,INK,True)
    text(.044,.818,'The same two verbatim suffixes are used at two positions on each of 109 routes. The full instruction provides a third control.',10.6,PALE)
    line(.767)
    for j,caption in enumerate(['Earlier suffix','Later suffix','Full instruction']):
        text(.235+j*.155,.703,caption,9.65,INK,True,'center')
    for i,stage in enumerate(['early','late']):
        yc=.555-i*.211
        text(.043,yc+.032,['Earlier','Later'][i],12,INK,True)
        text(.043,yc-.018,'position',10.2,PALE)
        for j,label in enumerate(['early','late','original']):
            value=info[stage+'_'+label]
            x=.235+j*.155
            same=stage==label
            color=TEAL if same else PALE if j==2 else BLUE
            block(x-.071,yc-.094,.142,.188,'#eaf6f2' if same else '#f7f9fa' if j==2 else '#eff4fb',
                  '#acd6c8' if same else GRID)
            text(x,yc+.04,f"{value['sr']:.1%}",15,color,True,'center')
            text(x,yc-.01,f"{value['success']} / {value['n']}",9.1,PALE,False,'center')
            text(x,yc-.054,f"SPL  {value['spl']:.3f}",8.7,PALE,False,'center')
    text(.648,.703,'Pooled positions',10,INK,True)
    text(.948,.703,'Success rate',9.3,PALE,False,'right')
    for i,(label,cap,color) in enumerate([('matched','Matched suffix',TEAL),('crossed','Swapped suffix',BLUE),('full','Full instruction',PALE)]):
        b=info[label]
        y=.612-.069*i
        text(.648,y,cap,10,color,True)
        text(.948,y,f"{b['success']} / {b['n']}   ({b['sr']:.1%})",9.7,color,True,'right')
    line(.421,.647,.949)
    delta=info['primary']
    lo,hi=[100*x for x in delta['scene_bootstrap95']]
    text(.648,.373,'Matched minus swapped',9.8,INK,True)
    text(.948,.373,f"{100*delta['delta_sr']:+.1f} pp",11.3,INK,True,'right')
    text(.648,.312,f"95% scene interval   [{lo:+.1f}, {hi:+.1f}] pp",9.3,PALE)
    text(.648,.259,f"Route pairs    +{delta['wins']}    −{delta['losses']}    tied {delta['ties']}",9.3,PALE)
    text(.044,.194,'Matched',9.5,TEAL,True)
    text(.156,.194,'Swapped',9.5,BLUE,True)
    text(.273,.194,'Full instruction',9.5,PALE,True)
    line(.146)
    text(.044,.1,'Each route contributes two positions. The matched and swapped conditions contain exactly the same words overall.',9.05,PALE)
    text(.044,.052,'Shared physical prefixes use reference geometry and FG-R2R annotations. Inference is paired by route, with 10,000 scene bootstrap samples.',8.85,PALE)
    for ext in ('pdf','png'):fig.savefig(DEST/('crossed.'+ext),dpi=210)
    fig.savefig(Y/'figures/crossed.png',dpi=105)
    plt.close(fig)


if __name__=='__main__':main()
