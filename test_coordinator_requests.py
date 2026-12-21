import json
import unittest
import test_backup


class CoordinatorRequestsTest(unittest.TestCase):
    setUp = test_backup.BackupTest.setUp
    tearDown = test_backup.BackupTest.tearDown

    def seed(self):
        with self.store.db() as c:
            current = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            other = c.execute('SELECT id FROM semesters WHERE id<>?', (current,)).fetchone()[0]
            # Course 2 belongs to Carla; course 1 is deliberately unrelated.
            c.execute("UPDATE courses SET coordinator=NULL,coordinator_id=NULL WHERE id=1")
            result = []
            for subject, owner, requester, status, semester in [
                (3, 3, 3, 'Pendente', current),
                (3, None, 2, 'Aprovada', current),
                (3, 3, 4, 'Reserva removida', current),
                (1, 4, 4, 'Pendente', current),
                (3, 3, 3, 'Pendente', other),
            ]:
                row = c.execute("INSERT INTO requests(owner,requested_by,kind,title,subject,dates,slots,status,semester_id) VALUES(?,?,'semanal','Teste',?,'[\"2026-08-03\"]','[1]',?,?)", (owner, requester, subject, status, semester))
                result.append(row.lastrowid)
        return result

    def test_only_coordinated_courses_current_semester_all_statuses(self):
        ids = self.seed()
        before = test_backup.contents(self.store.path)
        rows = self.store.requests(4, coordinated=True)
        self.assertEqual({row['id'] for row in rows}, set(ids[:3]))
        self.assertEqual({row['status'] for row in rows}, {'Pendente', 'Aprovada', 'Reserva removida'})
        self.assertTrue(all(row['course_id'] == 2 for row in rows))
        self.assertEqual(test_backup.contents(self.store.path), before)
        own = {row['id'] for row in self.store.requests(4)}
        self.assertIn(ids[3], own)
        self.assertNotIn(ids[0], own)
        self.assertNotIn(ids[2], own)

    def test_coordination_access_restricted(self):
        self.seed()
        for uid in [1, 2, 3]:
            with self.assertRaises(PermissionError):
                self.store.requests(uid, coordinated=True)
        with self.store.db() as c:
            other = c.execute('SELECT id FROM semesters WHERE id<>(SELECT semester_id FROM semester_selection)').fetchone()[0]
        with self.assertRaises(PermissionError):
            self.store.requests(4, other, coordinated=True)
        with self.store.db() as c:
            c.execute("UPDATE courses SET coordinator=NULL,coordinator_id=NULL")
        self.assertEqual(self.store.requests(4, coordinated=True), [])

    def test_state_has_separate_readonly_collection(self):
        import app
        import threading
        from urllib.request import Request, urlopen
        ids = self.seed()
        old_store, old_sessions = app.store, app.sessions
        from tab_sessions import TabSession
        app.store, app.sessions = self.store, {'coordinator': TabSession(4,'c'*32), 'professor': TabSession(3,'p'*32)}
        server = app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            def state(token):
                with urlopen(Request('http://127.0.0.1:'+str(server.server_port)+'/api/state', headers={'Authorization':'Bearer '+token,'X-CDTI-Tab':('c' if token=='coordinator' else 'p')*32})) as response:
                    return json.load(response)
            data = state('coordinator')
            self.assertEqual({r['id'] for r in data['coordinated_requests']}, set(ids[:3]))
            self.assertNotIn(ids[0], {r['id'] for r in data['requests']})
            self.assertNotIn('coordinated_requests', state('professor'))
        finally:
            server.shutdown()
            server.server_close()
            worker.join()
            app.store, app.sessions = old_store, old_sessions

    def test_delegated_creation_still_returns_created_request(self):
        self.seed()
        with self.store.db() as c:
            c.execute("UPDATE subjects SET period='Manhã',schedules='[{\"weekday\":0,\"slots\":[1,2]}]' WHERE id=3")
        payload = {'kind': 'semanal', 'subject': 3, 'on_behalf': True, 'weekday': 0, 'slots': [1]}
        single = self.store.request(4, payload)
        batch = self.store.request_batch(4, {**payload, 'schedules': [{'weekday': 0, 'slots': [2]}]})
        self.assertEqual(len(batch['requests']), 1)
        ids = {single['id'], batch['requests'][0]['id']}
        self.assertTrue(ids.isdisjoint({r['id'] for r in self.store.requests(4)}))
        self.assertTrue(ids.issubset({r['id'] for r in self.store.requests(4, coordinated=True)}))


if __name__ == '__main__':
    unittest.main()
