import unittest
import test_backup as fixture
from lab_types import manage_lab_type,ensure_lab_types
from backup_ops import export_backup,restore_backup
class LabTypeClassroomTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def test_flag_defaults_edit_and_backup(self):
  with self.store.db() as c:
   row=c.execute("SELECT id,is_classroom FROM lab_types WHERE name='Sala ambiente'").fetchone()
   self.assertEqual(row['is_classroom'],1)
  manage_lab_type(self.store,'admin','edit',row['id'],{'name':'Sala ambiente','color':'#00b0f0','is_classroom':False})
  with self.store.db() as c:
   ensure_lab_types(c)
   self.assertEqual(c.execute('SELECT is_classroom FROM lab_types WHERE id=?',(row['id'],)).fetchone()[0],0)
  manage_lab_type(self.store,'admin','edit',row['id'],{'name':'Sala ambiente','color':'#00b0f0','is_classroom':True})
  data=export_backup(self.store);restore_backup(self.store,data,False)
  self.assertEqual(manage_lab_type(self.store,'admin','view',row['id'],{})['is_classroom'],1)
  created=manage_lab_type(self.store,'admin','create',None,{'name':'Tipo teste','color':'#123456','is_classroom':True})
  self.assertEqual(manage_lab_type(self.store,'admin','view',created['id'],{})['is_classroom'],1)
  with self.assertRaises(ValueError):manage_lab_type(self.store,'admin','edit',row['id'],{'name':'Sala ambiente','is_classroom':'false'})
if __name__=='__main__':unittest.main()
