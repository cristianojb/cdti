import unittest
import test_backup as fixture


class LegacyDayAllocationTest(unittest.TestCase):
    setUp = fixture.BackupTest.setUp
    tearDown = fixture.BackupTest.tearDown

    def test_legacy_request_without_details_accepts_weekday_labs(self):
        with self.store.db() as connection:
            connection.execute('DELETE FROM requests')
        request = self.store.request(2, {'kind': 'avulsa', 'title': 'Dois dias', 'dates': ['2026-11-24', '2026-11-25'], 'slots': [1]})
        self.store.approve(2, request['id'], allocations=[{'weekday': 1, 'lab': 1}, {'weekday': 2, 'lab': 2}])
        for day, lab in [('2026-11-24', 1), ('2026-11-25', 2)]:
            self.assertEqual(self.store.lab_schedule(day)['reservations'][0]['lab'], lab)


if __name__ == '__main__':
    unittest.main()
