"""Render Graphviz sources and sequence / timeline PNGs. Requires dot+matplotlib."""
from pathlib import Path
import subprocess
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
P=Path(__file__).parent
for name in ('use_cases','domain_model','storage'):
    subprocess.run(['dot','-Tpng','-Gdpi=190',str(P/(name+'.dot')),'-o',str(P/(name+'.png'))],check=True)
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,ax=plt.subplots(figsize=(8.2,4.4))
ax.set_xlim(-.45,3.45); ax.set_ylim(0,9.5); ax.axis('off')
for i,name in enumerate(['Local user','React UI','Axum API','Scheduler core']):
    ax.add_patch(FancyBboxPatch((i-.40,8.65),.80,.65,boxstyle='round,pad=0.02',fc='#E7F1EA',ec='#346B53'))
    ax.text(i,8.975,name,ha='center',va='center',fontsize=10)
    ax.plot([i,i],[.3,8.65],ls='--',lw=.9,color='#749084')
def send(a,b,y,label,ret=False):
    ax.annotate('',xy=(b,y),xytext=(a,y),arrowprops={'arrowstyle':'->','color':'#346B53','lw':1.25,'linestyle':'--' if ret else '-'})
    ax.text((a+b)/2,y+.17,label,ha='center',va='bottom',fontsize=9)
send(0,1,8.05,'Compare')
send(1,2,6.95,'POST /api/compare')
send(2,3,5.85,'Validate tasks + 48 slots')
ax.text(3,5.0,'Build FIFO / EDF / CA\n(or reject infeasible)',ha='center',va='center',fontsize=8.8,color='#294E40',bbox=dict(boxstyle='round,pad=.35',fc='#EEF4F0',ec='#A6B9AC'))
send(3,2,3.80,'Comparison or error',True)
send(2,1,2.70,'200 JSON or 400 error',True)
send(1,0,1.60,'Timeline / error',True)
ax.text(1.5,.55,'Inputs already loaded: selected profile + local task queue',ha='center',fontsize=9,color='#4E6257')
fig.savefig(P/'sequence.png',dpi=195,bbox_inches='tight',pad_inches=.12);plt.close(fig)
packages=[('WP1  Scope and baseline',1,2),('WP2  Forecast archive',2,4),('WP3  Prospective replay',4,6),('WP4  Safe runner (if approved)',5,8),('WP5  Integration and demo',7,9),('WP6  Validation and report',9,11),('WP7  Rehearsal and delivery',12,12)]
fig,ax=plt.subplots(figsize=(8.5,3.75));ax.set_xlim(.5,12.5);ax.set_xticks(range(1,13));ax.set_xlabel('Relative GP2 week (proposed, after scope approval)')
ax.set_yticks(range(len(packages)),[x[0] for x in packages]);ax.invert_yaxis();ax.grid(axis='x',color='#DCE6DE',linewidth=.8);ax.set_axisbelow(True)
for i,(label,start,end) in enumerate(packages):
    ax.barh(i,end-start+1,left=start-.5,height=.61,color='#86A897' if i==3 else '#287A55')
for side in ['top','right','left']:ax.spines[side].set_visible(False)
ax.tick_params(axis='y',length=0);fig.tight_layout();fig.savefig(P/'gp2_gantt.png',dpi=195,bbox_inches='tight',pad_inches=.15);plt.close(fig)
