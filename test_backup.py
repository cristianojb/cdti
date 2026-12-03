"""Backup regressions exercised only on disposable databases."""
import os,tempfile,sqlite3,unittest,json
from pathlib import Path
from contextlib import closing

# Import the application without opening or migrating the live database.
_bootstrap=tempfile.TemporaryDirectory()
_previous=os.environ.get('CDTI_DB')
os.environ['CDTI_DB']=str(Path(_bootstrap.name)/'bootstrap.db')
from test_support import Store
from backup_ops import export_backup,restore_backup
if _previous is None:os.environ.pop('CDTI_DB',None)
else:os.environ['CDTI_DB']=_previous
_bootstrap.cleanup()


def contents(path):
    with closing(sqlite3.connect(path)) as c:
        schema=c.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_autoindex%' ORDER BY type,name").fetchall()
        rows={name:sorted(c.execute('SELECT * FROM "'+name.replace('"','""')+'"').fetchall(),key=repr) for kind,name,_,_ in schema if kind=='table'}
        return schema,rows


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.root=Path(self.directory.name)
        self.store=Store(self.root/'current.db');self.store.setup('admin123');self.store=Store(self.store.path)
        with self.store.db() as c:
            current=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            c.execute("INSERT INTO semesters(name,year,semester,start,end) VALUES('2027S1',2027,1,'2027-02-01','2027-06-30')")
            second=c.execute('SELECT last_insert_rowid()').fetchone()[0]
            c.execute('UPDATE semesters SET timetable=(SELECT timetable FROM semesters WHERE id=?) WHERE id=?',(current,second))
            c.execute('INSERT INTO semester_user_profiles(semester_id,user_id,name,abbreviation,role,base_role,active) VALUES(?,?,?,?,?,?,0)',(second,3,'Nome histórico','Nome histórico','professor','professor'))
            c.execute("UPDATE users SET abbreviation='Técnico teste',must_change_password=1 WHERE id=2")
            c.execute("UPDATE labs SET category='Sala ambiente',capacity=30 WHERE id=1")
            dates=['2026-08-03','2026-08-04']
            details=[{'weekday':0,'dates':dates[:1],'slots':[1,2],'lab':1},{'weekday':1,'dates':dates[1:],'slots':[7],'lab':2}]
            c.execute("INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab,schedule_details,lab_exceptions,requested_by,request_origin,requester_name,extra_classes,semester_id,active,cancellation_status) VALUES(3,'pontual','Teste completo',1,?,?,'Aprovada',1,?,?,2,'RT','Técnico teste',1,?,1,'Pendente')",(json.dumps(dates),'[1,2,7]',json.dumps(details),json.dumps([{'date':dates[1],'lab':None}]),current))
        self.original=export_backup(self.store);self.expected=contents(self.store.path)

    def tearDown(self):self.directory.cleanup()

    def changed_backup(self,sql):
        path=self.root/'changed.db';path.write_bytes(self.original)
        with closing(sqlite3.connect(path)) as c:
            c.executescript(sql);c.commit()
        return path.read_bytes()

    def assert_rejected_without_change(self,data):
        before=contents(self.store.path)
        with self.assertRaises(ValueError):restore_backup(self.store,data,False)
        self.assertEqual(contents(self.store.path),before)

    def test_round_trip_all_tables_and_optional_safety_copy(self):
        with self.store.db() as c:c.execute("UPDATE labs SET capacity=99 WHERE id=1")
        changed=contents(self.store.path)
        safety=restore_backup(self.store,self.original,True)
        self.assertEqual(contents(self.store.path),self.expected)
        self.assertEqual(contents(safety),changed)
        self.store=Store(self.store.path)
        self.assertEqual(contents(self.store.path),self.expected)
        self.assertIsNone(restore_backup(self.store,self.original,False))

    def test_reject_missing_current_semester_tables(self):
        for table in ['semesters','semester_selection','semester_user_profiles']:
            with self.subTest(table=table):self.assert_rejected_without_change(self.changed_backup('DROP TABLE '+table))

    def test_reject_missing_profile_columns(self):
        self.assert_rejected_without_change(self.changed_backup('ALTER TABLE semester_user_profiles DROP COLUMN abbreviation'))

    def test_reject_missing_semester_selection(self):
        self.assert_rejected_without_change(self.changed_backup('DELETE FROM semester_selection'))

    def test_reject_invalid_semester_and_missing_integrity_rules(self):
        for sql in ['UPDATE semester_selection SET semester_id=999',"UPDATE settings SET start='2020-01-01'",'DROP TRIGGER request_semester_fixed']:
            with self.subTest(sql=sql):self.assert_rejected_without_change(self.changed_backup(sql))

    def test_reject_incomplete_corrupt_and_wrong_files(self):
        for data in [b'not a backup',b'SQLite format 3\0' + b'x'*300,self.original[:200]]:
            with self.subTest(size=len(data)):self.assert_rejected_without_change(data)
        self.assert_rejected_without_change(self.changed_backup('DROP TABLE labs'))

    def test_complete_backup_before_public_numbering_is_upgraded(self):
        with self.store.db() as c:triggers=[row[0] for row in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND name LIKE 'identifier_%'")]
        sql=';'.join('DROP TRIGGER '+name for name in triggers)+';DROP TABLE record_identifiers;'
        legacy=self.changed_backup(sql)
        restore_backup(self.store,legacy,False)
        self.assertEqual(contents(self.store.path),self.expected)

if __name__=='__main__':unittest.main()
