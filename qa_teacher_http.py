"""Verificação HTTP exclusiva do servidor de QA isolado na porta 8081."""
import urllib.request, urllib.error, json, secrets

BASE='http://localhost:8081/api/'
def client(login,password):
    c=urllib.request.build_opener();tab=secrets.token_hex(16);credential=''
    def call(path,data=None):
        nonlocal credential
        req=urllib.request.Request(BASE+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json','X-CDTI-Tab':tab,**({'Authorization':'Bearer '+credential} if credential else {})})
        result=json.load(c.open(req))
        if path=='login':credential=result.pop('session_token')
        if path in ('logout','restore'):credential=''
        return result
    call('login',{'login':login,'password':password})
    return call

if __name__=='__main__':
    teacher=client('professor','prof123'); other=client('outro','outro123'); tech=client('tecnico','tec123')
    own=teacher('state'); foreign=other('state')
    assert {s['id'] for s in own['subjects']}=={1,2,3}
    assert [s['id'] for s in foreign['subjects']]==[4]
    assert foreign['requests']==[]
    try: teacher('requests',{'kind':'semanal','subject':4,'slots':[1]})
    except urllib.error.HTTPError as e: assert e.code==400
    else: raise AssertionError('Disciplina de outro professor aceita')
    r=teacher('requests',{'kind':'pontual','subject':2,'slots':[7],'dates':['2026-10-28']})
    try: teacher('reject',{'id':r['id']})
    except urllib.error.HTTPError as e: assert e.code==403
    else: raise AssertionError('Professor conseguiu rejeitar')
    tech('approve',{'id':r['id'],'lab':2})
    teacher('requests',{'kind':'semanal','subject':3,'slots':[3]})
    teacher('requests',{'kind':'avulsa','title':'Oficina QA HTTP','slots':[11],'dates':['2026-10-29']})
    rows=teacher('state')['requests']
    assert {r['status'] for r in rows}=={'Pendente','Aprovada','Rejeitada'}
    assert {r['kind'] for r in rows}=={'semanal','pontual','avulsa'}
    assert all(r['lab'] is None for r in rows if r['status']!='Aprovada')
    assert all(r['lab'] for r in rows if r['status']=='Aprovada')
    print('HTTP QA: leitura isolada entre professores, solicitação indevida bloqueada, rejeição protegida, 3 tipos e 3 estados: OK')
