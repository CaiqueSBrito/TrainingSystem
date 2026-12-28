from pathlib import Path
from hashlib import sha256
from decimal import Decimal
import json,os,re,subprocess,sys
root=Path.cwd()
base=root/'governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017'
out=Path(__file__).resolve().parent
runner=base/'runner-focal-offline-20261211-5'
check=subprocess.run(['sha256sum','--quiet','-c','artefatos.sha256'],cwd=runner,capture_output=True,timeout=30)
assert check.returncode==0,'approved hash mismatch'
ancestors=set()
pid=os.getpid()
while pid>0 and pid not in ancestors:
    ancestors.add(pid)
    try:
        raw=Path(f'/proc/{pid}/stat').read_text();pid=int(raw[raw.rfind(')')+2:].split()[1])
    except (OSError,ValueError):break
matches=[]
python=[]
excluded=[]
for p in Path('/proc').iterdir():
    if not p.name.isdigit() or int(p.name) in ancestors:continue
    try:
        args=(p/'cmdline').read_bytes().split(b'\0');name=(p/'comm').read_text().strip()
        tokens=[a.decode('utf8','replace') for a in args if a]
        # Never emit raw command lines or arbitrary argument values.
        scripts=[Path(t).name for t in tokens if t.endswith('.py') and re.fullmatch(r'[A-Za-z0-9_.-]+',Path(t).name)]
        suspicious=any(t in {'pytest','ragas'} or t.endswith('/pytest') or
            (t.endswith('.py') and any(x in Path(t).name.lower() for x in ('run_corpus','runner','sonda','probe','ragas','test_runtime','test_scenarios'))) for t in tokens)
        if name.startswith(('python','uv')):
            python.append({'pid':int(p.name),'name':name,'scripts':scripts,'candidate_inference':suspicious})
        if suspicious:
            generic = any(t.startswith('/tmp/omp-python-runner-') and Path(t).name.startswith('runner-') for t in tokens)
            unrelated = (p/'cwd').resolve() != root
            if int(p.name)==34435 and generic and unrelated:
                excluded.append({'pid':int(p.name),'reason':'OMP tool runtime in different project; source classified read-only','classification_file':'process-candidate-classification.json'})
            else:
                matches.append({'pid':int(p.name),'name':name,'scripts':scripts})
    except (OSError,ValueError):pass
assert not matches,'possible concurrent inference process'
images={}
for image in ('postgres:17.11-alpine','qdrant/qdrant:v1.20.2'):
    r=subprocess.run(['docker','image','inspect','--format','{{.Id}}',image],capture_output=True,text=True,timeout=20)
    assert r.returncode==0,'required image not local'
    images[image]={'status':'Passou','image_id':r.stdout.strip(),'pull_executed':False}
containers=subprocess.run(['docker','ps','--format','{{.Names}} {{.Image}}'],capture_output=True,text=True,timeout=20)
assert containers.returncode==0
sys.path.insert(0,str(runner))
from execution_guard import ExclusiveSession
with ExclusiveSession(base) as session:
    balance=session.balance()
assert Decimal(balance['charged_usd'])==Decimal('0.00000050')
assert Decimal(balance['retained_usd'])==0
history={str(p.relative_to(base)):sha256(p.read_bytes()).hexdigest() for p in base.rglob('*') if p.is_file() and not p.is_relative_to(out)}
(out/'historico-antes.json').write_text(json.dumps(history,indent=2)+'\n')
result={'status':'Passou','approved_hashes_checked':True,'review_dispatch':'ctx_95832230f315',
    'possible_concurrent_inference_processes':matches,'classified_exclusions':excluded,'python_process_inventory_sanitized':python,
    'third_party_processes_terminated':False,'images':images,'running_container_names_images':containers.stdout.splitlines(),
    'exclusive_lock_acquired_and_released_for_check':True,'history_balance':balance,'historical_files_inventoried':len(history),
    'env_sha256':sha256((root/'.env').read_bytes()).hexdigest()}
(out/'precheck-local.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
