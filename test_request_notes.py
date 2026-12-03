import unittest
import test_backup as fixture
from pending_request_ops import edit_pending_request
from backup_ops import export_backup,restore_backup
class RequestNotesTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 changed_backup=fixture.BackupTest.changed_backup
 def test_create_edit_approve_and_clear_optional_text(self):
  text='Python e VS Code\nPrecisa de acesso à internet. <teste>'
  r=self.store.request(3,{'kind':'avulsa','title':'Atividade','dates':['2026-11-23'],'slots':[1],'programs_notes':text})
  self.assertEqual(r['programs_notes'],text)
  payload={'id':r['id'],'confirmed':True,'kind':'avulsa','title':'Atividade editada','dates':['2026-11-23'],'slots':[1]}
  edit_pending_request(self.store,2,payload)
  row=next(row for row in self.store.requests(1) if row['id']==r['id']);self.assertEqual(row['programs_notes'],text)
  edit_pending_request(self.store,2,{**payload,'programs_notes':'LibreOffice'})
  self.store.approve(2,r['id'],1)
  self.store.approve(2,r['id'],1,reassign=True,programs_notes='Python atualizado')
  self.assertEqual(next(row for row in self.store.requests(1) if row['id']==r['id'])['programs_notes'],'Python atualizado')
  self.store.approve(2,r['id'],1,reassign=True,programs_notes='')
  self.assertEqual(next(row for row in self.store.requests(1) if row['id']==r['id'])['programs_notes'],'')
  with self.assertRaises(PermissionError):self.store.approve(3,r['id'],1,reassign=True,programs_notes='Negado')
 def test_batch_and_validation_are_atomic(self):
  with self.store.db() as c:c.execute("UPDATE subjects SET period='Manhã',weekday=0,slots='[1]',schedules=NULL WHERE id=1")
  p={'kind':'semanal','subject':1,'schedules':[{'weekday':0,'slots':[1]}],'programs_notes':'Java'}
  row=self.store.request_batch(3,p)['requests'][0];self.assertEqual(row['programs_notes'],'Java')
  before=fixture.contents(self.store.path)
  for invalid in ['a'*10001,42,[]]:
   with self.assertRaises(ValueError):self.store.request_batch(3,{**p,'programs_notes':invalid})
  self.assertEqual(fixture.contents(self.store.path),before)
 def test_backup_preserves_notes_and_accepts_older_schema(self):
  with self.store.db() as c:c.execute("UPDATE requests SET programs_notes='Programas e observações do teste'")
  data=export_backup(self.store);restore_backup(self.store,data,False)
  self.assertTrue(all(row['programs_notes']=='Programas e observações do teste' for row in self.store.requests(1)))
  restore_backup(self.store,self.changed_backup('ALTER TABLE requests DROP COLUMN programs_notes;'),False)
  self.assertTrue(all(row['programs_notes']=='' for row in self.store.requests(1)))
if __name__=='__main__':unittest.main()
