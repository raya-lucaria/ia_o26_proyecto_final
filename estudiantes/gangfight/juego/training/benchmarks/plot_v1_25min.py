"""Render standalone PNG and SVG figures from the verified V1 measurements."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT=Path('results/v1-512x3-25min-2026-11-25-s41')
COLORS={'wins':'#2563eb','losses':'#ea580c','draws':'#94a3b8','timeouts':'#7c3aed'}
BOTS=['passive','random','chase','edge']
LABELS=['Muñeco\npassive','Aleatorio\nrandom','Perseguidor\nchase','Expulsor\nedge']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','axes.labelcolor':'#334155','axes.edgecolor':'#cbd5e1','text.color':'#0f172a','figure.facecolor':'white','savefig.facecolor':'white','axes.axisbelow':True})


def save(fig,name):
    fig.savefig(ROOT/f'{name}.png',dpi=180,bbox_inches='tight')
    fig.savefig(ROOT/f'{name}.svg',bbox_inches='tight')
    plt.close(fig)


def curve(ax,points,label,color,scale=1):
    x=np.array([p['wall_seconds']/60 for p in points])
    y=np.array([p['value']*scale for p in points])
    valid=(x>=0)&(x<=25.1)&np.isfinite(y)
    x,y=x[valid],y[valid]
    ax.plot(x,y,color=color,alpha=.23,lw=1)
    smooth=np.array([np.mean(y[max(0,i-2):i+1]) for i in range(len(y))])
    ax.plot(x,smooth,color=color,lw=2,label=label)


def main():
    scalars=json.loads((ROOT/'training-scalars.json').read_text())
    evaluations=json.loads((ROOT/'combat-metrics.json').read_text())
    fig,axes=plt.subplots(2,2,figsize=(12,7.5),layout='constrained')
    fig.suptitle('GangFight · Evolución del entrenamiento V1',fontsize=17,fontweight='bold')
    curve(axes[0,0],scalars['Environment/Cumulative Reward'],'Recompensa media','#0891b2')
    axes[0,0].set(title='Recompensa en la mezcla de rivales',ylabel='Recompensa por episodio')
    curve(axes[0,1],scalars['GangFight/LearnerWin'],'Victorias','#2563eb',100)
    curve(axes[0,1],scalars['GangFight/Timeout'],'Tiempo agotado','#7c3aed',100)
    axes[0,1].set(title='Resultados durante entrenamiento',ylabel='Porcentaje',ylim=(-2,102));axes[0,1].legend(frameon=False)
    curve(axes[1,0],scalars['GangFight/RoundSeconds'],'Duración media','#0f766e')
    axes[1,0].set(title='Duración de las rondas',ylabel='Segundos simulados')
    points=scalars['Policy/Entropy']
    x=[p['wall_seconds']/60 for p in points];y=[p['step']/1e6 for p in points]
    axes[1,1].plot(x,y,color='#475569',lw=2)
    axes[1,1].set(title='Experiencia acumulada',ylabel='Millones de decisiones')
    for ax in axes.flat:
        ax.set(xlim=(0,25),xlabel='Minutos efectivos de aprendizaje');ax.grid(axis='y',color='#e2e8f0')
    fig.supxlabel('MLP 512 × 3 · 526 observaciones · PPO · líneas gruesas: media móvil de 3 intervalos',fontsize=10,color='#475569')
    save(fig,'training-curves')

    fig,axes=plt.subplots(2,1,figsize=(11,9),layout='constrained')
    fig.suptitle('GangFight · Combate contra los bots existentes',fontsize=17,fontweight='bold')
    x=np.arange(4);width=.34
    for stage,offset,color,label in [('initial',-width/2,'#94a3b8','Sin entrenar'),('final',width/2,'#2563eb','Después de 25 min')]:
        rows=[next(r for r in evaluations if r['stage']==stage and r['opponent']==bot) for bot in BOTS]
        y=np.array([r['win_rate']*100 for r in rows])
        low=y-np.array([r['wilson_low']*100 for r in rows]);high=np.array([r['wilson_high']*100 for r in rows])-y
        axes[0].bar(x+offset,y,width,color=color,label=label,zorder=3)
        axes[0].errorbar(x+offset,y,yerr=[low,high],fmt='none',ecolor='#334155',capsize=4,lw=1.2,zorder=4)
        for bx,value in zip(x+offset,y):
            axes[0].text(bx,value+4,f'{value:.0f}%',ha='center',fontsize=10,color=color,fontweight='bold')
    axes[0].set(xticks=x,xticklabels=LABELS,ylabel='Victorias (%)',ylim=(0,115),title='Antes y después · 100 partidas por rival y modelo')
    axes[0].legend(frameon=False,loc='upper left');axes[0].grid(axis='y',color='#e2e8f0')
    rows=[next(r for r in evaluations if r['stage']=='final' and r['opponent']==bot) for bot in BOTS]
    bottom=np.zeros(4)
    for key,label in [('wins','Victorias'),('losses','Derrotas'),('draws','Empates'),('timeouts','Tiempo agotado')]:
        y=np.array([100*r[key]/r['rounds'] for r in rows])
        axes[1].bar(x,y,bottom=bottom,color=COLORS[key],label=label,width=.6)
        for i,value in enumerate(y):
            if value>=6:
                axes[1].text(i,bottom[i]+value/2,f'{value:.0f}%',ha='center',va='center',color='white',fontsize=10,fontweight='bold')
        bottom+=y
    axes[1].set(xticks=x,xticklabels=LABELS,ylabel='Partidas (%)',ylim=(0,100),title='Resultado completo del modelo final')
    axes[1].legend(frameon=False,ncol=2,loc='upper center',bbox_to_anchor=(.5,-.15))
    fig.supxlabel('Pesos congelados · semilla de evaluación 9001 · barras de error: Wilson 95% · tiempo agotado ≠ victoria',fontsize=10,color='#475569')
    save(fig,'combat-results')

    fig,ax=plt.subplots(figsize=(11,5.7),layout='constrained')
    fig.suptitle('GangFight · Victorias de los checkpoints guardados',fontsize=16,fontweight='bold')
    for bot,color in zip(BOTS,['#0891b2','#ea580c','#2563eb','#7c3aed']):
        rows=[next(r for r in evaluations if r['stage']==stage and r['opponent']==bot) for stage in ['initial','midpoint','final']]
        x=np.array([r['learning_seconds']/60 for r in rows]);y=np.array([r['win_rate']*100 for r in rows])
        ax.plot(x,y,'o-',color=color,label=bot,lw=2,markersize=6)
        for xx,yy,r in zip(x,y,rows):
            ax.vlines(xx,100*r['wilson_low'],100*r['wilson_high'],color=color,alpha=.25,lw=2)
    ax.set(xlabel='Minutos efectivos de aprendizaje',ylabel='Victorias (%)',xlim=(-.5,25.5),ylim=(-2,102))
    ax.grid(axis='y',color='#e2e8f0');ax.legend(frameon=False,ncol=4,loc='upper center',bbox_to_anchor=(.5,-.14))
    fig.supxlabel('Inicial y final: 100 partidas por rival · intermedio: 20 · se unen solo los puntos evaluados',fontsize=10,color='#475569')
    save(fig,'checkpoint-combat')
    print('Saved three PNG figures and three SVG figures.')


if __name__=='__main__':
    main()
