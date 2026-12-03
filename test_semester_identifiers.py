import unittest
from test_backup import BackupTest
from semester_identifiers import ensure_identifiers,decorate
from semester_ops import create_semester,activate_semester
from admin_ops import manage
from app import ReservationConflict
from excel_export import export_data

class IdentifierTest(unittest.TestCase):
    setUp=BackupTest.setUp
    tearDown=BackupTest.tearDown
    def test_numbering_across_cloning_and_reactivation(self):
        self.assertEqual(self.store.user(1)['display_id'],'T1')
        self.assertEqual(self.store.user(2)['display_id'],'T2')
        self.assertEqual(self.store.user(3)['display_id'],'1')
        with self.store.db() as c:current=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
        original=self.store.catalog(1)
        original_requests=self.store.requests(1)
        result=create_semester(self.store,1,{'year':2027,'semester':2,'start':'2027-08-02','end':'2027-12-18','confirmed':True,'source_semester_id':current})
        copied=self.store.catalog(1)
        for entity in ['courses','subjects','labs']:
            self.assertEqual([row['display_id'] for row in copied[entity]],[str(i+1) for i in range(len(copied[entity]))])
            self.assertNotEqual(copied[entity][0]['id'],original[entity][0]['id'])
        self.assertEqual(self.store.user(1)['display_id'],'T1')
        self.assertEqual(self.store.user(2)['display_id'],'T2')
        new_subject=copied['subjects'][0]
        with self.store.db() as c:c.execute("UPDATE subjects SET period='Manhã' WHERE id=?",(new_subject['id'],))
        request=self.store.request(3,{'kind':'semanal','subject':new_subject['id'],'slots':[1]})
        self.assertEqual(request['display_id'],'1')
        self.assertNotEqual(request['id'],original_requests[0]['id'])
        historical=self.store.requests(1,current)
        self.assertEqual([r['display_id'] for r in historical],[r['display_id'] for r in original_requests])
        activate_semester(self.store,1,current)
        self.assertEqual(self.store.user(3)['display_id'],'1')

    def test_deleted_numbers_not_reused_and_new_semester_restarts(self):
        lab=manage(self.store,2,{'entity':'labs','action':'create','name':'Teste ID','capacity':'30'})
        viewed=manage(self.store,2,{'entity':'labs','action':'view','id':lab['id']})
        number=int(viewed['display_id'])
        manage(self.store,1,{'entity':'labs','action':'delete','id':lab['id'],'confirmed':True})
        other=manage(self.store,2,{'entity':'labs','action':'create','name':'Outro ID','capacity':'30'})
        self.assertEqual(int(manage(self.store,2,{'entity':'labs','action':'view','id':other['id']})['display_id']),number+1)

    def test_migration_is_idempotent(self):
        with self.store.db() as c:
            before=[tuple(row) for row in c.execute('SELECT * FROM record_identifiers ORDER BY entity,semester_id,number')]
            ensure_identifiers(c);ensure_identifiers(c)
            self.assertEqual(before,[tuple(row) for row in c.execute('SELECT * FROM record_identifiers ORDER BY entity,semester_id,number')])

    def test_failed_transaction_does_not_allocate_number(self):
        with self.store.db() as c:
            current=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            before=c.execute("SELECT max(number) FROM record_identifiers WHERE entity='labs' AND semester_id=?",(current,)).fetchone()[0]
        with self.assertRaises(RuntimeError):
            with self.store.db() as c:
                c.execute('INSERT INTO labs(name,capacity,semester_id) VALUES(?,?,?)',('Falha',30,current))
                raise RuntimeError('rollback')
        with self.store.db() as c:self.assertEqual(before,c.execute("SELECT max(number) FROM record_identifiers WHERE entity='labs' AND semester_id=?",(current,)).fetchone()[0])

    def test_request_schedule_export_and_conflicts_use_semester_number(self):
        with self.store.db() as c:current=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
        create_semester(self.store,1,{'year':2027,'semester':2,'start':'2027-08-02','end':'2027-12-18','confirmed':True,'source_semester_id':current})
        catalog=self.store.catalog(1);lab=catalog['labs'][0]['id']
        first=self.store.request(3,{'kind':'avulsa','title':'Primeira','dates':['2027-08-02'],'slots':[1]})
        second=self.store.request(3,{'kind':'avulsa','title':'Segunda','dates':['2027-08-02'],'slots':[1]})
        self.assertEqual(first['display_id'],'1');self.assertNotEqual(first['id'],1)
        self.store.approve(2,first['id'],lab)
        self.assertEqual(self.store.lab_schedule('2027-08-02')['reservations'][0]['display_id'],'1')
        manifest=export_data(self.store,1,catalog['semester']['semester_id'],'2027-08-02')
        self.assertTrue(any(booking['code']=='R1' for item in manifest['labs'] for booking in item['bookings']))
        with self.assertRaises(ReservationConflict) as caught:self.store.approve(2,second['id'],lab)
        conflict=caught.exception.conflicts[0]
        self.assertEqual(conflict['request_display_id'],'2');self.assertEqual(conflict['reservation_display_id'],'1')
        self.assertEqual(conflict['request_id'],second['id'])

if __name__=='__main__':unittest.main()
