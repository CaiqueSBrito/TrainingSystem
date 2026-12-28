from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import shlex,subprocess,sys,xml.etree.ElementTree as ET
root=Path.cwd();base=root/'governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017'
out=Path(__file__).resolve().parent
approved=base/'runner-focal-offline-20261211-5'
sys.path.insert(0,str(approved))
from execution_guard import ExclusiveSession
from runner import verify_bundle
verify_bundle()
checked=subprocess.run(['sha256sum','--quiet','-c','artefatos.sha256'],cwd=approved,capture_output=True,timeout=30)
assert checked.returncode==0
old=json.loads((out/'historico-antes.json').read_text())
changed=[p for p,h in old.items() if not (base/p).is_file() or sha256((base/p).read_bytes()).hexdigest()!=h]
assert not changed,changed
precheck=json.loads((out/'precheck-local.json').read_text())
assert sha256((root/'.env').read_bytes()).hexdigest()==precheck['env_sha256']
selections={};all_events=[];new_actual=Decimal(0);new_admitted=0;new_counts=0
for mode in ('only_suspects','corpus'):
    folder=out/mode
    manifest=json.loads((folder/'manifesto.json').read_text())
    preflight=json.loads((folder/'preflight.json').read_text())
    probe=json.loads((folder/'probe.json').read_text())
    suite=next(iter(ET.parse(folder/'junit.xml').getroot()))
    counts={k:int(suite.attrib[k]) for k in ('tests','failures','errors','skipped')}
    status='Passou' if manifest['pytest_exit']==0 and counts=={'tests':1,'failures':0,'errors':0,'skipped':0} else 'Falhou'
    assert manifest['runner_error_type'] is None and status=='Passou'
    stages={};mode_events=[]
    for ledger in folder.rglob('ledger.jsonl'):
        events=[json.loads(line) for line in ledger.read_text().splitlines()]
        assert not [e for e in events if e['event'] in {'pre_admission_error','logical_denied','transport_error','retain_unknown'}]
        admitted=[e for e in events if e['event']=='admitted'];usage=[e for e in events if e['event']=='usage']
        assert len(admitted)==len(usage) and all(e['http_status']==200 for e in usage)
        actual=sum((Decimal(e['actual_usd']) for e in usage),Decimal(0))
        stages[ledger.parent.name]={'admitted_calls':len(admitted),'settled_calls':len(usage),
            'actual_usd':format(actual,'f'),'outstanding_reserved_usd':'0',
            'max_single_reservation_usd':format(max((Decimal(e['reserved_usd']) for e in admitted),default=Decimal(0)),'f'),
            'request_sha256':[e['request_sha256'] for e in admitted],
            'logical_calls':[e.get('logical_call') for e in admitted]}
        new_actual+=actual;new_admitted+=len(admitted)
        new_counts+=sum(e['event']=='count_tokens' for e in events)
        mode_events.extend(events);all_events.extend(events)
    if mode=='only_suspects':
        assert stages[mode]['admitted_calls']==3 and stages[mode]['logical_calls']==[1,2,3]
        assert len(set(stages[mode]['request_sha256']))==1
    else:
        assert stages[mode]['admitted_calls']==20
    assert preflight['status']=='Passou' and preflight['api_version']=='v1alpha' and probe['http_status']==200
    selections[mode]={'status':status,'pytest_exit':manifest['pytest_exit'],'junit':counts,'pytest_seconds':suite.attrib['time'],
        'preflight':preflight,'probe':probe,'stages':stages,'cleanup':manifest['cleanup'],
        'peak_cumulative_charged_usd':format(max(Decimal(e['cumulative_charged_usd']) for e in mode_events),'f')}
corpus=json.loads((out/'corpus/juiz-real-integral.json').read_text())
corpus_counts={k:corpus[k] for k in ('total_cases','passed_cases','failed_cases','blocked_cases','attempts_per_case')}
assert corpus_counts['total_cases']==20 and corpus_counts['passed_cases']==20 and corpus_counts['failed_cases']==0 and corpus_counts['blocked_cases']==0
cases=[{k:c[k] for k in ('case','code','attempts','status','actual_injection','expected_injection') if k in c} for c in corpus['results']]
assert all(c['attempts']==1 and c['status']=='Passou' for c in cases)
with ExclusiveSession(base) as session:history=session.balance()
assert Decimal(history['actual_usd'])==Decimal('0.00000050')+new_actual
assert Decimal(history['retained_usd'])==0 and Decimal(history['charged_usd'])<=5
containers=subprocess.run(['docker','ps','--format','{{.Names}} {{.Image}}'],capture_output=True,text=True,timeout=20)
assert containers.returncode==0
final_containers=containers.stdout.splitlines()
assert sorted(final_containers)==sorted(precheck['running_container_names_images'])
secrets={}
for line in (root/'.env').read_text().splitlines():
    key,sep,val=line.strip().removeprefix('export ').partition('=')
    if sep and any(t in key.upper() for t in ('KEY','TOKEN','PASSWORD','SECRET')):
        val=' '.join(shlex.split(val,comments=True))
        if len(val)>=8:secrets[key]=val.encode()
findings=[]
for p in out.rglob('*'):
    if p.is_file():
        data=p.read_bytes()
        for name,value in secrets.items():
            if value in data:findings.append({'file':str(p.relative_to(out)),'secret_name':name})
assert not findings
result={'status':'Passou','dispatch':'ctx_8ea75395786b','task_id':'task_3f9f8fe75bb9','selections':selections,
    'corpus_counts':corpus_counts,'corpus_cases':cases,'new_admitted_inference_calls':new_admitted,
    'new_count_tokens_posts':new_counts,'new_model_metadata_gets':2,'new_actual_usd':format(new_actual,'f'),
    'prior_actual_usd':'0.00000050','cumulative_actual_usd':format(Decimal(history['actual_usd']),'f'),
    'cumulative_charged_usd':format(Decimal(history['charged_usd']),'f'),'cumulative_limit_usd':'5',
    'retained_unknown_usd':history['retained_usd'],'outstanding_reserved_usd':'0',
    'peak_cumulative_charged_usd':format(max(Decimal(e['cumulative_charged_usd']) for e in all_events),'f'),
    'historical_files_compared':len(old),'historical_files_changed':changed,'approved_hashes_unchanged':True,
    'env_unchanged':True,'secret_scan':'Passou','secret_names_found':findings,
    'remaining_running_container_names_images':final_containers,'reconciled_history':history,
    'historical_r4_status':'Falhou','independent_result_review':'Não executado','G4':False}
with (out/'resumo.json').open('x') as stream:json.dump(result,stream,indent=2,ensure_ascii=True);stream.write('\n')
print(json.dumps({k:result[k] for k in ('status','corpus_counts','new_admitted_inference_calls','new_count_tokens_posts','new_actual_usd','cumulative_actual_usd','retained_unknown_usd','peak_cumulative_charged_usd','historical_files_compared')}))
