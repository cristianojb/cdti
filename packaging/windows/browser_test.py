"""Executa a suíte de abas contra o EXE, com dados fictícios e porta temporários."""
import argparse
import ast
from contextlib import closing
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def run(executable,node,playwright,channel):
    root=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root))
    from test_support import Store
    tree=ast.parse((root/'test_tab_auth_ui.py').read_text(encoding='utf-8'))
    script=next(item.value.value for item in ast.walk(tree) if isinstance(item,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='script' for target in item.targets) and isinstance(item.value,ast.Constant))
    with tempfile.TemporaryDirectory(prefix='cdti-abas-exe-') as folder:
        data=Path(folder)
        store=Store(data/'cdti.db');store.setup('admin123')
        with closing(socket.socket()) as listener:
            listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
        process=subprocess.Popen([str(executable),'--serve','--data-dir',str(data),'--port',str(port)])
        try:
            for _ in range(100):
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/status',timeout=2) as response:
                        status=json.load(response)
                    assert status['installed'] and status['tab_scoped_auth'];break
                except OSError:
                    if process.poll() is not None:raise RuntimeError((data/'server-error.log').read_text(encoding='utf-8'))
                    time.sleep(.2)
            else:raise RuntimeError('Servidor empacotado não iniciou.')
            config='const PLAYWRIGHT='+json.dumps(str(playwright))+',BASE='+json.dumps(f'http://127.0.0.1:{port}')+',CHANNEL='+json.dumps(channel)+';\n'
            result=subprocess.run([str(node),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=180)
            if result.returncode:raise RuntimeError(result.stdout+result.stderr)
            print(result.stdout.strip())
        finally:
            if process.poll() is None:process.terminate();process.wait(timeout=10)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('executable',type=Path);parser.add_argument('--node',type=Path,required=True)
    parser.add_argument('--playwright',type=Path,required=True);parser.add_argument('--channel',default='chrome',choices=['chrome','msedge'])
    args=parser.parse_args();run(args.executable.resolve(),args.node.resolve(),args.playwright.resolve(),args.channel)
