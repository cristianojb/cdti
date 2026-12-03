"""Inclui avisos dos componentes distribuídos no executável."""
from importlib import metadata
from pathlib import Path
import shutil
import sys

target=Path(sys.argv[1])/'THIRD-PARTY'
target.mkdir(exist_ok=True)
python_license=Path(sys.base_prefix)/'LICENSE.txt'
if not python_license.is_file():raise FileNotFoundError('Licença do Python não encontrada.')
shutil.copy2(python_license,target/'Python-LICENSE.txt')
for package in ('cryptography','XlsxWriter','PyInstaller'):
    distribution=metadata.distribution(package)
    found=[]
    for file in distribution.files:
        if any(word in file.name.casefold() for word in ('license','copying')) and not str(file).endswith('.py'):
            source=distribution.locate_file(file)
            if source.is_file():
                folder=target/package;folder.mkdir(exist_ok=True)
                shutil.copy2(source,folder/file.name);found.append(file.name)
    if not found:raise RuntimeError('Aviso de licença não encontrado: '+package)
