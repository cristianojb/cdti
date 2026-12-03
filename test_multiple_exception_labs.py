import json
import unittest
import test_backup as fixture
from backup_ops import export_backup, restore_backup


class MultipleExceptionLabsTest(unittest.TestCase):
    setUp = fixture.BackupTest.setUp
    tearDown = fixture.BackupTest.tearDown

    def pending(self):
        with self.store.db() as c:
            c.execute('DELETE FROM requests')
            semester = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            rid = c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,semester_id) VALUES(3,'semanal','Aula semanal','[\"2026-11-25\",\"2026-12-02\"]','[1]','Pendente',?)", (semester,)).lastrowid
        return rid, semester

    def test_original_plus_two_exception_labs_and_backup_excel(self):
        rid, semester = self.pending()
        exceptions = [{'date': '2026-11-25', 'lab': 2, 'keep_original': True}, {'date': '2026-11-25', 'lab': 3}]
        self.store.approve(2, rid, 1, exceptions=exceptions)
        rows = self.store.lab_schedule('2026-11-25')['reservations']
        self.assertEqual({row['lab'] for row in rows}, {1, 2, 3})
        self.assertEqual({row['lab'] for row in rows if row['is_exception']}, {2, 3})
        self.assertEqual({row['lab'] for row in self.store.lab_schedule('2026-12-02')['reservations']}, {1})
        from excel_export import export_data
        exported = export_data(self.store, 1, semester)
        for lab in exported['labs']:
            booking = next(b for b in lab['bookings'] if b['date'] == '2026-11-25')
            self.assertEqual(booking['special'], lab['lab']['id'] != 1)
        from admin_ops import manage
        for lab in [1, 2, 3]:
            self.assertTrue(manage(self.store, 1, {'entity':'labs','action':'view','id':lab})['reservations'])
        saved = fixture.contents(self.store.path)
        backup = export_backup(self.store)
        restore_backup(self.store, backup, False)
        self.assertEqual(fixture.contents(self.store.path), saved)
        from excel_export import export_workbook
        workbook, _ = export_workbook(self.store, 1, semester)
        self.assertTrue(workbook.startswith(b'PK'))
        self.store.remove_reservation(1, rid)
        self.assertEqual(self.store.lab_schedule('2026-11-25')['reservations'], [])

    def test_repeated_date_different_labs_without_original(self):
        rid, _ = self.pending()
        self.store.approve(2, rid, 1, exceptions=[{'date':'2026-11-25','lab':2}, {'date':'2026-11-25','lab':3}])
        self.assertEqual({row['lab'] for row in self.store.lab_schedule('2026-11-25')['reservations']}, {2, 3})

    def test_duplicate_or_conflicting_addition_is_atomic(self):
        rid, semester = self.pending()
        before = fixture.contents(self.store.path)
        for exceptions in [[{'date':'2026-11-25','lab':2}]*2, [{'date':'2026-11-25','lab':1,'keep_original':True}], [{'date':'2026-11-25','lab':None,'keep_original':True}]]:
            with self.assertRaises(ValueError): self.store.approve(2, rid, 1, exceptions=exceptions)
            self.assertEqual(fixture.contents(self.store.path), before)
        with self.store.db() as c:
            c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,'avulsa','Ocupada','[\"2026-11-25\"]','[1]','Aprovada',3,?)", (semester,))
        before = fixture.contents(self.store.path)
        with self.assertRaises(ValueError):
            self.store.approve(2, rid, 1, exceptions=[{'date':'2026-11-25','lab':2,'keep_original':True},{'date':'2026-11-25','lab':3}])
        self.assertEqual(fixture.contents(self.store.path), before)

    def test_conflict_resolution_preserves_other_dates_with_multiple_labs(self):
        rid, _ = self.pending()
        self.store.approve(2, rid, 1, exceptions=[{'date':'2026-12-02','lab':2,'keep_original':True},{'date':'2026-12-02','lab':3}])
        request = self.store.request(2, {'kind':'avulsa','title':'Avulsa','dates':['2026-11-25'],'slots':[1]})
        self.store.approve(2, request['id'], 1, resolutions=[{'id':rid,'exceptions':[{'date':'2026-11-25','lab':None}]}])
        self.assertEqual({row['lab'] for row in self.store.lab_schedule('2026-12-02')['reservations']}, {1,2,3})
        self.assertEqual([row['id'] for row in self.store.lab_schedule('2026-11-25')['reservations']], [request['id']])

    def test_conflict_resolution_preserves_nonconflicting_labs_on_same_date(self):
        rid, _ = self.pending()
        self.store.approve(2, rid, 1, exceptions=[{'date':'2026-11-25','lab':2,'keep_original':True},{'date':'2026-11-25','lab':3}])
        request = self.store.request(2, {'kind':'avulsa','title':'Avulsa','dates':['2026-11-25'],'slots':[1]})
        self.store.approve(2, request['id'], 1, resolutions=[{'id':rid,'exceptions':[{'date':'2026-11-25','lab':None}]}])
        rows = self.store.lab_schedule('2026-11-25')['reservations']
        self.assertEqual({row['lab'] for row in rows if row['id']==rid}, {2,3})


if __name__ == '__main__': unittest.main()
