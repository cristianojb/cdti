import json
import unittest
import test_backup
from admin_ops import manage
from subject_reservation_ops import SubjectReservationConflict


class SubjectReservationEditTest(unittest.TestCase):
    setUp = test_backup.BackupTest.setUp
    tearDown = test_backup.BackupTest.tearDown

    def payload(self):
        with self.store.db() as c:
            c.execute("UPDATE subjects SET period='Manhã',schedules='[{\"weekday\":0,\"slots\":[1,2]}]' WHERE id=1")
            row = dict(c.execute('SELECT * FROM subjects WHERE id=1').fetchone())
            c.execute("UPDATE requests SET kind='semanal',dates='[\"2026-08-03\"]',slots='[1,2]',schedule_details='[]',extra_classes=0,lab_exceptions='[]' WHERE subject=1")
        return {**row, 'entity': 'subjects', 'action': 'edit', 'slots': [1, 2], 'schedules': [{'weekday': 0, 'slots': [1, 2]}]}

    def test_professor_change_keeps_booking_and_requester(self):
        p = self.payload()
        before = self.store.requests(1)[0]
        result = manage(self.store, 2, {**p, 'professor': 4})
        after = self.store.requests(1)[0]
        self.assertEqual(result['invalidated_requests'], [])
        self.assertEqual(after['owner'], 4)
        self.assertEqual(after['professor'], 'Carla Souza')
        for field in ['id','status','lab','dates','slots','requested_by','request_origin','created','lab_exceptions']:
            self.assertEqual(after[field], before[field])

    def test_conflict_decline_rolls_back_then_staff_accepts(self):
        p = self.payload()
        p.update(schedules=[{'weekday': 1, 'slots': [1, 2]}], weekday=1, professor=4)
        before = test_backup.contents(self.store.path)
        with self.assertRaises(SubjectReservationConflict) as conflict:
            manage(self.store, 1, p)
        self.assertEqual(test_backup.contents(self.store.path), before)
        affected = conflict.exception.requests
        self.assertEqual(len(affected), 1)
        with self.assertRaises(SubjectReservationConflict):
            manage(self.store, 1, {**p, 'cancel_incompatible_requests': []})
        result = manage(self.store, 1, {**p, 'cancel_incompatible_requests': [r['id'] for r in affected]})
        self.assertEqual(result['invalidated_requests'], affected)
        row = self.store.requests(1)[0]
        self.assertEqual(row['status'], 'Reserva removida')
        self.assertEqual(row['owner'], 4)
        self.assertEqual(self.store.lab_schedule('2026-08-03')['reservations'], [])
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT weekday FROM subjects WHERE id=1').fetchone()[0], 1)

    def test_coordinator_only_requests_withdrawal_then_staff_accepts(self):
        p=self.payload();p.update(schedules=[{'weekday':1,'slots':[1]}],weekday=1,slots=[1])
        with self.store.db() as c:original=dict(c.execute('SELECT * FROM subjects WHERE id=1').fetchone())
        with self.assertRaises(SubjectReservationConflict) as conflict:manage(self.store,4,p)
        ids=[row['id'] for row in conflict.exception.requests]
        result=manage(self.store,4,{**p,'cancel_incompatible_requests':ids})
        row=self.store.requests(4,coordinated=True)[0]
        self.assertEqual(row['status'],'Aprovada');self.assertEqual(row['cancellation_status'],'Pendente')
        self.assertIsNone(row['cancellation_decided_by']);self.assertEqual(result['withdrawal_requested'],conflict.exception.requests)
        self.assertEqual(result.get('invalidated_requests',[]),[])
        with self.store.db() as c:self.assertEqual(dict(c.execute('SELECT * FROM subjects WHERE id=1').fetchone()),original)
        self.assertTrue(self.store.lab_schedule('2026-08-03')['reservations'])
        for action in [self.store.accept_cancellation,self.store.remove_reservation]:
            with self.assertRaises(PermissionError):action(4,row['id'])
        self.store.accept_cancellation(2,row['id'])
        self.assertEqual(self.store.requests(4,coordinated=True)[0]['status'],'Reserva desfeita')
        self.assertEqual(self.store.lab_schedule('2026-08-03')['reservations'],[])
        manage(self.store,4,p)
        new=self.store.request_batch(4,{'kind':'semanal','subject':1,'on_behalf':True,'schedules':[{'weekday':1,'slots':[1]}]})['requests'][0]
        self.assertEqual(new['status'],'Pendente')

    def test_coordinator_cannot_remove_pending_requests_by_subject_edit(self):
        p=self.payload();p.update(schedules=[{'weekday':1,'slots':[1]}],weekday=1,slots=[1])
        with self.store.db() as c:c.execute("UPDATE requests SET status='Pendente' WHERE subject=1")
        before=test_backup.contents(self.store.path)
        with self.assertRaises(ValueError):manage(self.store,4,{**p,'cancel_incompatible_requests':[self.store.requests(1)[0]['id']]})
        self.assertEqual(test_backup.contents(self.store.path),before)

    def test_extra_and_finished_requests_do_not_block(self):
        p = self.payload()
        with self.store.db() as c:
            c.execute("UPDATE requests SET kind='pontual',extra_classes=1 WHERE subject=1")
        p.update(schedules=[{'weekday': 1, 'slots': [1]}], weekday=1, slots=[1])
        self.assertEqual(manage(self.store, 2, p)['invalidated_requests'], [])
        with self.store.db() as c:
            c.execute("UPDATE requests SET kind='semanal',extra_classes=0,status='Reserva removida' WHERE subject=1")
        self.assertEqual(manage(self.store, 2, p)['invalidated_requests'], [])

    def test_admin_refiles_on_behalf_of_teacher(self):
        self.payload()
        row = self.store.request_batch(1, {'kind': 'semanal', 'subject': 1, 'on_behalf': True, 'schedules': [{'weekday': 0, 'slots': [1]}]})['requests'][0]
        self.assertEqual(row['owner'], 3)
        self.assertEqual(row['requested_by'], 1)
        self.assertEqual(row['request_origin'], 'RT')


if __name__ == '__main__':
    unittest.main()
