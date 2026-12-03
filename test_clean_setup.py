import tempfile
import unittest
from pathlib import Path
import test_backup
from app import Store

class CleanSetupTest(unittest.TestCase):
 def test_only_admin_and_configured_semester_are_created(self):
  with tempfile.TemporaryDirectory() as folder:
   store=Store(Path(folder)/'clean.db')
   semester=dict(year=2027,semester=1,start='2027-02-01',end='2027-06-30')
   grid={'Manhã':[dict(start='07:10',end='07:55')],'Tarde':[],'Noite':[]}
   store.setup('inicial123',grid,semester)
   self.assertEqual(store.login('admin','inicial123')['role'],'admin')
   with store.db() as c:
    self.assertEqual([tuple(r) for r in c.execute('SELECT login,role,abbreviation FROM users')],[('admin','admin','ADM')])
    for table in ['courses','subjects','labs','requests','password_vault']:
     self.assertEqual(c.execute('SELECT count(*) FROM '+table).fetchone()[0],0,table)
    self.assertEqual(c.execute('SELECT name FROM semesters').fetchone()[0],'2027S1')
   self.assertEqual(store.catalog(1)['slots'],['07:10–07:55'])
   with self.assertRaises(ValueError):store.setup('outra123',grid,semester)
 def test_invalid_setup_leaves_no_accounts(self):
  with tempfile.TemporaryDirectory() as folder:
   store=Store(Path(folder)/'clean.db')
   with self.assertRaises(ValueError):store.setup('inicial123',{'Manhã':[],'Tarde':[],'Noite':[]},dict(year=2027,semester=3,start='2027-02-01',end='2027-06-30'))
   with store.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM users').fetchone()[0],0)

if __name__=='__main__':unittest.main()
