import json
import unittest
import test_backup


class UnreservedDayTest(unittest.TestCase):
    setUp = test_backup.BackupTest.setUp
    tearDown = test_backup.BackupTest.tearDown

    def request(self):
        with self.store.db() as c:
            c.execute('DELETE FROM requests')
            c.execute("UPDATE subjects SET period='Manhã',schedules='[{\"weekday\":0,\"slots\":[1]},{\"weekday\":2,\"slots\":[3]}]' WHERE id=1")
        return self.store.request_batch(3, {'kind': 'pontual', 'subject': 1, 'schedules': [{'weekday': 0, 'slots': [1], 'dates': ['2026-08-03']}, {'weekday': 2, 'slots': [3], 'dates': ['2026-08-05']}]})['requests'][0]

    def test_first_day_unreserved_second_day_appears_and_no_conflict_on_free_day(self):
        row = self.request()
        self.store.approve(2, row['id'], allocations=[{'weekday': 0, 'lab': None}, {'weekday': 2, 'lab': 1}])
        saved = self.store.requests(1)[0]
        self.assertEqual(saved['status'], 'Aprovada')
        self.assertIsNone(saved['schedule_details'][0]['lab'])
        self.assertEqual(self.store.lab_schedule('2026-08-03')['reservations'], [])
        self.assertEqual(self.store.lab_schedule('2026-08-05')['reservations'][0]['lab'], 1)
        other = self.store.request(3, {'kind': 'avulsa', 'title': 'Livre', 'dates': ['2026-08-03'], 'slots': [1]})
        self.store.approve(1, other['id'], 1)
        self.assertEqual(len(self.store.lab_schedule('2026-08-03')['reservations']), 1)

    def test_all_days_unreserved_and_reassignment(self):
        row = self.request()
        empty = [{'weekday': 0, 'lab': None}, {'weekday': 2, 'lab': None}]
        self.store.approve(1, row['id'], allocations=empty)
        self.assertEqual(self.store.lab_schedule('2026-08-05')['reservations'], [])
        self.store.approve(2, row['id'], allocations=[{'weekday': 0, 'lab': 1}, {'weekday': 2, 'lab': None}], reassign=True)
        self.assertEqual(self.store.lab_schedule('2026-08-03')['reservations'][0]['lab'], 1)
        self.assertEqual(self.store.lab_schedule('2026-08-05')['reservations'], [])

    def test_missing_and_invalid_labs_remain_rejected(self):
        row = self.request()
        for lab in ['', 0, False, 999]:
            with self.assertRaises(ValueError):
                self.store.approve(1, row['id'], allocations=[{'weekday': 0, 'lab': None}, {'weekday': 2, 'lab': lab}])
        with self.assertRaises(ValueError):
            self.store.approve(1, row['id'], allocations=[{'weekday': 0}, {'weekday': 2, 'lab': 1}])
        self.assertEqual(self.store.requests(1)[0]['status'], 'Pendente')

    def test_normal_allocations_and_conflicts_still_work(self):
        row = self.request()
        other = self.store.request(3, {'kind': 'avulsa', 'title': 'Ocupado', 'dates': ['2026-08-05'], 'slots': [3]})
        self.store.approve(1, other['id'], 1)
        with self.assertRaises(ValueError):
            self.store.approve(2, row['id'], allocations=[{'weekday': 0, 'lab': 2}, {'weekday': 2, 'lab': 1}])
        saved = next(r for r in self.store.requests(1) if r['id'] == row['id'])
        self.assertEqual(saved['status'], 'Pendente')
        self.store.approve(2, row['id'], allocations=[{'weekday': 0, 'lab': 1}, {'weekday': 2, 'lab': 2}])
        self.assertEqual(self.store.lab_schedule('2026-08-03')['reservations'][0]['lab'], 1)
        self.assertEqual({r['lab'] for r in self.store.lab_schedule('2026-08-05')['reservations']}, {1, 2})


if __name__ == '__main__':
    unittest.main()
