import unittest,tempfile
from pathlib import Path
from test_support import Store
class DayLabsTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'db');self.s.setup('admin123')
  with self.s.db() as c:c.execute('UPDATE subjects SET schedules=? WHERE id=1',('[{"weekday":0,"slots":[1]},{"weekday":2,"slots":[3]}]',))
  self.r=self.s.request_batch(3,dict(kind='pontual',subject=1,schedules=[dict(weekday=0,slots=[1],dates=['2026-10-26']),dict(weekday=2,slots=[3],dates=['2026-10-28'])]))['requests'][0]
 def tearDown(self):self.tmp.cleanup()
 def test_different_labs_one_approval_and_cancellation(self):
  self.s.approve(2,self.r['id'],allocations=[dict(weekday=0,lab=1),dict(weekday=2,lab=2)])
  for day,lab,slots in [('2026-10-26',1,[1]),('2026-10-28',2,[3])]:
   row=self.s.lab_schedule(day)['reservations'][0];self.assertEqual(row['id'],self.r['id']);self.assertEqual(row['lab'],lab);self.assertEqual(row['slots'],slots)
  from admin_ops import manage
  import json
  view=manage(self.s,1,dict(entity='labs',action='view',id=2))['reservations'][0]
  self.assertEqual(json.loads(view['dates']),['2026-10-28'])
  with self.assertRaises(ValueError):manage(self.s,1,dict(entity='labs',action='delete',id=2,confirmed=True))
  other=self.s.request(4,dict(kind='avulsa',title='Conflito',dates=['2026-10-28'],slots=[3]))
  with self.assertRaises(ValueError):self.s.approve(2,other['id'],2)
  self.s.request_cancellation(3,self.r['id']);self.s.accept_cancellation(1,self.r['id'])
  self.assertEqual(self.s.lab_schedule('2026-10-26')['reservations'],[]);self.assertEqual(self.s.lab_schedule('2026-10-28')['reservations'],[])
 def test_invalid_or_conflicting_day_is_atomic(self):
  for allocations in [[dict(weekday=0,lab=1)],[dict(weekday=0,lab=1),dict(weekday=2,lab=999)],[dict(weekday=0,lab=1),dict(weekday=0,lab=2)]]:
   with self.assertRaises(ValueError):self.s.approve(2,self.r['id'],allocations=allocations)
  other=self.s.request(4,dict(kind='avulsa',title='Ocupado',dates=['2026-10-28'],slots=[3]));self.s.approve(2,other['id'],2)
  with self.assertRaises(ValueError):self.s.approve(2,self.r['id'],allocations=[dict(weekday=0,lab=1),dict(weekday=2,lab=2)])
  self.assertEqual(self.s.requests(3)[0]['status'],'Pendente')
if __name__=='__main__':unittest.main()
