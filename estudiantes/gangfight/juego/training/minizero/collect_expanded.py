"""Audit the expanded root banks, frozen training recipe and new paired duels."""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

def module(name,filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    result=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


focused=module('expanded_focused','collect_focused.py')
plan=module('expanded_plan','prepare_expanded.py')

base = focused.base
replan = focused.replan
FILES = [('source-frozen.txt','source_sha256'),('proxy-frozen.txt','proxy_sha256'),
         ('initial-response.txt','parent_response_sha256'),('candidate-frozen.txt','candidate_sha256'),
         ('previous-candidate.txt','previous_candidate_sha256'),('old-roots.jsonl','old_roots_sha256'),
         ('collection-plan.json','plan_sha256'),('evaluation-plan.json','schedule_sha256'),('protocol.json','protocol_sha256')]


def validate_pairs(roots, schedule, proxy_weights):
    episodes = {(r['seed'],r['seat']):r for r in schedule}
    groups = defaultdict(list)
    for root in roots:
        key = root['seed'],root['seat']
        if key not in episodes:
            raise ValueError('Root is outside the reserved collection cohort')
        expected = episodes[key]
        split = 'train' if expected['phase']=='training' else 'validation'
        if root['split']!=split or root['collection_profile']!=expected['profile']:
            raise ValueError('Root split or behavior provenance mismatch')
        if root['horizon_ticks']!=60 or root['tick']<100 or root['tick']+60>=500 or not root['interaction_flags']:
            raise ValueError('Invalid interaction root or timeout cut')
        if root['continuation_mode'] not in ['hold','replan']:
            raise ValueError('Expanded roots must use the full-action teacher')
        if root['continuation_samples']!=(4 if root['continuation_mode']=='replan' else 1):
            raise ValueError('Wrong uniform Monte Carlo precision')
        replan.validate_targets(root,proxy_weights)
        groups[root['seed'],root['seat'],root['tick']].append(root)
    for pair in groups.values():
        if len(pair)!=2 or {r['continuation_mode'] for r in pair}!={'hold','replan'}:
            raise ValueError('Missing or duplicate held-macro control')
        if any(pair[0][f]!=pair[1][f] for f in ['features','opponent_features','interaction_flags','collection_profile']):
            raise ValueError('Paired controls do not share the physical root')
    counts=Counter((seed,seat) for seed,seat,tick in groups)
    for key,n in counts.items():
        if n>episodes[key]['max_states']:
            raise ValueError('Collection exceeded its state budget')
    return groups


def validate(source):
    m=json.loads((source/'run.json').read_text())
    if not m['complete'] or m['status']!='measured':
        raise ValueError('Expanded run has not completed measurement')
    if (m['collected'],m['validated'],m['optimizer_updates'],m['evaluated'])!=(16,8,8192,352):
        raise ValueError('Incomplete expansion/training/evaluation schedule')
    weights={}
    for name,key in FILES:
        data=(source/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=m[key]:
            raise ValueError('Artifact checksum mismatch: '+name)
        if name in ['proxy-frozen.txt','initial-response.txt','candidate-frozen.txt','previous-candidate.txt']:
            lines=data.decode().splitlines()
            if lines[:2]!=['GangFightAlbatross-v1','25 16 16'] or len(lines[3:])!=705 or int(lines[2].split()[1])!=24:
                raise ValueError('Network architecture or played-game counter changed')
            weights[name]=list(map(float,lines[3:]))
            if any(not focused.math.isfinite(v) for v in weights[name]):
                raise ValueError('Non-finite learned weight')
    previous=Path(__file__).with_name('albatross-focused-training-v1')
    pm,pr,old_verified,pv,pw=focused.validate(previous)
    for name in ['proxy-frozen.txt','initial-response.txt','source-frozen.txt']:
        if (source/name).read_bytes()!=(previous/name).read_bytes():
            raise ValueError('Frozen parent differs from the previous experiment')
    if (source/'previous-candidate.txt').read_bytes()!=(previous/'candidate-frozen.txt').read_bytes():
        raise ValueError('Previous-candidate comparison changed its weights')
    old=base.rows(source/'old-roots.jsonl')
    if old!=old_verified or len(old)!=21 or m['old_roots']!=21:
        raise ValueError('Old training bank differs from the archived targets')
    schedule=plan.collection_schedule()
    if json.loads((source/'collection-plan.json').read_text())['rounds']!=schedule:
        raise ValueError('Collection differs from fixed environment schedule')
    new=base.rows(source/'new-roots.jsonl')
    fresh=base.rows(source/'validation-roots.jsonl')
    if any(r['seed'] not in range(76001,76009) for r in new) or any(r['seed'] not in range(77001,77005) for r in fresh):
        raise ValueError('Target bank contains roots from another split')
    groups=validate_pairs(new+fresh,schedule,weights['proxy-frozen.txt'])
    new_train=[r for r in new if r['continuation_mode']=='replan']
    validation=[r for r in fresh if r['continuation_mode']=='replan']
    if len(new_train)!=m['train_roots'] or len(validation)!=m['validation_roots']:
        raise ValueError('Missing accepted target states')
    if len(new_train)<16 or len(validation)<6 or len({r['collection_profile'] for r in new_train})<3:
        raise ValueError('Insufficient expanded data coverage')
    if {r['seed'] for r in old+new}.intersection(r['seed'] for r in fresh):
        raise ValueError('Held-out environment leaked into training')
    records=base.rows(source/'rounds.jsonl')
    if len(records)!=376:
        raise ValueError('Missing measured episodes')
    for r,expected in zip(records[:24],schedule):
        v=r['metrics']
        actual=dict(phase=r['phase'],index=r['index'],seed=v['seed'],seat=v['seat'])
        if actual!={k:expected[k] for k in actual} or r['variant']!='collection-profile'+str(expected['profile']) or r['true_temperature']!=expected['true_temperature']:
            raise ValueError('Collection round pairing mismatch')
        n=sum((seed,seat)==(v['seed'],v['seat']) for seed,seat,tick in groups)
        if v['gate_failures'] or v['budget_fallbacks']:
            if n:raise ValueError('Rejected episode exported targets')
        elif v['oracle_evaluations']!=n*2304 or v['continuation_prefix_checks']!=n*2048:
            raise ValueError('Uniform root rollout or prefix count mismatch')
    evaluation=plan.evaluation_schedule()
    if json.loads((source/'evaluation-plan.json').read_text())['rounds']!=evaluation:
        raise ValueError('Evaluation differs from preregistered schedule')
    for r,expected in zip(records[24:],evaluation):
        v=r['metrics']
        actual=dict(index=r['index'],variant=r['variant'],opponent=r['opponent'],true_temperature=r['true_temperature'],seed=v['seed'],seat=v['seat'])
        if r['phase']!='evaluation' or actual!=expected:
            raise ValueError('Missing paired evaluation duel')
        if v['oracle_evaluations'] or v['albatross_examples']:
            raise ValueError('Evaluation searched or trained')
        if r['variant'].endswith('oracle') and v['final_temperature']!=r['true_temperature']:
            raise ValueError('Oracle diagnostic used the wrong temperature')
    protocol=json.loads((source/'protocol.json').read_text())
    if protocol['training']['updates']!=8192 or protocol['training']['learning_rate']!=.003 or protocol['training']['anchor_every']!=4:
        raise ValueError('Training recipe changed')
    return m,records,old,new_train,validation,weights


def coverage(roots):
    return dict(states=len(roots),environment_seeds=sorted({r['seed'] for r in roots}),
        profiles=dict(sorted(Counter(r['collection_profile'] for r in roots).items())),
        overlapping_flags={name:sum(bool(r['interaction_flags']&flag) for r in roots)
                           for name,flag in [('near',1),('edge',2),('grip',4),('recovery',8)]})


def collect(source,output):
    m,records,old,new,validation,weights=validate(source)
    fits={split:{name:focused.fit_metrics_two(roots,weights[name],weights['initial-response.txt'])
                 for name in ['initial-response.txt','previous-candidate.txt','candidate-frozen.txt']}
          for split,roots in [('old-train',old),('new-train',new),('fresh-validation',validation)]}
    fit_profiles={str(profile):{name:focused.fit_metrics_two(roots,weights[name],weights['initial-response.txt'])
                                for name in ['initial-response.txt','candidate-frozen.txt']}
                  for profile in range(1,5)
                  if (roots:=[r for r in validation if r['collection_profile']==profile])}
    groups=base.summarize(records)
    totals=[]
    for variant in plan.VARIANTS:
        selected=[g for g in groups if g['variant']==variant]
        item=dict(variant=variant,**{k:sum(g[k] for g in selected) for k in ['rounds','wins','losses','draws']})
        item['mean_score']=(item['wins']+.5*item['draws'])/item['rounds']
        totals.append(item)
    comparisons=[focused.paired_comparison(records,left,right) for left,right in [
        ('candidate-adaptive','parent-adaptive'),('candidate-adaptive','v3'),
        ('candidate-adaptive','previous-adaptive'),('candidate-fixed','parent-fixed'),
        ('candidate-oracle','parent-oracle'),('candidate-adaptive','candidate-fixed')]]
    collection=[r['metrics'] for r in records[:24]]
    simulation=dict(physical_rollouts=sum(v['oracle_evaluations'] for v in collection),
                    prefix_checks=sum(v['continuation_prefix_checks'] for v in collection))
    cov=dict(new_training=coverage(new),fresh_validation=coverage(validation))
    teacher_signal={name:replan.signal(roots) for name,roots in [('old-train',old),('new-train',new),('fresh-validation',validation)]}
    analysis=dict(coverage=cov,teacher_signal=teacher_signal,fit=fits,validation_by_profile=fit_profiles,simulation=simulation,totals=totals,evaluation=groups,paired=comparisons)
    output.mkdir(parents=True,exist_ok=True)
    for name in [n for n,k in FILES]+['run.json','rounds.jsonl','new-roots.jsonl','validation-roots.jsonl']:
        shutil.copy2(source/name,output/name)
    (output/'analysis.json').write_text(json.dumps(analysis,indent=2)+'\n')
    lines=['# Albatross: ampliar situaciones y comprobar generalización','',
        f"Unity {m['unity_version']}, {m['processor']}. Duración: {m['wall_seconds']:.1f} s. Se aceptaron {m['accepted_training']}/16 episodios de entrenamiento y {m['accepted_validation']}/8 de validación. Estados: 21 anteriores + {len(new)} nuevos de entrenamiento; {len(validation)} nuevos de validación. Actualizaciones: 8,192. Duelos finales: 352.",'',
        '## Qué cambia','',
        'La candidata vuelve a comenzar desde la respuesta anterior de albatross-continuation-v2. Mantiene 705 parámetros, 8,192 actualizaciones a tasa 0.003, y anclaje a política y valor del padre a τ5 una de cada cuatro actualizaciones. La candidata rechazada del ensayo focalizado se evalúa congelada como diagnóstico, pero no inicializa este ajuste. El contador heredado permanece en 24 episodios; los ajustes offline se cuentan aparte.','',
        'Cada ajuste elige con igual probabilidad el banco anterior o el nuevo, y luego un estado uniforme de ese banco. Esta ponderación cambia junto con los datos; no se aísla causalmente cada componente. Los objetivos de búsqueda abarcan las 16×16 acciones, temperaturas 0/10, horizonte 1.2 s y primera macro común 0.2 s. Después deciden las políticas padre/proxy congeladas cada 0.2 s. Se conserva un control de macro sostenida por estado. Las cuatro muestras por celda nueva se promedian antes del softmax; el banco anterior conserva su precisión mixta de cuatro/ocho.','',
        '## Cobertura observada','',
        '| Cohorte nueva | Estados | Semillas | Perfil 1 atacar | Perfil 2 agarrar/cargar | Perfil 3 retirarse/volver al centro | Perfil 4 v3 | Cerca | Borde | Agarre | Recuperación |',
        '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for name,c in cov.items():
        f=c['overlapping_flags'];p=c['profiles']
        lines.append(f"| {name} | {c['states']} | {', '.join(map(str,c['environment_seeds']))} | {p.get(1,0)} | {p.get(2,0)} | {p.get(3,0)} | {p.get(4,0)} | {f['near']} | {f['edge']} | {f['grip']} | {f['recovery']} |")
    lines+=['','Las categorías físicas se superponen. Los guiones solo generan estados para el experimento; no se incorporan al jugador ni al rival desplegado. Perfil 3 deja recuperar un KO, vuelve al centro al acercarse al borde y alterna retirada, salto, golpe, agarre y giro. Perfil 4 usa la política v3 congelada. No se garantiza conseguir todas las situaciones deseadas: se informa la cobertura realmente observada.','',
        f"Ramas físicas nuevas: {simulation['physical_rollouts']:,}. Comprobaciones del prefijo común: {simulation['prefix_checks']:,}. Fallos: {m['gate_failures']}; presupuestos agotados: {m['budget_fallbacks']}. Se excluyen episodios completos si fallan. Las tolerancias físicas y el corte temporal no se relajan.",'',
        '## Ajuste a objetivos aproximados','',
        '| Datos | Modelo | KL política ↓ | MSE valor ↓ | Regret argmax ↓ | Cambia acción τ0/τ10 |',
        '|---|---|---:|---:|---:|---:|']
    for split,models in fits.items():
        for name,g in models.items():
            lines.append(f"| {split} | {name} | {g['policy_kl']:.6f} | {g['value_mse']:.6f} | {g['argmax_utility_regret']:.6f} | {g['temperature_action_changes']} / {g['states']} |")
    lines+=['','| Objetivos de búsqueda | Estados | Cambia acción τ0/τ10 | Cambios con margen ≥0.005 | Variación total media |',
            '|---|---:|---:|---:|---:|']
    for name,g in teacher_signal.items():
        lines.append(f"| {name} | {g['states']} | {g['changed_actions']} | {g['exploratory_robust_states']} | {g['mean_target_total_variation']:.6f} |")
    lines+=['','Los cambios del objetivo describen sensibilidad de las etiquetas, no fuerza de la red. El margen es exploratorio y las cuatro muestras por celda no dan una garantía de estabilidad del argmax.']
    lines+=['','| Perfil de validación | Modelo | Estados | KL política ↓ | Regret argmax ↓ |','|---|---|---:|---:|---:|']
    for profile,models in fit_profiles.items():
        for name,g in models.items():
            lines.append(f"| {profile} | {name} | {g['states']} | {g['policy_kl']:.6f} | {g['argmax_utility_regret']:.6f} |")
    lines+=['','El desglose por perfil contiene muy pocos estados por fila y es exclusivamente descriptivo. No se usa para elegir modelos ni demuestra generalización por tipo de conducta.']
    lines+=['','Las métricas anteriores comparan contra utilidades aproximadas del crítico, no probabilidades reales de victoria. Las semillas de validación 77001–77004 no se utilizan para entrenar ni seleccionar checkpoints. Se evalúa el ajuste final fijado previamente. Los estados del mismo episodio y las dos posiciones comparten semilla y no son observaciones independientes.','',
        '## Duelos con semillas nuevas','',
        'Semillas 78001–78008, ambas posiciones y límite 20 s. Rivales proxy τ0, proxy τ10 y MiniZero v3. No hay búsqueda ni aprendizaje durante estos duelos. Cada variante ordinaria juega las mismas 48 condiciones; oracle solo juega 32 contra los proxies de temperatura conocida y no es directamente comparable a los totales de 48.','',
        '| Variante | Duelos | Victorias | Derrotas | Empates | Puntuación media |','|---|---:|---:|---:|---:|---:|']
    for g in totals:
        lines.append(f"| {g['variant']} | {g['rounds']} | {g['wins']} | {g['losses']} | {g['draws']} | {g['mean_score']:.4f} |")
    lines+=['','| Variante | Rival | V / D / E |','|---|---|---|']
    for g in groups:lines.append(f"| {g['variant']} | {g['opponent']} | {g['wins']} / {g['losses']} / {g['draws']} |")
    lines+=['','## Comparación emparejada','',
        'Victoria=1, empate=0.5, derrota=0. Intervalos percentiles exploratorios: 10,000 remuestreos por semilla de entorno (Random95), manteniendo juntos rivales y posiciones. Solo hay ocho grupos y se realizan varias comparaciones; no son una prueba concluyente de superioridad general. Hay una única semilla de ajuste (91): estos intervalos no incluyen variación entre entrenamientos.','',
        '| Comparación | Condiciones | Mejor / peor / igual | Diferencia media | Intervalo exploratorio 95% |','|---|---:|---|---:|---|']
    for g in comparisons:
        lo,hi=g['exploratory_seed_bootstrap_95']
        lines.append(f"| {g['left']} vs {g['right']} | {g['rounds']} | {g['better']} / {g['worse']} / {g['equal']} | {g['mean_score_delta']:+.4f} | [{lo:+.4f}, {hi:+.4f}] |")
    main=comparisons[0]
    old_fit=fits['fresh-validation']['initial-response.txt']
    new_fit=fits['fresh-validation']['candidate-frozen.txt']
    lines+=['','## Lectura y límites','',
        f"En los {len(validation)} estados nuevos de validación, la KL de política pasa de {old_fit['policy_kl']:.6f} a {new_fit['policy_kl']:.6f}, el regret del argmax de {old_fit['argmax_utility_regret']:.6f} a {new_fit['argmax_utility_regret']:.6f}, pero el MSE del valor sube de {old_fit['value_mse']:.6f} a {new_fit['value_mse']:.6f}. La búsqueda cambia la acción objetivo entre temperaturas en {teacher_signal['fresh-validation']['changed_actions']}/{len(validation)} estados; la candidata lo hace en {new_fit['temperature_action_changes']}/{len(validation)}. Ajustar mejor las probabilidades no equivale a aprender esas decisiones condicionales.", '',
        f"Frente al padre adaptativo, la nueva candidata mejora en {main['better']} duelos, empeora en {main['worse']} e iguala en {main['equal']}; diferencia de puntuación {main['mean_score_delta']:+.4f}. Se debe valorar junto con las regresiones por rival, el error de valor y la incertidumbre de estas ocho semillas.",'',
        'Se conservan los pesos anteriores y la candidata separada. Esta corrida no promueve automáticamente un rival. Ampliar estados no corrige por sí solo la aproximación del crítico ni la limitada observación de 24 características. El proxy y el estimador de temperatura siguen congelados. Conviene estudiar por separado el ajuste de política y valor; el aumento del error del valor señala una regresión, pero este ensayo no identifica su causa. Las etiquetas nuevas proceden de trayectorias diversas, pero las continuaciones todavía usan la respuesta padre; no se implementó un árbol MCTS completo ni se cambió a otra arquitectura.','',
        'Las victorias de esta corrida solo deben compararse entre variantes sobre sus condiciones comunes. Comparar directamente con totales de corridas anteriores mezclaría semillas diferentes. El protocolo y los calendarios se fijaron antes de recoger los datos. Se verifican hashes de pesos, banco anterior, protocolo y calendarios, muestras crudas, promedios, controles, cobertura y todos los emparejamientos antes de generar este informe.']
    (output/'RESULTADOS.md').write_text('\n'.join(lines)+'\n')
    return analysis


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(collect(args.source,args.output),indent=2))
