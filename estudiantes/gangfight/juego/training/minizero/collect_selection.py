"""Independently verify validation-only checkpoint choice and the sealed final test."""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil


def module(name,filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


expanded=module('selection_expanded','collect_expanded.py')
plan=module('selection_plan','prepare_selection.py')
base=expanded.base


def choose_checkpoint(validation_rows):
    counts={step:dict(updates=step,rounds=0,wins=0,losses=0,draws=0,points=0) for step in plan.CHECKPOINTS}
    for row in validation_rows:
        if row['phase']!='validation' or row['checkpoint_updates'] not in counts:
            raise ValueError('Selection accepts validation rows only')
        result=row['metrics']['winner']
        if result not in [-1,0,1]:raise ValueError('Invalid validation outcome')
        c=counts[row['checkpoint_updates']];c['rounds']+=1
        c['wins']+=result==0;c['losses']+=result==1;c['draws']+=result==-1
        c['points']+=2 if result==0 else 1 if result==-1 else 0
    if any(c['rounds']!=48 for c in counts.values()):raise ValueError('Selection needs48 validation conditions per checkpoint')
    candidates=[counts[s] for s in plan.CHECKPOINTS]
    selected=min(candidates,key=lambda c:(-c['points'],c['updates']))
    return dict(selected_updates=selected['updates'],candidates=candidates)


def verify_seal(selection,seal,selection_hash,selected_hash,validation_hash):
    if selection['selected_sha256']!=selected_hash or selection['validation_sha256']!=validation_hash:
        raise ValueError('Selection does not match frozen model or validation log')
    if seal!={**dict(selection_sha256=selection_hash,selected_sha256=selected_hash,validation_sha256=validation_hash),
               'test_rounds_before_start':0}:
        raise ValueError('Test did not start from the sealed selection')


def validate_schedule(rows,schedule,phase):
    if len(rows)!=len(schedule):raise ValueError('Incomplete '+phase+' schedule')
    for row,expected in zip(rows,schedule):
        v=row['metrics']
        actual={k:row[k] for k in ['index','variant','checkpoint_updates','opponent','true_temperature']}
        actual.update(seed=v['seed'],seat=v['seat'])
        if row['phase']!=phase or actual!=expected:raise ValueError('Wrong '+phase+' pairing')
        if any(v[k] for k in ['gate_failures','budget_fallbacks','oracle_evaluations','albatross_examples']):
            raise ValueError('Duel trained, searched or failed')


def validate(source):
    m=json.loads((source/'run.json').read_text())
    if not m['complete'] or m['status']!='measured' or not m['selection_sealed']:
        raise ValueError('Selection/test job has not completed')
    if (m['optimizer_updates'],m['validated'],m['tested'],m['old_states'],m['new_states'])!=(8192,336,288,21,28):
        raise ValueError('Incomplete training or cohort')
    hashes={}
    for name,key in [('source-frozen.txt','source_sha256'),('proxy-frozen.txt','proxy_sha256'),
                     ('parent-response.txt','parent_sha256'),('old-roots.jsonl','old_roots_sha256'),
                     ('new-roots.jsonl','new_roots_sha256'),('protocol.json','protocol_sha256'),
                     ('validation-plan.json','validation_plan_sha256'),('test-plan.json','test_plan_sha256'),
                     ('selected-response.txt','selected_sha256'),('selection.json','selection_sha256')]:
        h=hashlib.sha256((source/name).read_bytes()).hexdigest();hashes[name]=h
        if h!=m[key]:raise ValueError('Checksum mismatch: '+name)
    previous=Path(__file__).with_name('albatross-expanded-training-v1')
    pm,pr,old,new,pv,pw=expanded.validate(previous)
    for name,original in [('source-frozen.txt','source-frozen.txt'),('proxy-frozen.txt','proxy-frozen.txt'),
                          ('parent-response.txt','initial-response.txt'),('old-roots.jsonl','old-roots.jsonl'),('new-roots.jsonl','new-roots.jsonl')]:
        if (source/name).read_bytes()!=(previous/original).read_bytes():raise ValueError('Frozen training input changed: '+name)
    if m['expanded_final_sha256']!=pm['candidate_sha256']:raise ValueError('Previous final checkpoint provenance changed')
    weights={};checkpoint_hashes={}
    for step in plan.CHECKPOINTS:
        name='checkpoints/'+str(step).zfill(5)+'.txt';data=(source/name).read_bytes();lines=data.decode().splitlines()
        if lines[:2]!=['GangFightAlbatross-v1','25 16 16'] or int(lines[2].split()[1])!=24 or len(lines[3:])!=705:
            raise ValueError('Checkpoint schema or played-game count changed')
        values=list(map(float,lines[3:]));weights[step]=values
        if any(not math.isfinite(v) for v in values):raise ValueError('Non-finite checkpoint')
        checkpoint_hashes[step]=hashlib.sha256(data).hexdigest()
    if checkpoint_hashes[0]!=m['parent_sha256'] or checkpoint_hashes[8192]!=m['last_checkpoint_sha256']:
        raise ValueError('Initial/final checkpoint mismatch')
    if set(p.name for p in (source/'checkpoints').iterdir())!={str(s).zfill(5)+'.txt' for s in plan.CHECKPOINTS}:
        raise ValueError('Unexpected checkpoint set')
    if json.loads((source/'validation-plan.json').read_text())['rounds']!=plan.validation_schedule() or json.loads((source/'test-plan.json').read_text())['rounds']!=plan.test_schedule():
        raise ValueError('Reserved schedule changed')
    validation=base.rows(source/'validation-rounds.jsonl');test=base.rows(source/'test-rounds.jsonl')
    validate_schedule(validation,plan.validation_schedule(),'validation');validate_schedule(test,plan.test_schedule(),'test')
    chosen=choose_checkpoint(validation);selection=json.loads((source/'selection.json').read_text())
    if selection['selected_updates']!=chosen['selected_updates'] or m['selected_updates']!=chosen['selected_updates']:
        raise ValueError('Checkpoint was not selected using validation alone')
    if len(selection['candidates'])!=len(chosen['candidates']):raise ValueError('Missing validation candidate')
    for saved,expected in zip(selection['candidates'],chosen['candidates']):
        if saved!={**expected,'sha256':checkpoint_hashes[expected['updates']]}:
            raise ValueError('Validation selection table changed')
    selected=chosen['selected_updates']
    if (source/'selected-response.txt').read_bytes()!=(source/'checkpoints'/(str(selected).zfill(5)+'.txt')).read_bytes():
        raise ValueError('Selected file is not the validation winner')
    validation_hash=hashlib.sha256((source/'validation-rounds.jsonl').read_bytes()).hexdigest()
    verify_seal(selection,json.loads((source/'test-start.json').read_text()),hashes['selection.json'],hashes['selected-response.txt'],validation_hash)
    training_seeds={r['seed'] for r in old+new}
    validation_seeds={r['metrics']['seed'] for r in validation};test_seeds={r['metrics']['seed'] for r in test}
    if training_seeds&validation_seeds or training_seeds&test_seeds or validation_seeds&test_seeds:
        raise ValueError('Train/validation/test environment leakage')
    protocol=json.loads((source/'protocol.json').read_text())
    if protocol['test']['used_for_selection'] or protocol['test']['used_for_gradients'] or protocol['test']['reselection_after_test']:
        raise ValueError('Test is not reserved for final reporting')
    return m,validation,test,chosen,weights


def summarize(rows):
    result=[]
    for variant in ['selected','parent','v3']:
        r=[x for x in rows if x['variant']==variant];c=Counter(x['metrics']['winner'] for x in r)
        result.append(dict(variant=variant,rounds=len(r),wins=c[0],losses=c[1],draws=c[-1],mean_score=(c[0]+.5*c[-1])/len(r)))
    return result


def collect(source,output):
    m,validation,test,chosen,weights=validate(source)
    rows=[dict(r,phase='evaluation') for r in test]
    comparisons=[expanded.focused.paired_comparison(rows,'selected',right) for right in ['parent','v3']]
    totals=summarize(test);groups=base.summarize(rows)
    previous=Path(__file__).with_name('albatross-expanded-training-v1')
    last_previous=list(map(float,(previous/'candidate-frozen.txt').read_text().splitlines()[3:]))
    reproduction=dict(exact_final_sha_match=m['last_checkpoint_sha256']==m['expanded_final_sha256'],
                      max_final_weight_difference=max(abs(a-b) for a,b in zip(last_previous,weights[8192])))
    analysis=dict(selection=chosen,test_totals=totals,test_groups=groups,test_paired=comparisons,reproduction=reproduction)
    output.mkdir(parents=True,exist_ok=True)
    for name in ['run.json','protocol.json','source-frozen.txt','proxy-frozen.txt','parent-response.txt','old-roots.jsonl','new-roots.jsonl',
                 'validation-plan.json','test-plan.json','validation-rounds.jsonl','test-rounds.jsonl','selection.json','test-start.json','selected-response.txt']:
        shutil.copy2(source/name,output/name)
    shutil.copytree(source/'checkpoints',output/'checkpoints',dirs_exist_ok=True)
    (output/'analysis.json').write_text(json.dumps(analysis,indent=2)+'\n')
    lines=['# Selección por validación y test independiente de Albatross','',
        f"Checkpoint elegido exclusivamente por validación: **{m['selected_updates']} actualizaciones**. Unity {m['unity_version']}, {m['processor']}; duración total {m['wall_seconds']:.1f} s.",'',
        '## Separación de los datos','',
        '| Conjunto | Datos | Uso |','|---|---|---|',
        '| Train | 21 estados anteriores + 28 ampliados; semillas 72001–72006 y 76001–76008 | Gradientes de política/valor y anclaje |',
        '| Validation | Semillas 79001–79008, ambas posiciones y tres rivales; 48 condiciones por checkpoint | Elegir entre siete checkpoints |',
        '| Test | Semillas 80001–80016, ambas posiciones y tres rivales; 96 condiciones por variante | Medir una vez el elegido y referencias congeladas |','',
        'Los ocho estados de validación 770xx y los duelos 750xx/780xx ya inspeccionados pertenecen al desarrollo anterior. No entran en los gradientes ni deciden esta selección. La validación de esta corrida consiste en duelos nuevos, porque el objetivo práctico es jugar mejor y la imitación de etiquetas no garantizó ese resultado.','',
        'El ajuste reutiliza los bancos de train, sin repetir recolección física: 8,192 actualizaciones a tasa 0.003, semilla SGD91, elección equiprobable de banco anterior/nuevo y estado uniforme dentro del banco. Cada cuarta actualización imita política y valor del padre a τ5; el resto aprende los objetivos de búsqueda τ0/τ10. Arquitectura de 705 parámetros y contador heredado24 sin cambios.','',
        '## Regla fijada antes de ejecutar','',
        'Compiten los checkpoints 0, 512, 1,024, 2,048, 4,096, 6,144 y 8,192, todos con inferencia adaptativa. Gana la mayor puntuación de validación: victoria=1, empate=0.5, derrota=0. En un empate de puntuación se escoge el de menos actualizaciones. El checkpoint0 es el padre sin ajustes y puede ganar. No se escoge por pérdida de train, por error de valor, ni por resultados de test.','',
        '| Actualizaciones | Duelos validation | Victorias | Derrotas | Empates | Puntuación media | Elegido |','|---|---:|---:|---:|---:|---:|---|']
    for c in chosen['candidates']:
        lines.append(f"| {c['updates']} | {c['rounds']} | {c['wins']} | {c['losses']} | {c['draws']} | {c['points']/(2*c['rounds']):.4f} | {'Sí' if c['updates']==m['selected_updates'] else ''} |")
    lines+=['','La puntuación ganadora de validación puede ser optimista: se compararon siete checkpoints en solo ocho semillas. No debe presentarse como rendimiento final.','',
        '## Sellado antes del test','',
        f"El elegido se copió a `selected-response.txt`, SHA-256 `{m['selected_sha256']}`. `selection.json` conserva la tabla de validación y el hash de su registro; `test-start.json` guarda el hash de esa selección y del modelo, con cero duelos de test realizados. El test comienza después del sellado y no puede cambiar el checkpoint elegido. Los archivos se crean sin sobrescribir selecciones existentes.",'',
        'El recolector independiente recalcula el ganador usando únicamente las 336 filas de validación, comprueba el desempate, la identidad del archivo seleccionado y ambos sellos. Los datos de test no se pasan a la función de selección.','',
        '## Test final: 16 semillas nuevas','',
        'Todos juegan las mismas 96 condiciones contra proxy τ0, proxy τ10 y v3 congelado, con límite20 s y ambas posiciones. No hay búsqueda, aprendizaje, oracle ni nueva selección durante el test.','',
        '| Modelo | Duelos test | Victorias | Derrotas | Empates | Puntuación media |','|---|---:|---:|---:|---:|---:|']
    for c in totals:lines.append(f"| {c['variant']} | {c['rounds']} | {c['wins']} | {c['losses']} | {c['draws']} | {c['mean_score']:.4f} |")
    if m['selected_updates']==0:
        lines+=['','El elegido y el padre tienen exactamente los mismos pesos porque ganó el checkpoint0. Sus dos filas son una repetición de control del mismo modelo, no dos modelos distintos ni192 observaciones independientes. Cualquier diferencia entre ambas repeticiones debe interpretarse como variación de la ejecución física.']
    lines+=['','| Modelo | Rival | V / D / E |','|---|---|---|']
    for c in groups:lines.append(f"| {c['variant']} | {c['opponent']} | {c['wins']} / {c['losses']} / {c['draws']} |")
    lines+=['','| Comparación test | Mejor / peor / igual | Diferencia media | Intervalo exploratorio95% |','|---|---|---:|---|']
    for c in comparisons:
        lo,hi=c['exploratory_seed_bootstrap_95']
        lines.append(f"| selected vs {c['right']} | {c['better']} / {c['worse']} / {c['equal']} | {c['mean_score_delta']:+.4f} | [{lo:+.4f}, {hi:+.4f}] |")
    lines+=['','Los intervalos remuestrean las 16 semillas de entorno como grupos, conservando dentro de cada grupo posiciones y rivales (10,000 remuestreos, Random95). Son exploratorios: hay pocos grupos, tres tipos de rival y una única semilla de ajuste. No incluyen variación entre entrenamientos.','',
        '## Decisión guardada y límites','',
        f"La decisión permanece en el checkpoint {m['selected_updates']}, cualquiera que sea el resultado de test. No se reelige al padre o a v3 usando el test. La selección experimental no sustituye automáticamente el rival jugable ni sobrescribe pesos anteriores.",'',
        f"Reproducción del checkpoint8192 de la ampliación: coincidencia exacta de hash={reproduction['exact_final_sha_match']}; diferencia máxima de pesos={reproduction['max_final_weight_difference']:.10g}. Se conservan todos los checkpoints y las entradas para revisar la reproducción.",'',
        'La validez del reparto no garantiza mejor fuerza. El crítico y las etiquetas de búsqueda siguen siendo aproximados, y solo se explora una receta de entrenamiento. Tras publicar e inspeccionar este test, cualquier mejora guiada por sus resultados necesitará otras semillas para una evaluación final independiente. Esta corrida conserva la elección por validación y no utiliza su test para orientar una segunda elección.']
    (output/'RESULTADOS.md').write_text('\n'.join(lines)+'\n')
    return analysis


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(collect(args.source,args.output),indent=2))
