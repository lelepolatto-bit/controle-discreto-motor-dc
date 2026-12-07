"""Auditoria offline da campanha: somente leitura de fontes e dados existentes.

Nao importa a interface de acionamento, nao abre serial e nao ajusta o firmware.
Reutiliza o auditor CSV e o modelo historico sem reestimar sobre a validacao.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

import numpy as np
from scipy.optimize import least_squares

from audit_csv import audit_csv, REQUIRED_COLUMNS
from analyze_bench import motion_window, mechanical_fit
from identify_motor import model_prediction, metrics, simulate
from plot_csv import read_csv


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save_new(path, value):
    with Path(path).open('x', encoding='utf-8') as file:
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write('\n')


def tetra_properties(triangles):
    """Integra tetraedros orientados (0,a,b,c), densidade unitaria."""
    points = np.asarray(triangles, dtype=float)
    a,b,c = points[:,0],points[:,1],points[:,2]
    volumes = np.einsum('ij,ij->i',a,np.cross(b,c))/6
    volume = float(np.sum(volumes))
    if volume <= 0:
        raise ValueError('Volume orientado nao positivo; confira fechamento/orientacao.')
    sums = points.sum(axis=1)
    center = np.sum(volumes[:,None]*sums/4,axis=0)/volume
    second = np.zeros((3,3))
    for i in range(3):
        for j in range(3):
            same = np.sum(points[:,:,i]*points[:,:,j],axis=1)
            second[i,j] = np.sum(volumes*(sums[:,i]*sums[:,j]+same)/20)
    inertia_origin = np.trace(second)*np.eye(3)-second
    inertia_center = inertia_origin-volume*(np.dot(center,center)*np.eye(3)-np.outer(center,center))
    return volume,center,inertia_origin,inertia_center


def audit_stl(path, density=1240):
    raw=Path(path).read_bytes()
    if len(raw)>=84 and 84+50*struct.unpack_from('<I',raw,80)[0]==len(raw):
        count=struct.unpack_from('<I',raw,80)[0]
        dtype=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attribute','<u2')])
        triangles=np.frombuffer(raw,dtype=dtype,count=count,offset=84)['vertices'].astype(float)
        kind='binary'
    else:
        numbers=re.findall(rb'\bvertex\s+([-+\deE.]+)\s+([-+\deE.]+)\s+([-+\deE.]+)',raw)
        if not numbers or len(numbers)%3:
            raise ValueError('Formato STL nao reconhecido.')
        triangles=np.asarray(numbers,dtype=float).reshape(-1,3,3)
        kind='ASCII'
    _,ids=np.unique(np.round(triangles.reshape(-1,3),9),axis=0,return_inverse=True)
    faces=ids.reshape(-1,3)
    edges=np.concatenate((faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]))
    sorted_edges=np.sort(edges,axis=1)
    _,inverse,counts=np.unique(sorted_edges,axis=0,return_inverse=True,return_counts=True)
    signs=np.where(edges[:,0]<edges[:,1],1,-1)
    winding=np.bincount(inverse,weights=signs)
    closed=bool(np.all(counts==2))
    oriented=bool(np.all(winding==0))
    if not closed or not oriented:
        raise ValueError('Malha nao fechada/orientada para integrar massa.')
    volume,center,origin,centroid=tetra_properties(triangles)
    return {'fonte':str(path),'sha256':sha256(path),'formato':kind,'triangulos':len(triangles),
            'malha_fechada_por_arestas':closed,'orientacao_consistente_por_arestas':oriented,
            'verificacao_auto_intersecoes':False,
            'unidades':'mm assumidos por coerencia com dimensoes informadas; STL nao declara unidade',
            'dimensoes_mm':np.ptp(triangles.reshape(-1,3),axis=0).tolist(),
            'volume_cm3':volume/1000,'centro_volume_mm':center.tolist(),
            'densidade_hipotetica_kg_m3':density,'massa_solida_teorica_kg':volume*density*1e-9,
            'inercia_centro_kg_m2':(centroid*density*1e-15).tolist(),
            'inercia_origem_kg_m2':(origin*density*1e-15).tolist(),
            'j_z_centro_geometrico_kg_m2':float(centroid[2,2]*density*1e-15),
            'massa_real_medida':False,'eixo_de_montagem_confirmado':False,
            'status':'Geometria solida hipotetica, nao J real nem J equivalente.'}


def calibration_for(metadata):
    if isinstance(metadata.get('calibracao'),dict):
        return tuple(metadata['calibracao'][k] for k in ('vref_v','zero_v','sensibilidade_v_por_a'))
    for key in ('zero_tensao_v','zero_v'):
        if key in metadata:
            return (metadata.get('vref_v',metadata.get('vref_nominal_v',5)),metadata[key],
                    metadata.get('sensibilidade_v_por_a',metadata.get('sensibilidade_nominal_v_a',.1)))
    return None


def audit_dataset(path):
    result=audit_csv(path)
    with Path(path).open(newline='',encoding='utf-8-sig') as file:
        rows=list(csv.DictReader(file))
    full={'intervalo_amostra_ms','encoder_delta'}.issubset(rows[0])
    result['delta_encoder_no_csv']=full
    meta_path=Path(path).with_suffix('.json')
    metadata=json.loads(meta_path.read_text()) if meta_path.exists() else {}
    calibration=calibration_for(metadata)
    errors={'tempo_arduino':0 if full else None,'rpm_por_delta':0 if full else None,
            'delta_por_contagem_contigua':0 if full else None,
            'angulo':0 if 'angulo_graus' in rows[0] else None,
            'corrente_calibrada':0 if calibration and any(r.get('corrente_a','').strip() for r in rows) else None}
    for index,row in enumerate(rows):
        count=int(row['encoder_contagens'])
        if 'angulo_graus' in row and abs(float(row['angulo_graus'])-(count%1440)*360/1440)>1.1e-6:
            errors['angulo']+=1
        if full:
            dt=int(row['intervalo_amostra_ms']);delta=int(row['encoder_delta'])
            if abs(float(row['velocidade_rpm'])-delta*60000/(dt*1440))>1.1e-6:
                errors['rpm_por_delta']+=1
            if index:
                previous=rows[index-1]
                actual=(int(row['tempo_arduino_ms'])-int(previous['tempo_arduino_ms']))&0xffffffff
                if abs(actual/1000-(float(row['tempo_s'])-float(previous['tempo_s'])))>1e-6:
                    errors['tempo_arduino']+=1
                difference=(count-int(previous['encoder_contagens']))&0xffffffff
                if difference>=0x80000000:difference-=0x100000000
                if actual==dt and difference!=delta:errors['delta_por_contagem_contigua']+=1
        if calibration and row.get('corrente_a','').strip():
            vref,zero,sensitivity=calibration
            expected=(int(row['corrente_adc'])*vref/1023-zero)/sensitivity
            if abs(float(row['corrente_a'])-expected)>1.1e-6:errors['corrente_calibrada']+=1
    result['consistencia_calculos']=errors
    result['calibracao_recalculavel_por_sidecar']=calibration is not None
    return result


def check_claims(root):
    checks=[]
    for folder in ('dados','docs'):
        for path in sorted((root/folder).rglob('*.json')):
            if 'identificacao' in path.parts:continue
            data=json.loads(path.read_text())
            if isinstance(data,dict) and data and all(isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v) for v in data.values()):
                pairs=[(root/name,digest,'manifesto') for name,digest in data.items()]
            else:
                pairs=[]
                if isinstance(data,dict):
                    for key in ('csv_sha256','sha256_csv'):
                        if key in data:
                            name=data.get('arquivo_csv')
                            target=root/name if name else path.with_suffix('.csv')
                            pairs.append((target,data[key],key))
                    if 'sha256' in data:
                        name=data.get('arquivo',data.get('csv'))
                        if name:
                            candidate=Path(name)
                            if not candidate.is_absolute():
                                candidate=root/candidate if (root/candidate).exists() else path.parent/candidate
                            pairs.append((candidate,data['sha256'],'sha256'))
                    for item in data.get('arquivos',{}).values():
                        if isinstance(item,dict) and 'caminho' in item and 'sha256' in item:
                            pairs.append((root/item['caminho'],item['sha256'],'arquivos'))
            for target,expected,origin in pairs:
                exists=target.exists()
                actual=sha256(target) if exists else None
                checks.append({'declaracao':str(path.relative_to(root)),'alvo':str(target),
                               'campo':origin,'esperado':expected,'obtido':actual,
                               'status':'igual' if actual==expected else 'divergente' if exists else 'ausente'})
    return checks


def correlation(x,y,lag):
    a=x[:-lag] if lag else x
    b=y[lag:] if lag else y
    if len(a)<3 or np.std(a)==0 or np.std(b)==0:return None
    return float(np.corrcoef(a,b)[0,1])


def historical_model(root):
    folder=root/'dados/modelagem/bancada_20261114'
    history=json.loads((root/'docs/modelagem/bancada_20261114/resultados.json').read_text())
    model=history['modelo_pwm_rpm']
    result={'modelo_congelado':model,'ke_historico_condicional':.046061770647127395,
            'observacao':'Nenhuma reestimacao usando validacao; intervalo de confianca fisico nao fornecido.'}
    for name in ('02_ajuste','03_validacao'):
        times,pwm,speed,current,dt=motion_window(read_csv(folder/(name+'.csv')))
        predicted=model_prediction(pwm,speed,model)
        error=speed-predicted
        after_change=np.zeros(len(times),dtype=bool)
        for index in np.flatnonzero(np.diff(pwm)!=0)+1:
            after_change[index:index+round(.3/dt)]=True
        stat=metrics(speed,predicted)
        scale=model['gain_rpm_saida_por_pwm']*np.ptp(pwm)
        stat.update(escala_normalizacao_rpm=float(scale),
                    rmse_percent_span_modelo=float(stat['rmse_rpm_saida']/scale*100),
                    normalizacao='Amplitude estatica do modelo congelado na faixa local; auditoria retrospectiva, nao criterio pre-registrado.',
                    rmse_transitorio_300ms=float(np.sqrt(np.mean(error[after_change]**2))),
                    rmse_fora_transitorio=float(np.sqrt(np.mean(error[~after_change]**2))),
                    residuos_autocorrelacao={str(k):correlation(error,error,k) for k in (1,2,5,10,20,50)},
                    correlacao_residuo_pwm_mesmo_instante=correlation(error,pwm,0),
                    numero_mudancas_pwm=int(np.count_nonzero(np.diff(pwm))),
                    condicao_inicial='Media das primeiras 0,3 s de RPM da propria janela; declarada, nao estado inicial universal zero.')
        result[name]=stat
    train=motion_window(read_csv(folder/'02_ajuste.csv'))
    initial=float(np.mean(train[2][:30]))
    profile=[]
    for delay in range(4):
        fit=least_squares(lambda pars:simulate(train[1],*pars,train[4],initial,delay)-train[2],
                          [2,-10,.05],bounds=([.01,-300,.002],[10,300,2]),loss='soft_l1',f_scale=5,max_nfev=200)
        error=simulate(train[1],*fit.x,train[4],initial,delay)-train[2]
        profile.append({'atraso_amostras':delay,'tau_s':float(fit.x[2]),'rmse_rpm':float(np.sqrt(np.mean(error**2)))})
    result['perfil_atraso_tau_so_ajuste']=profile
    result['reproducao_regressao_integral']=[mechanical_fit(train[2],train[3],train[4],.046061770647127395,6,w) for w in (.1,.2,.3)]
    result['j_condicional_historico']=history['aproximacao_viscosa_condicional']
    return result


def audit(root, output, stl):
    root=Path(root).resolve();output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    for name in ('historico.json','geometria.json','modelo_historico.json','fontes.json'):
        if (output/name).exists():raise ValueError('Saida ja existe; use outra pasta.')
    inventory=[];tables=[]
    paths=list((root/'dados').rglob('*.csv'))+list((root/'docs').rglob('*.csv'))+list(root.glob('*.csv'))
    for path in sorted(set(paths)):
        if 'identificacao' in path.relative_to(root).parts:continue
        with path.open(newline='',encoding='utf-8-sig') as file:
            columns=next(csv.reader(file),[])
        if not set(REQUIRED_COLUMNS).issubset(columns):
            tables.append({'arquivo':str(path.relative_to(root)),'tipo':'Tabela sem esquema de telemetria', 'sha256':sha256(path)})
            continue
        inventory.append(audit_dataset(path))
    save_new(output/'historico.json',{'datasets':inventory,'tabelas_derivadas':tables,'declaracoes_hash':check_claims(root)})
    save_new(output/'geometria.json',audit_stl(stl))
    save_new(output/'modelo_historico.json',historical_model(root))
    sources={}
    for folder,extensions in (('firmware',('.c','.h','.ini','.hex','.elf')),('dashboard',('.py','.txt'))):
        for path in (root/folder).rglob('*'):
            if path.is_file() and path.suffix in extensions and '__pycache__' not in path.parts:
                sources[str(path.relative_to(root))]=sha256(path)
    archives={}
    for name in ('dashboard.zip','firmware.zip'):
        path=root/name
        with zipfile.ZipFile(path) as archive:
            members=[]
            for info in archive.infolist():
                if info.is_dir():continue
                digest=hashlib.sha256(archive.read(info)).hexdigest()
                current=root/info.filename
                members.append({'arquivo':info.filename,'sha256':digest,'tamanho':info.file_size,
                                'igual_arquivo_atual':digest==sha256(current) if current.is_file() else None})
        archives[name]={'sha256':sha256(path),'membros':members}
    versions={name:importlib.metadata.version(name) for name in ('numpy','scipy','matplotlib','pyserial')}
    save_new(output/'fontes.json',{'utc':datetime.now(timezone.utc).isoformat(),'git':subprocess.check_output(
        ['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'fontes_sha256':sources,
        'arquivos_zip':archives,'versoes_python':versions})
    print('Auditoria offline:',len(inventory),'CSVs de telemetria;',len(tables),'tabelas derivadas.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raiz',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--saida',type=Path,required=True)
    parser.add_argument('--stl',type=Path,required=True)
    args=parser.parse_args()
    audit(args.raiz,args.saida,args.stl)
