import unittest,json
import test_backup as fixture
from admin_ops import manage
from semester_ops import create_semester,activate_semester
from backup_ops import export_backup,restore_backup
class CourseCoordinationTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def course(self,cid,coordinator):
  with self.store.db() as c:row=dict(c.execute('SELECT * FROM courses WHERE id=?',(cid,)).fetchone())
  return manage(self.store,1,{**row,'entity':'courses','action':'edit','coordinator_id':coordinator,'periods':['Manhã'],'room_assignments':{'Manhã':[None]*6}})
 def employee(self):return manage(self.store,1,{'entity':'users','action':'create','role':'funcionario','name':'Empregado Teste','login':'empregadoteste','password':'teste123'})['id']
 def test_course_controls_effective_role_and_restores_previous_type(self):
  uid=self.employee();self.course(1,uid)
  self.assertEqual(self.store.user(uid)['role'],'coordenador');self.assertEqual(self.store.user(uid)['base_role'],'funcionario')
  self.course(2,uid);self.course(1,3);self.assertEqual(self.store.user(uid)['role'],'coordenador')
  self.course(2,None);self.assertEqual(self.store.user(uid)['role'],'funcionario');self.assertEqual(self.store.user(3)['role'],'coordenador')
 def test_manual_coordinator_role_is_rejected(self):
  with self.assertRaises((PermissionError,ValueError)):manage(self.store,1,{'entity':'users','action':'create','role':'coordenador','name':'Direto','login':'direto','password':'teste123'})
  with self.assertRaises((PermissionError,ValueError)):manage(self.store,1,{'entity':'users','action':'edit','id':3,'role':'coordenador','name':'Ana Martins','login':'professor'})
 def test_duplicate_names_do_not_grant_other_courses(self):
  uid=self.employee();self.course(1,uid)
  manage(self.store,1,{'entity':'users','action':'edit','id':uid,'name':'Ana Martins','login':'empregadoteste'})
  self.assertEqual([r['id'] for r in self.store.catalog(uid)['courses']],[1])
  self.assertNotEqual(self.store.user(3)['role'],'coordenador')
 def test_clone_activation_and_backup_keep_original_role(self):
  uid=self.employee();self.course(1,uid)
  with self.store.db() as c:source=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
  result=create_semester(self.store,1,{'year':2028,'semester':1,'start':'2028-02-01','end':'2028-06-30','source_semester_id':source,'confirmed':True})
  with self.store.db() as c:cid=c.execute('SELECT id FROM courses WHERE semester_id=? AND coordinator_id=?',(result['id'],uid)).fetchone()[0]
  self.course(cid,None);self.assertEqual(self.store.user(uid)['role'],'funcionario')
  activate_semester(self.store,1,source);self.assertEqual(self.store.user(uid)['role'],'coordenador')
  data=export_backup(self.store);restore_backup(self.store,data,False);self.assertEqual(self.store.user(uid)['base_role'],'funcionario')
  self.course(1,None);self.assertEqual(self.store.user(uid)['role'],'funcionario')
 def test_old_backup_and_inactive_semester_edit(self):
  data=self.changed_backup('ALTER TABLE courses DROP COLUMN coordinator_id; ALTER TABLE users DROP COLUMN base_role; ALTER TABLE semester_user_profiles DROP COLUMN base_role;')
  restore_backup(self.store,data,False)
  self.assertEqual(self.store.user(4)['role'],'coordenador')
  with self.store.db() as c:
   self.assertEqual(c.execute('SELECT coordinator_id FROM courses WHERE id=1').fetchone()[0],4)
   inactive=c.execute('SELECT id FROM semesters WHERE year=2027').fetchone()[0]
  from semester_ops import edit_semester
  edit_semester(self.store,1,{'id':inactive,'start':'2027-02-02','end':'2027-06-30','confirmed':True})
  self.assertEqual(self.store.user(4)['role'],'coordenador')
 def test_course_deletion_restores_employee(self):
  uid=self.employee()
  with self.store.db() as c:
   scope=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
   cid=c.execute("INSERT INTO courses(name,semester_id,period,periods) VALUES('Curso livre',?,'Manhã','[\"Manhã\"]')",(scope,)).lastrowid
  self.course(cid,uid)
  manage(self.store,1,{'entity':'courses','action':'delete','id':cid,'confirmed':True})
  self.assertEqual(self.store.user(uid)['role'],'funcionario')
 def test_same_name_coordinators_cannot_edit_each_others_course(self):
  uid=self.employee();self.course(1,uid);self.course(2,3)
  manage(self.store,1,{'entity':'users','action':'edit','id':uid,'name':'Ana Martins','login':'empregadoteste'})
  for actor,forbidden in [(uid,2),(3,1)]:
   with self.assertRaises(PermissionError):manage(self.store,actor,{'entity':'courses','action':'edit','id':forbidden,'name':'Tentativa','coordinator_id':actor,'periods':['Manhã']})
 def test_legacy_import_updates_coordinator_id(self):
  from importacao.apply_import import apply
  data={'people':{'ana martins':{'name':'Ana Martins','role':'coordenador','sources':[]}},'courses':[{'name':'Análise e Desenvolvimento de Sistemas','code':'ads','coordinator':'ana martins'}],'cells':[]}
  apply(self.store.path,'teste123',data)
  with self.store.db() as c:self.assertEqual(c.execute('SELECT coordinator_id FROM courses WHERE id=1').fetchone()[0],3)
  fixture.Store(self.store.path)
  self.assertEqual(self.store.user(3)['role'],'coordenador')
 changed_backup=fixture.BackupTest.changed_backup
if __name__=='__main__':unittest.main()
