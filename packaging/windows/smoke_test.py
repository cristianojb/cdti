"""Testa o executável em porta/base temporárias, sem instalar tarefa ou firewall."""
import argparse
import base64
from contextlib import closing
import http.cookiejar
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import urllib.request
from io import BytesIO
from zipfile import ZipFile


def run(executable):
    with tempfile.TemporaryDirectory(prefix='cdti-pacote-') as folder:
        root = Path(folder)
        report = root / 'package.json'
        subprocess.run([str(executable),'--self-check',str(report)],check=True,timeout=30)
        metadata = json.loads(report.read_text(encoding='utf-8'))
        assert not metadata['missing'], metadata
        with closing(socket.socket()) as sock:
            sock.bind(('127.0.0.1',0));port = sock.getsockname()[1]
        base = f'http://127.0.0.1:{port}/api/'
        data = root / 'dados'
        client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def api(route,payload=None):
            request=urllib.request.Request(base+route,data=json.dumps(payload).encode() if payload is not None else None,headers={'Content-Type':'application/json'})
            with client.open(request,timeout=20) as response:
                body=response.read()
                return json.loads(body) if response.headers.get_content_type()=='application/json' else body
        def start():
            process=subprocess.Popen([str(executable),'--serve','--data-dir',str(data),'--port',str(port)])
            for _ in range(100):
                try:api('status');return process
                except OSError:
                    if process.poll() is not None:
                        raise RuntimeError((data/'server-error.log').read_text(encoding='utf-8') if (data/'server-error.log').exists() else 'Processo encerrou antes do servidor.')
                    time.sleep(.2)
            process.terminate();process.wait(timeout=10)
            raise RuntimeError('Tempo de inicialização excedido.')
        process=start()
        try:
            assert not api('status')['installed']
            with client.open(f'http://127.0.0.1:{port}/',timeout=10) as response:assert b'/app.js?v=' in response.read()
            api('setup',dict(password='inicial123',semester=dict(year=2027,semester=1,start='2027-02-01',end='2027-06-30'),timetable={'Manhã':[dict(start='07:10',end='07:55')],'Tarde':[],'Noite':[dict(start='18:45',end='19:35')]}))
            api('login',dict(login='admin',password='inicial123'))
            state=api('state');assert len(state['users'])==1 and not state['subjects'] and not state['spaces']
            api('admin',dict(action='create',entity='labs',name='Laboratório do teste',abbreviation='901',capacity=30,category='Sala ambiente',is_classroom=False))
            api('password-vault',dict(action='create',name='Cofre de teste',password='segredo-ficticio',notes='Teste do executável'))
            vault=api('password-vault',dict(action='list'))['vaults'][0]
            def check_vault():
                result=api('password-vault',dict(action='view',id=vault['id'],current_password='inicial123'))
                assert result['password']=='segredo-ficticio' and result['notes']=='Teste do executável'
            check_vault()
            workbook=api('export-lab-schedule')
            with ZipFile(BytesIO(workbook)) as archive:
                assert b'Geral' in archive.read('xl/workbook.xml') and b'Semanal' in archive.read('xl/workbook.xml')
            backup=api('backup');assert backup.startswith(b'SQLite format 3')
            api('restore',dict(file=base64.b64encode(backup).decode(),confirmed=True,backup_current=False))
            api('login',dict(login='admin',password='inicial123'));check_vault()
            process.terminate();process.wait(timeout=10)
            process=start()
            assert api('status')['installed']
            api('login',dict(login='admin',password='inicial123'))
            assert len(api('state')['spaces'])==1
            check_vault()
            print(json.dumps(dict(result='OK',version=metadata['version'],checks=['recursos','instalação limpa','login admin','cadastro laboratório','criptografia dos cofres','exportação Excel','backup/restauração','persistência após reinício']),ensure_ascii=False))
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('executable',type=Path)
    run(parser.parse_args().executable.resolve())
