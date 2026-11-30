"""Export timed-run curves, authoritative combat metrics and a reproducible report."""
import csv
from collections import Counter
import json
from pathlib import Path
import statistics

import torch
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

ROOT=Path('results/v1-512x3-25min-2026-11-25-s41')
BEHAVIOR='GangFightFighterV4'


def wilson(wins,n):
    z=1.96
    p=wins/n
    d=1+z*z/n
    center=(p+z*z/(2*n))/d
    radius=z*((p*(1-p)/n+z*z/(4*n*n))**.5)/d
    return max(0,center-radius),min(1,center+radius)


def main():
    summary=json.loads((ROOT/'training-summary.json').read_text())
    timing=summary['timing']
    start=timing['started_unix_seconds']
    acc=EventAccumulator(str(ROOT/'v1-512x3'/BEHAVIOR),size_guidance={'scalars':0}).Reload()
    scalars={tag:[dict(step=p.step,wall_seconds=p.wall_time-start,value=p.value) for p in acc.Scalars(tag)] for tag in acc.Tags()['scalars']}
    (ROOT/'training-scalars.json').write_text(json.dumps(scalars,indent=2))
    with (ROOT/'training-curves.csv').open('w',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['metric','step','learning_seconds','value'])
        for tag,points in scalars.items():
            writer.writerows((tag,p['step'],p['wall_seconds'],p['value']) for p in points)
    evaluations=[]
    stages=[('initial',0,0),('midpoint',summary['midpoint']['elapsed_seconds'],summary['midpoint']['steps'][BEHAVIOR]),('final',timing['learning_seconds'],summary['steps'])]
    for stage,elapsed,steps in stages:
        records=json.loads((ROOT/f'evaluation-{stage}.json').read_text())
        for r in records:
            assert r['observation_count']==526
            events=[json.loads(line) for line in (ROOT/f'evaluation-{stage}-{r["opponent"]}.jsonl').read_text().splitlines()]
            endings=[e for e in events if e['type'] in {'winner','draw','timeout'}][:r['rounds']]
            outcomes=Counter('win' if e['type']=='winner' and e['slot']==0 else 'loss' if e['type']=='winner' else e['type'] for e in endings)
            assert len(endings)==r['rounds'] and dict(outcomes)==r['outcomes'],(stage,r['opponent'],dict(outcomes),r['outcomes'])
            keys={(e['arena'],e['round']) for e in endings}
            selected=[e for e in events if (e['arena'],e['round']) in keys]
            simulated_seconds=sum(e['elapsed_ticks']/50 for e in endings)
            hits=sum(e.get('slot')==0 and e['type'].endswith('_hit') for e in selected)
            low,high=wilson(outcomes['win'],r['rounds'])
            evaluations.append(dict(stage=stage,learning_seconds=elapsed,step=steps,opponent=r['opponent'],rounds=r['rounds'],wins=outcomes['win'],losses=outcomes['loss'],draws=outcomes['draw'],timeouts=outcomes['timeout'],win_rate=outcomes['win']/r['rounds'],wilson_low=low,wilson_high=high,mean_round_seconds=simulated_seconds/len(endings),learner_hits=hits,hits_per_simulated_minute=hits/max(simulated_seconds,1)*60,learner_self_falls=sum(e['type']=='elimination' and e['slot']==0 and e['other']==-1 for e in selected),credited_ejections=sum(e['type']=='elimination' and e['slot']==1 and e['other']==0 for e in selected)))
    (ROOT/'combat-metrics.json').write_text(json.dumps(evaluations,indent=2))
    with (ROOT/'combat-metrics.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(evaluations[0]));writer.writeheader();writer.writerows(evaluations)
    state=torch.load(ROOT/'v1-512x3'/BEHAVIOR/'checkpoint.pt',map_location='cpu')
    actor=sum(t.numel() for k,t in state['Policy'].items() if k.startswith(('network_body.','action_model.')))
    critic=sum(t.numel() for t in state['Optimizer:critic'].values())
    assert actor==804370 and critic==795649,(actor,critic)
    before=[r for r in evaluations if r['stage']=='initial']
    after=[r for r in evaluations if r['stage']=='final']
    before_win=statistics.mean(r['win_rate'] for r in before)
    after_win=statistics.mean(r['win_rate'] for r in after)
    checks=dict(training_seconds=timing['learning_seconds'],steps=summary['steps'],actor_parameters=actor,critic_parameters=critic,parameters_total=actor+critic,periodic_checkpoints=summary['periodic_checkpoints'],verified_combat_rounds=sum(r['rounds'] for r in evaluations),initial_mean_win_rate=before_win,final_mean_win_rate=after_win,delta_mean_win_percentage_points=100*(after_win-before_win))
    (ROOT/'validation.json').write_text(json.dumps(checks,indent=2))
    lines=['# Entrenamiento V1 de 25 minutos','',f'La red entrenó desde cero durante {timing["learning_seconds"]:.3f} segundos de ciclo de aprendizaje y procesó {summary["steps"]:,} decisiones. Se conservaron {summary["periodic_checkpoints"]} guardados periódicos, además de la política inicial, checkpoints por pasos y el modelo final. Arranque y exportación final suman un tiempo total de {timing["total_seconds_including_export"]:.1f} segundos.','',
           'Arquitectura: actor y crítico separados, tres capas de 512 neuronas, activación Swish/SiLU, 526 observaciones V4 y ocho ramas categóricas (18 logits). El actor tiene 804.370 parámetros y el crítico 795.649: 1.600.019 en total. No usa memoria recurrente.','',
           'Se entrenó PPO en CPU nativa, con dos procesos de cuatro arenas, semilla 41, batch 512, buffer 16384 y tres épocas. La mezcla de rivales rota entre chase, edge, random y passive; no se añadió recompensa auxiliar ni se modificó la física. El ejecutable usado es una copia congelada del juego actual, identificada en metadata.json.','',
           '## Desempeño contra bots','',
           '| Rival | Inicial | Intermedio | Final | Cambio inicial a final |', '| --- | --- | --- | --- | --- |']
    for rival in ['passive','random','chase','edge']:
        a=next(r for r in evaluations if r['stage']=='initial' and r['opponent']==rival)
        b=next(r for r in evaluations if r['stage']=='midpoint' and r['opponent']==rival)
        c=next(r for r in evaluations if r['stage']=='final' and r['opponent']==rival)
        lines.append(f'| {rival} | {a["wins"]}/{a["rounds"]} ({100*a["win_rate"]:.1f}%) | {b["wins"]}/{b["rounds"]} ({100*b["win_rate"]:.1f}%) | {c["wins"]}/{c["rounds"]} ({100*c["win_rate"]:.1f}%) | {100*(c["win_rate"]-a["win_rate"]):+.1f} puntos |')
    lines += ['',f'El checkpoint intermedio corresponde a {summary["midpoint"]["elapsed_seconds"]/60:.2f} minutos y {summary["midpoint"]["steps"][BEHAVIOR]:,} decisiones. La media simple de victorias sobre los cuatro rivales pasó de {before_win*100:.1f}% a {after_win*100:.1f}%. Esta media da el mismo peso a cada rival.','',
              'Las evaluaciones usan pesos congelados, muestreo estocástico, semilla base 9001 y cuatro arenas. Inicial y final tienen 100 partidas por rival; la evaluación intermedia tiene 20 por rival y mayor incertidumbre. Se verificaron los resultados contra los eventos del reglamento; agotar el tiempo se cuenta por separado y no como victoria. Los intervalos de Wilson se muestran en las gráficas y los CSV.','',
              '## Lectura de las gráficas','',
              'training-curves.png muestra recompensa media, victorias y cierres por tiempo durante entrenamiento mixto, duración simulada de rondas y experiencias acumuladas. Las líneas tenues son los datos registrados y las gruesas una media móvil de tres intervalos. Un cambio en la recompensa de entrenamiento no sustituye la evaluación contra rivales fijos.','',
              'combat-results.png compara victorias antes y después y desglosa victorias, derrotas, empates y cierres por tiempo del modelo final. checkpoint-combat.png muestra las tres evaluaciones sobre el tiempo real de aprendizaje; las líneas unen únicamente los puntos medidos. No se supone que la mejora sea monótona.','',
              'El experimento cubre una sola semilla de entrenamiento y la arena sin ventilador. Cambiaron arquitectura, observaciones, física y mezcla de rivales respecto de los pilotos anteriores, así que estos resultados no aíslan el efecto de aumentar neuronas y no deben compararse directamente con las tasas históricas V3. Para comprobar robustez conviene repetir con más semillas y variaciones del entorno.','',
              '## Archivos y continuación','',
              'El modelo final es v1-512x3/GangFightFighterV4.onnx. El checkpoint completo v1-512x3/GangFightFighterV4/checkpoint.pt conserva actor, crítico, optimizador y contador de pasos; se puede continuar con resume.sh. Los checkpoints iniciales parciales se destinan a evaluación. Los logs, configuración, huellas del código, TensorBoard, CSV y resultados por ronda se conservaron en esta carpeta.']
    (ROOT/'informe.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(checks,indent=2))


if __name__=='__main__':
    main()
