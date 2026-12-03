import unittest
import test_backup as fixture
from lab_csv import import_lab_csv
from admin_ops import manage
class LabCsvTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def payload(self,text,room=False,action='create'):
  return {'action':action,'is_classroom':room,'csv':text,'semester_id':self.store.catalog(1)['semester']['semester_id']}
 def test_preview_create_and_complete_including_classrooms(self):
  text='\ufeffNome;Abreviação;Capacidade\r\nLaboratório 501;501;30\r\nLaboratório 502;502;25\r\n'
  before=fixture.contents(self.store.path)
  preview=import_lab_csv(self.store,2,self.payload(text,action='preview'))
  self.assertEqual(len(preview['rows']),2);self.assertEqual(fixture.contents(self.store.path),before)
  result=import_lab_csv(self.store,2,self.payload(text));self.assertEqual(result['created'],2)
  rows=[r for r in self.store.catalog(1)['spaces'] if r['abbreviation'] in ('501','502')]
  self.assertTrue(all(r['active'] and r['is_incomplete'] and r['category'] is None and r['display_color']=='#d93025' for r in rows))
  self.assertTrue(all(r['id'] not in {lab['id'] for lab in self.store.lab_schedule('2026-11-23')['labs']} for r in rows))
  request=self.store.request(3,{'kind':'avulsa','title':'Atividade','dates':['2026-11-23'],'slots':[1]});self.store.approve(2,request['id'],rows[0]['id'])
  from excel_export import export_data
  exported=export_data(self.store,2,self.payload(text)['semester_id'])
  self.assertTrue(all(item['lab']['id'] not in {r['id'] for r in rows} for item in exported['labs']))
  self.assertTrue(any(row[8]=='Laboratório 501' for row in exported['register']))
  room=import_lab_csv(self.store,1,self.payload('Nome,Abreviacao,Capacidade\nSala 601,601,30',True))
  rid=room['ids'][0];manage(self.store,2,{'entity':'labs','action':'edit','id':rid,'name':'Sala 601','abbreviation':'601','capacity':30,'category':'Sala ambiente'})
  updated=next(r for r in self.store.catalog(1)['spaces'] if r['id']==rid)
  self.assertTrue(updated['is_classroom']);self.assertFalse(updated['is_incomplete']);self.assertEqual(updated['category'],'Sala ambiente')
 def test_incomplete_space_hidden_even_when_course_uses_it(self):
  from classroom_schedule import classroom_schedule
  rid=import_lab_csv(self.store,1,self.payload('Nome;Abreviação;Capacidade\nSala 601;601;30',True))['ids'][0]
  with self.store.db() as c:
   c.execute('UPDATE courses SET periods=?,room_assignments=? WHERE id=1',('["Manhã"]','{"unit":"semestre","periods":{"Manhã":["601"]}}'))
  self.assertNotIn('601',classroom_schedule(self.store,2,'2026-11-23')['rooms'])
  manage(self.store,2,{'entity':'labs','action':'edit','id':rid,'name':'Sala 601','abbreviation':'601','capacity':30,'category':'Sala ambiente'})
  self.assertIn('601',classroom_schedule(self.store,2,'2026-11-23')['rooms'])
 def test_errors_are_atomic_and_aliases_are_unique(self):
  invalid=['Nome;Abreviação;Capacidade\nLab 501;501;30\nLab 502;502;zero','Nome;Abreviação;Capacidade\nSala 501;501;30\nOutra;0501;30','Nome;Abreviação;Capacidade\nNova;501;30\nLaboratório 01;01;30','Nome;Abreviação\nNova;501','Nome;Abreviação;Capacidade']
  before=fixture.contents(self.store.path)
  for text in invalid:
   with self.assertRaises(ValueError):import_lab_csv(self.store,1,self.payload(text))
   self.assertEqual(fixture.contents(self.store.path),before)
 def test_permissions_and_semester(self):
  p=self.payload('Nome;Abreviação;Capacidade\nSala 501;501;30')
  for uid in [3,4]:
   with self.assertRaises(PermissionError):import_lab_csv(self.store,uid,p)
  with self.assertRaises(ValueError):import_lab_csv(self.store,1,{**p,'semester_id':999})
  with self.assertRaises(ValueError):import_lab_csv(self.store,1,{**p,'is_classroom':'true'})
 def test_backup_preserves_incomplete_flag_and_accepts_old_schema(self):
  from backup_ops import export_backup,restore_backup
  rid=import_lab_csv(self.store,1,self.payload('Nome;Abreviação;Capacidade\nLaboratório 501;501;30'))['ids'][0]
  data=export_backup(self.store)
  manage(self.store,1,{'entity':'labs','action':'edit','id':rid,'name':'Laboratório 501','abbreviation':'501','capacity':30,'category':'Laboratório geral'})
  restore_backup(self.store,data,False)
  self.assertTrue(next(r for r in self.store.catalog(1)['spaces'] if r['id']==rid)['is_incomplete'])
  restore_backup(self.store,self.changed_backup('ALTER TABLE labs DROP COLUMN requires_type;'),False)
  self.assertTrue(all(not r['is_incomplete'] for r in self.store.catalog(1)['spaces']))
 changed_backup=fixture.BackupTest.changed_backup
if __name__=='__main__':unittest.main()
