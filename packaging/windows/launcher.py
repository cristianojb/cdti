"""Entrada do aplicativo empacotado; não importa a base antes de definir o caminho."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback
import webbrowser

VERSION = '1.1.0'


def options(argv=None):
    parser = argparse.ArgumentParser(description='CDTI — servidor de reservas')
    parser.add_argument('--serve', action='store_true', help='Executar o servidor HTTP')
    parser.add_argument('--open', action='store_true', help='Abrir o sistema no navegador')
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--data-dir', type=Path, default=Path(os.environ.get('PROGRAMDATA', str(Path.home()))) / 'CDTI')
    parser.add_argument('--self-check', type=Path, help='Gravar diagnóstico do pacote, sem abrir banco de usuários')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('A porta deve estar entre 1 e 65535.')
    return args


def main(argv=None):
    args = options(argv)
    if args.self_check:
        import cryptography
        import xlsxwriter
        import sqlite3
        # __file__ aponta para _internal/packaging/windows no pacote congelado.
        resource_root = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[2]))
        assets = ['index.html','style.css','tab_auth.js','app.js','admin.js','teacher.js','lab_schedule.js','vault.js','academic_csv.js','excel_assets/navigation-controls.xlsx']
        missing = [asset for asset in assets if not (resource_root / asset).is_file()]
        result = dict(version=VERSION,missing=missing,sqlite=sqlite3.sqlite_version,cryptography=cryptography.__version__,xlsxwriter=xlsxwriter.__version__)
        args.self_check.write_text(json.dumps(result,ensure_ascii=False), encoding='utf-8')
        return int(bool(missing))
    if not args.serve:
        webbrowser.open(f'http://localhost:{args.port}')
        return 0
    data = args.data_dir.resolve()
    data.mkdir(parents=True, exist_ok=True)
    os.environ['CDTI_DB'] = str(data / 'cdti.db')
    os.environ['PORT'] = str(args.port)
    sys.stdout = open(data / 'server.log', 'a', encoding='utf-8', buffering=1)
    sys.stderr = open(data / 'server-error.log', 'a', encoding='utf-8', buffering=1)
    try:
        from http.server import ThreadingHTTPServer
        import app
        print(f'CDTI {VERSION}: porta {args.port}; dados em {data}', flush=True)
        ThreadingHTTPServer(('0.0.0.0', args.port), app.Handler).serve_forever()
    except Exception:
        traceback.print_exc()
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
