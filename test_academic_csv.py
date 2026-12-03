import unittest
import test_backup as fixture
from academic_csv import import_academic_csv
from admin_ops import manage

class AcademicCsvTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def payload(self,entity,text,action='create'):
  return dict(entity=entity,csv=text,action=action,course=1,semester_id=self.store.catalog(1)['semester']['semester_id'])
 def test_users_blocked_until_type_and_password_completed(self):
  p=self.payload('users','Nome;Login;Abreviação\nNovo Docente;novodocente;Novo Docente')
  before=fixture.contents(self.store.path)
  self.assertEqual(len(import_academic_csv(self.store,2,{**p,'action':'preview'})['rows']),1)
  self.assertEqual(before,fixture.contents(self.store.path))
  uid=import_academic_csv(self.store,2,p)['ids'][0]
  with self.assertRaisesRegex(ValueError,'complet'):self.store.login('novodocente','teste123')
  with self.assertRaisesRegex(PermissionError,'complet'):self.store.user(uid)
  manage(self.store,2,dict(entity='users',action='password',id=uid,password='novo123',confirmation='novo123'))
  with self.assertRaisesRegex(ValueError,'complet'):self.store.login('novodocente','novo123')
  manage(self.store,2,dict(entity='users',action='edit',id=uid,name='Novo Docente',login='novodocente',abbreviation='Novo Docente',role='professor'))
  self.assertEqual(self.store.login('novodocente','novo123')['id'],uid)
 def test_subject_blocked_until_professor_and_schedules_completed(self):
  p=self.payload('subjects','Nome;Abreviação;Semestre/Ano;Período\nNova Disciplina;Nova Disciplina;1;Manhã')
  with self.store.db() as c:c.execute('UPDATE courses SET periods=? WHERE id=1',('["Manhã"]',))
  sid=import_academic_csv(self.store,1,p)['ids'][0]
  subject=next(s for s in self.store.catalog(1)['subjects'] if s['id']==sid)
  self.assertTrue(subject['is_incomplete'])
  with self.assertRaisesRegex(ValueError,'complet'):self.store.request(2,dict(kind='semanal',subject=sid,slots=[1]))
  manage(self.store,2,dict(entity='subjects',action='edit',id=sid,name='Nova Disciplina',abbreviation='Nova Disciplina',course=1,semester='1',period='Manhã',weekday=0,slots=[1],schedules=[dict(weekday=0,slots=[1])],professor=3))
  self.assertFalse(next(s for s in self.store.catalog(1)['subjects'] if s['id']==sid)['is_incomplete'])
  self.assertTrue(self.store.request(3,dict(kind='semanal',subject=sid,slots=[1]))['id'])
 def test_permissions_validation_and_atomicity(self):
  p=self.payload('users','Nome;Login;Abreviação\nNovo;novo;Novo\nDuplicado;novo;Duplicado')
  before=fixture.contents(self.store.path)
  with self.assertRaises(ValueError):import_academic_csv(self.store,1,p)
  self.assertEqual(before,fixture.contents(self.store.path))
  for uid in (3,4):
   with self.assertRaises(PermissionError):import_academic_csv(self.store,uid,p)
  with self.assertRaises(ValueError):import_academic_csv(self.store,1,{**p,'semester_id':999})
 def test_unicode_duplicate_subject_rejected(self):
  with self.store.db() as c:
   c.execute('UPDATE courses SET periods=? WHERE id=1',('["Manhã"]',))
   c.execute("UPDATE subjects SET name='ÁLGEBRA',semester='1',period='Manhã' WHERE id=1")
  p=self.payload('subjects','Nome;Abreviação;Semestre/Ano;Período\nálgebra;álgebra;1;Manhã')
  with self.assertRaisesRegex(ValueError,'já cadastrada'):import_academic_csv(self.store,1,p)
 def test_no_privileged_completion_and_partial_edit_keeps_blocked(self):
  uid=import_academic_csv(self.store,2,self.payload('users','Nome;Login;Abreviação\nNovo;novo;Novo'))['ids'][0]
  base=dict(entity='users',action='edit',id=uid,name='Novo',login='novo',abbreviation='Novo')
  for role in ('admin','tecnico','coordenador'):
   with self.assertRaises(ValueError):manage(self.store,1,{**base,'role':role})
  manage(self.store,2,base)
  with self.assertRaisesRegex(PermissionError,'complet'):self.store.user(uid)
  with self.assertRaisesRegex(ValueError,'complet'):manage(self.store,2,dict(entity='courses',action='edit',id=1,name='Teste',coordinator_id=uid))
  manage(self.store,2,{**base,'role':'funcionario','password':'novo123','confirmation':'novo123'})
  result=self.store.login('novo','novo123');self.assertEqual(result['role'],'funcionario');self.assertTrue(result['must_change_password'])
 def test_backup_round_trip_and_old_backups(self):
  from backup_ops import export_backup,restore_backup
  uid=import_academic_csv(self.store,1,self.payload('users','Nome;Login;Abreviação\nNovo;novo;Novo'))['ids'][0]
  self.store=fixture.Store(self.store.path)
  with self.assertRaisesRegex(ValueError,'complet'):self.store.login('novo','teste123')
  data=export_backup(self.store)
  manage(self.store,1,dict(entity='users',action='edit',id=uid,name='Novo',login='novo',abbreviation='Novo',role='professor',password='novo123',confirmation='novo123'))
  restore_backup(self.store,data,False)
  with self.assertRaisesRegex(ValueError,'complet'):self.store.login('novo','novo123')
  restore_backup(self.store,self.changed_backup('ALTER TABLE users DROP COLUMN batch_pending; ALTER TABLE subjects DROP COLUMN batch_created;'),False)
  self.assertEqual(self.store.login('admin','admin123')['role'],'admin')
 changed_backup=fixture.BackupTest.changed_backup

if __name__=='__main__':unittest.main()
