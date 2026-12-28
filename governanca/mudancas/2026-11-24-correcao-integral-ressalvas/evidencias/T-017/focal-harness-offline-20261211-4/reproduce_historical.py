import hashlib,json,os,pathlib,socket,sys,tarfile,tempfile,traceback
root=pathlib.Path.cwd()
base=root/'governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017'
out=base/'focal-harness-offline-20261211-4'
history={str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest() for d in ('focal-pos-r4-20261211-1','focal-pos-r4-20261211-2','focal-pos-r4-20261211-3','preflight-integrada-2026-12-04') for p in (base/d).rglob('*') if p.is_file()}
(out/'historico-antes.json').write_text(json.dumps(history,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='t017-offline-inspect-') as work:
    snap=pathlib.Path(work)/'snapshot';snap.mkdir()
    with tarfile.open(base/'preflight-integrada-2026-12-04/snapshot-codigo.tar.gz') as f:f.extractall(snap,filter='data')
    expected=json.loads((base/'preflight-integrada-2026-12-04/inventario.json').read_text())['source_hashes']
    assert len(expected)==301 and all(hashlib.sha256((snap/p).read_bytes()).hexdigest()==h for p,h in expected.items())
    os.environ.clear();os.environ.update(HOME=work,LANG='C.UTF-8',LITELLM_LOG='ERROR',LLM_RETRY_ATTEMPTS='1',PYTHONDONTWRITEBYTECODE='1')
    if len(sys.argv)>1:os.environ['LITELLM_LOCAL_MODEL_COST_MAP']='True'
    os.chdir(snap)
    sys.path[:0]=[str(snap)]+[str(p/'src') for p in (snap/'packages').iterdir() if (p/'src').is_dir()]+[str(base/'focal-pos-r4-20261211-2')]
    denied=[]
    def network_denied(*a,**k):
        denied.append('socket');raise RuntimeError('offline')
    socket.socket.connect=network_denied;socket.socket.connect_ex=network_denied;socket.getaddrinfo=network_denied
    import httpx
    from financial_harness import FinancialHarness
    seen=[]
    original=FinancialHarness.send
    def trace(self,client,request,**kwargs):
        seen.append({'method':request.method,'host':request.url.host,'path':request.url.path,'query_names':list(request.url.params.keys()),'timeout':request.extensions.get('timeout'),'stream':kwargs.get('stream')})
        return original(self,client,request,**kwargs)
    FinancialHarness.send=trace
    h=FinancialHarness(pathlib.Path(work)/'ledger','offline-test-key',65536);h.install()
    from training_llm import GeminiModels,ModelSettings,RetryPolicy
    models=GeminiModels(ModelSettings(api_key='offline-test-key',judge_model='gemini/gemini-3.1-flash-lite',retry=RetryPolicy(attempts=1)))
    try:models.judge_injection('synthetic offline boundary input')
    except BaseException as e:
        result={'exception_type':type(e).__name__,'kind':getattr(e,'kind',None),'seen':seen,'socket_attempts':denied,'frames':[{'file':pathlib.Path(f.filename).name,'function':f.name,'line':f.lineno} for f in traceback.extract_tb(e.__traceback__)]}
    finally:h.restore();models.client.close()
    result['ledger']=h.events
    name='diagnostico-rota-local-map.json' if len(sys.argv)>1 else 'diagnostico-import.json'
    (out/name).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
