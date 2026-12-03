import unittest,sqlite3,json
from slot_normalization import OFFICIAL_SLOTS,normalize_slots,nearest_slot
class NormalizeSlotsTest(unittest.TestCase):
 def db(self):
  c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
  c.executescript('CREATE TABLE official_slots(id INTEGER PRIMARY KEY,name TEXT);CREATE TABLE subjects(id INTEGER PRIMARY KEY,slots TEXT,schedules TEXT);CREATE TABLE requests(id INTEGER PRIMARY KEY,slots TEXT,status TEXT,lab INTEGER,dates TEXT);')
  c.executemany('INSERT INTO official_slots VALUES(?,?)',[(1,'07:10–08:00'),(2,'08:00–08:50'),(12,'07:10–07:55'),(19,'10:55–11:40'),(20,'11:40–12:25'),(21,'20:35–21:25')]);return c
 def test_nearest(self):
  for name,expected in [('07:10–08:00',1),('08:00–08:50',2),('08:50–09:40',3),('10:05–10:55',4),('20:35–21:25',9)]:self.assertEqual(nearest_slot(name),expected)
 def test_remaps_every_reference_and_is_idempotent(self):
  c=self.db();c.execute('INSERT INTO subjects VALUES(7,?,?)',('[19,20]',json.dumps([{'weekday':0,'slots':[19,20]},{'weekday':2,'slots':[21]}])))
  c.execute('INSERT INTO requests VALUES(9,?,?,?,?)',('[19,20]','Aprovada',3,'["2026-10-26"]'))
  normalize_slots(c)
  self.assertEqual([r['name'] for r in c.execute('SELECT * FROM official_slots ORDER BY id')],OFFICIAL_SLOTS)
  s=c.execute('SELECT * FROM subjects').fetchone();self.assertEqual(json.loads(s['slots']),[5,6]);self.assertEqual(json.loads(s['schedules'])[1]['slots'],[9])
  self.assertEqual(json.loads(c.execute('SELECT slots FROM requests').fetchone()[0]),[5,6]);before=c.iterdump();snapshot=list(before);normalize_slots(c);self.assertEqual(list(c.iterdump()),snapshot)
 def test_conflict_is_blocked_before_mutation(self):
  c=self.db()
  for rid,slot in [(1,1),(2,12)]:c.execute('INSERT INTO requests VALUES(?,?,?,?,?)',(rid,json.dumps([slot]),'Aprovada',3,'["2026-10-26"]'))
  before=list(c.iterdump())
  with self.assertRaises(ValueError):normalize_slots(c)
  self.assertEqual(list(c.iterdump()),before)
if __name__=='__main__':unittest.main()
