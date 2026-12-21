"""Instala, atualiza e desinstala o pacote de teste sem tocar no serviço real."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def run(installer):
    if installer.name!='CDTI-Teste-Isolado.exe':raise ValueError('Use somente o instalador compilado com IsolatedTest.')
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
    from test_backup import Store,contents
    from password_vault import manage_vault
    with tempfile.TemporaryDirectory(prefix='cdti-install-test-') as folder:
        root=Path(folder);application=root/'programa';data=root/'dados';data.mkdir()
        def install():
            subprocess.run([str(installer),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-','/NOICONS','/DIR='+str(application)],check=True,timeout=60)
        install();exe=application/'CDTI-Servidor.exe'
        assert exe.is_file() and (application/'AUTENTICACAO-POR-ABA.md').is_file() and (application/'CHANGELOG.md').is_file()
        store=Store(data/'cdti.db');store.setup('admin123')
        request=store.request(3,dict(kind='avulsa',title='Reserva preservada',dates=['2026-08-03'],slots=[1]))
        store.approve(2,request['id'],1)
        vault=manage_vault(store,1,dict(action='create',name='Cofre preservado',password='segredo-ficticio',notes='Preservar observações'))
        expected=contents(store.path);key=(data/'cdti.db.vault-key').read_bytes()
        install()
        assert contents(store.path)==expected and (data/'cdti.db.vault-key').read_bytes()==key
        report=root/'package.json';subprocess.run([str(exe),'--self-check',str(report)],check=True,timeout=30)
        metadata=json.loads(report.read_text(encoding='utf-8'));assert metadata['version']=='1.1.0' and not metadata['missing']
        with closing(socket.socket()) as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
        base=f'http://127.0.0.1:{port}/api/';tab='a'*32;credential=''
        def api(route,payload=None):
            nonlocal credential
            headers={'Content-Type':'application/json','X-CDTI-Tab':tab}
            if credential:headers['Authorization']='Bearer '+credential
            req=urllib.request.Request(base+route,data=json.dumps(payload).encode() if payload is not None else None,headers=headers)
            with urllib.request.urlopen(req,timeout=10) as response:result=json.load(response)
            if route=='login':credential=result.pop('session_token')
            return result
        process=subprocess.Popen([str(exe),'--serve','--data-dir',str(data),'--port',str(port)])
        try:
            for _ in range(100):
                try:assert api('status')['tab_scoped_auth'];break
                except OSError:
                    if process.poll() is not None:raise RuntimeError((data/'server-error.log').read_text(encoding='utf-8'))
                    time.sleep(.2)
            else:raise RuntimeError('Servidor instalado não iniciou.')
            api('login',dict(login='admin',password='admin123'))
            state=api('state');assert len(state['users'])==4 and any(item['id']==request['id'] and item['status']=='Aprovada' for item in state['requests'])
            result=api('password-vault',dict(action='view',id=vault['id'],current_password='admin123'))
            assert result['password']=='segredo-ficticio' and result['notes']=='Preservar observações'
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)
        assert contents(store.path)==expected and (data/'cdti.db.vault-key').read_bytes()==key
        subprocess.run([str(application/'unins000.exe'),'/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-'],check=True,timeout=60)
        assert not exe.exists() and contents(store.path)==expected and (data/'cdti.db.vault-key').read_bytes()==key
        print(json.dumps(dict(result='OK',version=metadata['version'],checks=['instalação isolada','atualização sobre instalação existente','login com senha preservada','reserva aprovada preservada','cofre e chave preservados','desinstalação preserva todas as tabelas e chave']),ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('installer',type=Path)
    run(parser.parse_args().installer.resolve())
