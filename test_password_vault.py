import unittest,sqlite3
from contextlib import closing
import test_backup as fixture
from password_vault import manage_vault,ensure_vault,key_path
from backup_ops import export_backup,restore_backup
class VaultTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def test_access_and_roundtrip(self):
  payload={'action':'create','name':'Servidor','password':'segredo-diferente','notes':'Observação confidencial do teste'}
  row=manage_vault(self.store,2,payload);rid=row['id']
  listed=manage_vault(self.store,1,{'action':'list'})['vaults']
  self.assertEqual(listed[0]['name'],'Servidor');self.assertNotIn('password',listed[0]);self.assertNotIn('secret',listed[0])
  for uid in [3,4]:
   with self.assertRaises(PermissionError):manage_vault(self.store,uid,{'action':'list'})
   with self.assertRaises(PermissionError):manage_vault(self.store,uid,{'action':'view','id':rid,'current_password':'prof123'})
  for auth in ['', 'errada']:
   with self.assertRaises(ValueError):manage_vault(self.store,2,{'action':'view','id':rid,'current_password':auth})
  self.assertEqual(manage_vault(self.store,2,{'action':'view','id':rid,'current_password':'tec123'})['password'],'segredo-diferente')
  with self.assertRaises(ValueError):manage_vault(self.store,2,{'action':'view','id':rid})
  self.assertNotIn(b'segredo-diferente',self.store.path.read_bytes())
  self.assertNotIn('Observação confidencial do teste'.encode(),self.store.path.read_bytes())
  data=export_backup(self.store);key_path(self.store).unlink();restore_backup(self.store,data,False)
  self.assertEqual(manage_vault(self.store,2,{'action':'view','id':rid,'current_password':'tec123'})['password'],'segredo-diferente')
  self.assertEqual(manage_vault(self.store,2,{'action':'view','id':rid,'current_password':'tec123'})['notes'],'Observação confidencial do teste')
  self.assertNotIn(key_path(self.store).read_bytes(),self.store.path.read_bytes())
  manage_vault(self.store,1,{'action':'edit','id':rid,'name':'Novo','password':'alterado','current_password':'admin123','confirmed':True})
  self.assertEqual(manage_vault(self.store,1,{'action':'view','id':rid,'current_password':'admin123'})['password'],'alterado')
  manage_vault(self.store,1,{'action':'delete','id':rid,'current_password':'admin123','confirmed':True})
  self.assertEqual(manage_vault(self.store,2,{'action':'list'})['vaults'],[])
 def test_required_fields_and_legacy_backup(self):
  for name,pw in [('', 'abc'),('Nome','')]:
   with self.assertRaises(ValueError):manage_vault(self.store,1,{'action':'create','name':name,'password':pw})
  restore_backup(self.store,self.changed_backup('DROP TABLE password_vault;'),False)
  self.assertEqual(manage_vault(self.store,1,{'action':'list'})['vaults'],[])
 def test_bad_recovery_key_preserves_database_and_key(self):
  manage_vault(self.store,1,{'action':'create','name':'Teste','password':'segredo'})
  data=export_backup(self.store);path=self.root/'invalid-vault.db';path.write_bytes(data)
  with closing(sqlite3.connect(path)) as c:c.execute('DELETE FROM password_vault_backup_key');c.commit()
  current=fixture.contents(self.store.path);key=key_path(self.store).read_bytes()
  with self.assertRaises(ValueError):restore_backup(self.store,path.read_bytes(),False)
  self.assertEqual(fixture.contents(self.store.path),current);self.assertEqual(key_path(self.store).read_bytes(),key)
 def test_backup_before_observations_field(self):
  rid=manage_vault(self.store,1,{'action':'create','name':'Antigo','password':'segredo'})['id']
  path=self.root/'before-notes.db';path.write_bytes(export_backup(self.store))
  with closing(sqlite3.connect(path)) as c:c.execute('ALTER TABLE password_vault DROP COLUMN notes');c.commit()
  restore_backup(self.store,path.read_bytes(),False)
  row=manage_vault(self.store,1,{'action':'view','id':rid,'current_password':'admin123'})
  self.assertEqual(row['password'],'segredo');self.assertEqual(row['notes'],'')
 def test_reauthentication_rate_limit(self):
  rid=manage_vault(self.store,1,{'action':'create','name':'Teste','password':'segredo'})['id']
  for _ in range(5):
   with self.assertRaises(ValueError):manage_vault(self.store,1,{'action':'view','id':rid,'current_password':'errada'})
  with self.assertRaisesRegex(ValueError,'Muitas tentativas'):manage_vault(self.store,1,{'action':'view','id':rid,'current_password':'admin123'})
 changed_backup=fixture.BackupTest.changed_backup
if __name__=='__main__':unittest.main()
