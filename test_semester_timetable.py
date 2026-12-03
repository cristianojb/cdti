"""Regressões da grade horária em bancos descartáveis."""
import json
import tempfile
import unittest
from pathlib import Path

import test_backup as fixture
from semester_ops import create_semester, edit_semester, delete_semester
from semester_timetable import get_timetable, validate_timetable
from admin_ops import manage
from backup_ops import export_backup, restore_backup


class SemesterTimetableTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = fixture.Store(Path(self.directory.name)/'test.db')
        self.store.setup('admin123')
        self.store = fixture.Store(self.store.path)
        self.catalog = self.store.catalog(1)
        self.scope = self.catalog['view_semester_id']
        with self.store.db() as connection:
            connection.execute("UPDATE subjects SET period=?,semester='1',schedules=? WHERE id=1",
                               ('Manhã', json.dumps([{'weekday': 0, 'slots': [1, 2]}])))

    def tearDown(self):
        self.directory.cleanup()

    def edit(self, grid, confirmed=True):
        return edit_semester(self.store, 1, {
            'id': self.scope, 'start': self.catalog['semester']['start'],
            'end': self.catalog['semester']['end'], 'timetable': grid,
            'confirmed': True, 'confirm_timetable_changes': confirmed,
        })

    def test_changed_times_require_confirmation_and_leave_subject_pending(self):
        request = self.store.request(3, {
            'kind': 'avulsa', 'title': 'Teste', 'dates': ['2026-09-07'], 'slots': [1],
        })
        grid = self.catalog['timetable']
        grid['Manhã'][0]['start'] = '07:00'
        before = export_backup(self.store)
        with self.assertRaises(ValueError):
            self.edit(grid, False)
        self.assertEqual(fixture.contents(self.store.path), self.backup_contents(before))
        result = self.edit(grid)
        self.assertIn(1, result['pending_subjects'])
        self.assertEqual(result['cancelled_requests'], [request['id']])
        row = self.store.requests(1)[0]
        self.assertEqual(row['status'], 'Reserva cancelada')
        self.assertEqual(row['slot_names'][0], '07:10–07:55')
        subject = next(row for row in self.store.catalog(1)['subjects'] if row['id'] == 1)
        self.assertEqual(subject['schedule_status'], 'Horários pendentes')
        self.assertEqual(json.loads(subject['slots']), [])
        with self.assertRaises(ValueError):
            self.store.request(3, {'kind': 'semanal', 'subject': 1, 'slots': [1]})

    def backup_contents(self, raw):
        path = Path(self.directory.name)/'snapshot.db'
        path.write_bytes(raw)
        return fixture.contents(path)

    def test_inserting_time_remaps_unchanged_subjects_and_requests(self):
        request = self.store.request(3, {
            'kind': 'avulsa', 'title': 'Teste', 'dates': ['2026-09-07'], 'slots': [1, 2],
        })
        grid = self.catalog['timetable']
        grid['Manhã'].insert(0, {'start': '06:20', 'end': '07:00'})
        result = self.edit(grid)
        self.assertFalse(result['pending_subjects'])
        self.assertFalse(result['cancelled_requests'])
        row = next(row for row in self.store.requests(1) if row['id'] == request['id'])
        self.assertEqual(row['slots'], [2, 3])
        self.assertEqual([row['slot_names'][slot-1] for slot in row['slots']], ['07:10–07:55', '07:55–08:40'])

    def test_copy_isolates_grid_and_deletion_preserves_shared_users(self):
        target = create_semester(self.store, 1, {
            'year': 2027, 'semester': 1, 'start': '2027-02-01', 'end': '2027-06-30',
            'source_semester_id': self.scope, 'confirmed': True,
        })['id']
        with self.store.db() as connection:
            original = get_timetable(connection, self.scope)
            connection.execute(
                "INSERT INTO users(name,login,hash,role,semester_id) SELECT 'Exclusive','exclusive',hash,'professor',? FROM users WHERE id=3",
                (self.scope,),
            )
        changed = json.loads(json.dumps(original))
        changed['Manhã'][0]['start'] = '07:00'
        edit_semester(self.store, 1, {
            'id': target, 'start': '2027-02-01', 'end': '2027-06-30',
            'timetable': changed, 'confirmed': True, 'confirm_timetable_changes': True,
        })
        with self.store.db() as connection:
            self.assertEqual(get_timetable(connection, self.scope), original)
        delete_semester(self.store, 1, {'id': self.scope, 'confirmed': True})
        with self.store.db() as connection:
            self.assertIsNotNone(connection.execute('SELECT 1 FROM users WHERE id=3').fetchone())
            self.assertIsNone(connection.execute("SELECT 1 FROM users WHERE login='exclusive'").fetchone())
            self.assertIsNotNone(connection.execute('SELECT 1 FROM courses WHERE semester_id=?', (target,)).fetchone())
        with self.assertRaises(ValueError):
            delete_semester(self.store, 1, {'id': target, 'confirmed': True})

    def test_legacy_backup_upgrades_and_restart_keeps_custom_grid(self):
        with self.store.db() as connection:
            connection.execute('ALTER TABLE semesters DROP COLUMN timetable')
            connection.execute('ALTER TABLE subjects DROP COLUMN schedule_status')
            connection.execute('ALTER TABLE requests DROP COLUMN slot_snapshot')
        legacy = export_backup(self.store)
        self.store = fixture.Store(self.store.path)
        restore_backup(self.store, legacy, False)
        grid = self.catalog['timetable']
        grid['Manhã'][0]['start'] = '07:00'
        self.edit(grid)
        self.store = fixture.Store(self.store.path)
        self.assertEqual(self.store.catalog(1)['slots'][0], '07:00–07:55')

    def test_only_admin_cancels_subjects_and_invalid_grids_are_rejected(self):
        with self.assertRaises(PermissionError):
            manage(self.store, 2, {'entity': 'subjects', 'id': 1, 'action': 'cancel', 'confirmed': True})
        manage(self.store, 1, {'entity': 'subjects', 'id': 1, 'action': 'cancel', 'confirmed': True})
        self.assertEqual(next(row for row in self.store.catalog(1)['subjects'] if row['id'] == 1)['schedule_status'], 'Cancelada')
        with self.assertRaises(ValueError):
            validate_timetable({'Manhã': [], 'Tarde': [], 'Noite': []})
        grid = self.catalog['timetable']
        grid['Tarde'] = [{'start': '08:00', 'end': '09:00'}]
        with self.assertRaises(ValueError):
            validate_timetable(grid)


if __name__ == '__main__':
    unittest.main()
