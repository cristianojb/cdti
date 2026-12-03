import unittest,tempfile,json
from pathlib import Path
from test_support import Store
from app import SLOTS
from importacao.apply_import import apply

class ImportTest(unittest.TestCase):
    def test_import_is_idempotent_and_preserves_existing_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'import.db';store=Store(path);store.setup('admin123')
            old=store.request(3,{'kind':'pontual','subject':1,'slots':[1],'dates':['2026-10-26']})
            with store.db() as c: original_hash=c.execute('SELECT hash FROM users WHERE id=1').fetchone()[0]
            report,accounts=apply(path,'teste123')
            self.assertEqual(report['new_users'],94)
            self.assertEqual(report['new_coordinators'],9)
            self.assertGreater(report['new_subjects'],200)
            self.assertEqual(store.requests(3)[0],old)
            catalog=store.catalog();self.assertEqual(catalog['slots'][:11],SLOTS)
            self.assertEqual(len(catalog['slots']),11)
            with store.db() as c:
                self.assertEqual(c.execute('SELECT hash FROM users WHERE id=1').fetchone()[0],original_hash)
                for subject in c.execute('SELECT * FROM subjects'):
                    self.assertTrue(all(1<=s<=11 for s in json.loads(subject['slots'])))
                self.assertGreater(c.execute('SELECT count(*) FROM subjects WHERE professor IS NULL').fetchone()[0],0)
                self.assertEqual(c.execute("SELECT count(*) FROM users WHERE lower(name) LIKE '%defiinir%' OR lower(name) LIKE '%definir%'").fetchone()[0],0)
            self.assertEqual(store.login(accounts[0]['login'],'teste123')['name'],accounts[0]['nome'])
            second,_=apply(path,'teste123')
            for key in ['new_users','new_subjects','new_courses','new_slots']:self.assertEqual(second[key],0)
            imported=next(s for s in catalog['subjects'] if s['professor'] not in [None,3])
            r=store.request(imported['professor'],{'kind':'semanal','subject':imported['id'],'slots':json.loads(imported['slots'])})
            self.assertEqual(r['status'],'Pendente')
    def test_overlap_across_different_official_slot_ids(self):
        self.assertTrue(Store.overlapping_slots([1],[12],SLOTS+['07:10–07:55']))
        self.assertFalse(Store.overlapping_slots([1],[2],SLOTS))
    def test_multiple_schedule_days_are_validated(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'days.db');store.setup('admin123')
            with store.db() as c:c.execute('UPDATE subjects SET schedules=? WHERE id=1',(json.dumps([{'weekday':0,'slots':[1]},{'weekday':2,'slots':[2]}]),))
            r=store.request(3,{'kind':'semanal','subject':1,'weekday':2,'slots':[2]})
            from datetime import date
            self.assertTrue(all(date.fromisoformat(d).weekday()==2 for d in r['dates']))
            with self.assertRaises(ValueError):store.request(3,{'kind':'semanal','subject':1,'weekday':0,'slots':[2]})
            with self.assertRaises(ValueError):store.request(3,{'kind':'semanal','subject':1,'weekday':1,'slots':[1]})

if __name__=='__main__':unittest.main()
