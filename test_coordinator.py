import unittest,tempfile
from pathlib import Path
from test_support import Store
from admin_ops import manage
class CoordinatorTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'test.db');self.s.setup('admin123')
  with self.s.db() as c:
   c.execute("UPDATE courses SET coordinator='Outro' WHERE id=2")
   c.execute('UPDATE subjects SET professor=4 WHERE id=3')
   c.execute("INSERT INTO courses(id,name,coordinator) VALUES(3,'Invisível','Outro')")
   c.execute("INSERT INTO subjects(id,name,course,professor,weekday,slots) VALUES(4,'Privada',2,3,0,'[1]')")
 def tearDown(self):self.tmp.cleanup()
 def test_scope(self):
  cat=self.s.catalog(4)
  self.assertEqual({c['id'] for c in cat['courses']},{1,2})
  self.assertEqual({s['id'] for s in cat['subjects']},{1,2,3})
 def test_edit_own_course_and_other_teacher_subject(self):
  manage(self.s,4,dict(entity='courses',action='edit',id=1,name='ADS editado',coordinator_id=4))
  manage(self.s,4,dict(entity='subjects',action='edit',id=1,name='Web editado',course=1,professor=3,weekday=0,slots=[1,2]))
  self.assertEqual(manage(self.s,4,dict(entity='subjects',action='view',id=1))['name'],'Web editado')
 def test_no_edit_outside_coordination_or_transfer(self):
  for p in [dict(entity='courses',action='edit',id=2,name='Inválido',coordinator_id=4),dict(entity='subjects',action='edit',id=3,name='Inválido',course=2,professor=4,weekday=4,slots=[3]),dict(entity='subjects',action='edit',id=1,name='Inválido',course=2,professor=3,weekday=0,slots=[1]),dict(entity='users',action='view',id=3),dict(entity='courses',action='delete',id=1,confirmed=True)]:
   with self.assertRaises(PermissionError):manage(self.s,4,p)
  self.assertEqual(manage(self.s,4,dict(entity='subjects',action='view',id=3))['id'],3)
 def test_edit_unassigned_subject(self):
  with self.s.db() as c:c.execute('UPDATE subjects SET professor=NULL WHERE id=1')
  manage(self.s,4,dict(entity='subjects',action='edit',id=1,name='A definir',course=1,professor='',weekday=0,slots=[1,2]))
  self.assertIsNone(manage(self.s,4,dict(entity='subjects',action='view',id=1))['professor'])
 def test_technician_global_edit(self):
  self.assertEqual(len(self.s.catalog(2)['courses']),3)
  manage(self.s,2,dict(entity='courses',action='edit',id=3,name='Curso editado',coordinator_id=4))
  manage(self.s,2,dict(entity='subjects',action='edit',id=4,name='Disciplina editada',course=2,professor=3,weekday=0,slots=[1]))
  self.assertEqual(manage(self.s,2,dict(entity='subjects',action='view',id=4))['name'],'Disciplina editada')
if __name__=='__main__':unittest.main()
