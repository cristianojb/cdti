import json
import unittest
import test_backup as fixture
from classroom_schedule import classroom_schedule
from excel_export import export_data

class ScheduleAbbreviationsTest(unittest.TestCase):
 setUp=fixture.BackupTest.setUp
 tearDown=fixture.BackupTest.tearDown
 def prepare(self):
  with self.store.db() as c:
   c.execute("UPDATE users SET abbreviation='AM-CUSTOM' WHERE id=3")
   c.execute("UPDATE courses SET abbreviation='ADS-CUSTOM',periods='[\"Manhã\"]',room_assignments=? WHERE id=1",(json.dumps({'unit':'semestre','periods':{'Manhã':['01']}}),))
   c.execute("UPDATE subjects SET abbreviation='PW-CUSTOM',semester='1',period='Manhã',weekday=0,slots='[1,2]',schedules=NULL WHERE id=1")
 def test_classroom_returns_saved_user_subject_and_course_abbreviations(self):
  self.prepare()
  row=next(row for row in classroom_schedule(self.store,2,'2026-11-23')['classes'] if row['id']==1)
  self.assertEqual(row['professor_abbreviation'],'AM-CUSTOM')
  self.assertEqual(row['abbreviation'],'PW-CUSTOM');self.assertEqual(row['course_abbreviation'],'ADS-CUSTOM')
 def test_reservation_grid_and_excel_use_saved_abbreviations(self):
  self.prepare()
  rid=self.store.request(3,dict(kind='pontual',subject=1,dates=['2026-11-23'],slots=[1,2]))['id'];self.store.approve(2,rid,1)
  row=next(row for row in self.store.lab_schedule('2026-11-23')['reservations'] if row['id']==rid)
  self.assertEqual(row['professor_abbreviation'],'AM-CUSTOM')
  with self.store.db() as c:semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
  data=export_data(self.store,2,semester)
  label=next(booking['label'] for lab in data['labs'] for booking in lab['bookings'] if booking['date']=='2026-11-23' and 'PW-CUSTOM' in booking['label'])
  self.assertIn('AM-CUSTOM',label);self.assertIn('ADS-CUSTOM',label)
  self.assertNotIn('Ana Martins',label)
 def test_historical_classroom_uses_profile_abbreviation(self):
  self.prepare()
  with self.store.db() as c:
   c.execute("UPDATE subjects SET semester_id=2 WHERE id=1")
   c.execute("UPDATE courses SET semester_id=2 WHERE id=1")
   c.execute("UPDATE labs SET semester_id=2 WHERE id=1")
   c.execute("UPDATE semester_user_profiles SET abbreviation='HIST-AM' WHERE user_id=3 AND semester_id=2")
  row=next(row for row in classroom_schedule(self.store,1,'2027-02-01',2)['classes'] if row['id']==1)
  self.assertEqual(row['professor_abbreviation'],'HIST-AM')

if __name__=='__main__':unittest.main()
