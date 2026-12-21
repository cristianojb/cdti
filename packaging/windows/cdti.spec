# Executar na raiz: python -m PyInstaller packaging/windows/cdti.spec
from pathlib import Path

root = Path(SPECPATH).parents[1]
static = ['index.html','style.css','tab_auth.js','app.js','admin.js','teacher.js','lab_schedule.js','vault.js','academic_csv.js']
datas = [(str(root / name), '.') for name in static]
datas.append((str(root / 'excel_assets' / 'navigation-controls.xlsx'), 'excel_assets'))
a = Analysis([str(root / 'packaging' / 'windows' / 'launcher.py')],pathex=[str(root)],binaries=[],datas=datas,hiddenimports=[],excludes=['test_support'])
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,[],exclude_binaries=True,name='CDTI-Servidor',debug=False,strip=False,upx=False,console=False)
coll = COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='CDTI')
