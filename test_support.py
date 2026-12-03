"""Dados fictícios exclusivos dos testes; nunca usados pelo instalador HTTP."""
import os
import tempfile
from pathlib import Path

_bootstrap=tempfile.TemporaryDirectory()
_previous=os.environ.get('CDTI_DB')
os.environ['CDTI_DB']=str(Path(_bootstrap.name)/'bootstrap.db')
try:
 from app import Store as ApplicationStore,password
finally:
 if _previous is None:os.environ.pop('CDTI_DB',None)
 else:os.environ['CDTI_DB']=_previous
 _bootstrap.cleanup()

class Store(ApplicationStore):
 def setup(self,p,timetable=None):
  from semester_timetable import legacy_timetable,change_timetable
  with self.db() as c:initial_grid=legacy_timetable(c)
  super().setup(p,initial_grid,dict(year=2026,semester=2,start='2026-08-03',end='2026-12-19'))
  with self.db() as c:
   c.executemany('INSERT INTO users(name,login,role,hash) VALUES(?,?,?,?)',[
    ('Bruno • TI','tecnico','tecnico',password('tec123')),
    ('Ana Martins','professor','professor',password('prof123')),
    ('Carla Souza','coordenador','coordenador',password('coord123'))])
   c.executemany('INSERT INTO courses(id,name,coordinator,coordinator_id) VALUES(?,?,?,?)',[(1,'Análise e Desenvolvimento de Sistemas','Carla Souza',4),(2,'Gestão Empresarial','Carla Souza',4)])
   c.executemany('INSERT INTO subjects(id,name,course,professor,weekday,slots) VALUES(?,?,?,?,?,?)',[(1,'Programação Web',1,3,0,'[1,2]'),(2,'Banco de Dados',1,3,2,'[7,8,9]'),(3,'Informática Aplicada',2,3,4,'[3,4]')])
   c.executemany('INSERT INTO labs(id,name,capacity,abbreviation,display_order) VALUES(?,?,?,?,?)',[(1,'Laboratório 01',30,'01',1),(2,'Laboratório 02',25,'02',2),(3,'Laboratório 03',40,'03',3)])
  # Aplicar as mesmas migrações de cadastro aos dados de teste adicionados.
  ApplicationStore(self.path)
  if timetable is not None:
   with self.db() as c:change_timetable(c,1,timetable,True,1)
