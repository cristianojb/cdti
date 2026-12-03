import unittest,tempfile
from pathlib import Path
from test_support import Store
class CancellationTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'db');self.s.setup('admin123')
  self.r=self.s.request(3,dict(kind='pontual',subject=1,dates=['2026-10-26'],slots=[1,2]));self.s.approve(2,self.r['id'],1)
 def tearDown(self):self.tmp.cleanup()
 def test_request_keeps_lab_until_staff_accepts_and_preserves_history(self):
  rid=self.r['id'];self.s.request_cancellation(3,rid)
  r=self.s.requests(3)[0];self.assertEqual(r['status'],'Aprovada');self.assertEqual(r['cancellation_status'],'Pendente');self.assertEqual(len(self.s.lab_schedule('2026-10-26')['reservations']),1)
  other=self.s.request(4,dict(kind='avulsa',title='Outra',dates=['2026-10-26'],slots=[1]))
  with self.assertRaises(ValueError):self.s.approve(2,other['id'],1)
  self.s.accept_cancellation(2,rid);r=self.s.requests(3)[0]
  self.assertEqual(r['status'],'Reserva desfeita');self.assertEqual(r['lab'],1);self.assertEqual(r['cancellation_status'],'Aceita');self.assertEqual(r['cancellation_decided_by'],2);self.assertEqual(self.s.lab_schedule('2026-10-26')['reservations'],[])
  self.s.approve(2,other['id'],1)
  self.assertEqual(Store(self.s.path).requests(3)[0]['status'],'Reserva desfeita')
 def test_permissions_and_invalid_transitions(self):
  rid=self.r['id']
  for uid in [4,2,1]:
   with self.assertRaises(PermissionError):self.s.request_cancellation(uid,rid)
  with self.assertRaises(ValueError):self.s.accept_cancellation(2,rid)
  self.s.request_cancellation(3,rid)
  with self.assertRaises(ValueError):self.s.request_cancellation(3,rid)
  for uid in [3,4]:
   with self.assertRaises(PermissionError):self.s.accept_cancellation(uid,rid)
  self.s.accept_cancellation(1,rid)
  with self.assertRaises(ValueError):self.s.accept_cancellation(2,rid)
  with self.assertRaises(ValueError):self.s.request_cancellation(3,rid)
  pending=self.s.request(3,dict(kind='avulsa',title='Pendente',dates=['2026-10-26'],slots=[3]))
  with self.assertRaises(ValueError):self.s.request_cancellation(3,pending['id'])
if __name__=='__main__':unittest.main()
