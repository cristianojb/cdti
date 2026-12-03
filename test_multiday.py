import unittest,tempfile
from pathlib import Path
from test_support import Store
class MultiDayRequestTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'db');self.s.setup('admin123')
  with self.s.db() as c:c.execute('UPDATE subjects SET schedules=? WHERE id=1',('[{"weekday":0,"slots":[1,2]},{"weekday":2,"slots":[3,4]}]',))
 def tearDown(self):self.tmp.cleanup()
 def test_multiple_days_one_submission(self):
  result=self.s.request_batch(3,dict(kind='semanal',subject=1,schedules=[dict(weekday=0,slots=[1]),dict(weekday=2,slots=[3,4])]))
  self.assertEqual(len(result['requests']),1)
  from datetime import date
  row=result['requests'][0]
  self.assertEqual(len(self.s.requests(3)),1)
  for schedule,day,times in zip(row['schedule_details'],[0,2],[[1],[3,4]]):
   self.assertEqual(schedule['slots'],times);self.assertTrue(all(date.fromisoformat(d).weekday()==day for d in schedule['dates']))
  self.s.approve(2,row['id'],1)
  self.assertEqual(self.s.lab_schedule('2026-10-26')['reservations'][0]['slots'],[1])
  self.assertEqual(self.s.lab_schedule('2026-10-28')['reservations'][0]['slots'],[3,4])
 def test_invalid_second_day_creates_nothing(self):
  for schedules in [[dict(weekday=0,slots=[1]),dict(weekday=2,slots=[1])],[dict(weekday=0,slots=[1]),dict(weekday=0,slots=[2])]]:
   with self.assertRaises(ValueError):self.s.request_batch(3,dict(kind='semanal',subject=1,schedules=schedules))
  self.assertEqual(self.s.requests(3),[])
 def test_point_dates_and_ownership(self):
  result=self.s.request_batch(3,dict(kind='pontual',subject=1,schedules=[dict(weekday=0,slots=[1],dates=['2026-10-26']),dict(weekday=2,slots=[3],dates=['2026-10-28'])]))
  self.assertEqual(len(result['requests']),1)
  with self.assertRaises(ValueError):self.s.request_batch(4,dict(kind='semanal',subject=1,schedules=[dict(weekday=0,slots=[1])]))
 def test_conflicts_use_slots_for_each_date(self):
  result=self.s.request_batch(3,dict(kind='pontual',subject=1,schedules=[dict(weekday=0,slots=[1],dates=['2026-10-26']),dict(weekday=2,slots=[3],dates=['2026-10-28'])]))
  other=self.s.request(4,dict(kind='avulsa',title='Livre',slots=[3],dates=['2026-10-26']))
  self.s.approve(2,other['id'],1)
  self.s.approve(2,result['requests'][0]['id'],1)
  blocked=self.s.request(4,dict(kind='avulsa',title='Ocupado',slots=[3],dates=['2026-10-28']))
  with self.assertRaises(ValueError):self.s.approve(2,blocked['id'],1)
if __name__=='__main__':unittest.main()
