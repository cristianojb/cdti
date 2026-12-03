import unittest,tempfile
from pathlib import Path
from test_backup import Store
class LabScheduleTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'db');self.s.setup('admin123')
  with self.s.db() as c:c.execute("UPDATE subjects SET period='Manhã' WHERE id=1")
 def tearDown(self):self.tmp.cleanup()
 def test_only_approved_for_date_and_all_owners(self):
  a=self.s.request(3,dict(kind='pontual',subject=1,dates=['2026-10-26'],slots=[1,2]));self.s.approve(2,a['id'],1)
  self.s.request(4,dict(kind='avulsa',title='Pendente',dates=['2026-10-26'],slots=[3]))
  b=self.s.request(4,dict(kind='avulsa',title='Oficina',dates=['2026-10-26'],slots=[4]));self.s.approve(2,b['id'],2)
  rejected=self.s.request(3,dict(kind='avulsa',title='Rejeitada',dates=['2026-10-26'],slots=[5]));self.s.reject(2,rejected['id'])
  rows=self.s.lab_schedule('2026-10-26')['reservations']
  self.assertEqual({r['id'] for r in rows},{a['id'],b['id']});self.assertEqual(rows[0]['slots'],[1,2]);self.assertEqual(rows[0]['professor'],'Ana Martins');self.assertEqual(rows[0]['course'],'Análise e Desenvolvimento de Sistemas')
  self.assertEqual(self.s.lab_schedule('2026-10-27')['reservations'],[])
 def test_date_validation(self):
  for day in ['invalid','2027-01-01','2026-10-32','2026-01-01']:
   with self.assertRaises(ValueError):self.s.lab_schedule(day)
if __name__=='__main__':unittest.main()
