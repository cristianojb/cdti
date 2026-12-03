import json
import unittest
import test_backup as fixture
from admin_ops import manage


class SpaceRegistryTest(unittest.TestCase):
    setUp=fixture.BackupTest.setUp
    tearDown=fixture.BackupTest.tearDown

    def test_migrate_course_rooms_without_duplicate_laboratories(self):
        from space_registry import ensure_space_registry
        with self.store.db() as c:
            semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            c.execute("UPDATE labs SET name='Laboratório 106',abbreviation='106' WHERE id=1")
            rooms={'unit':'semestre','periods':{'Manhã':['106','Sala 107','107',None,None,None]}}
            c.execute("UPDATE courses SET room_assignments=?,periods='[\"Manhã\"]',period='Manhã' WHERE id=1",(json.dumps(rooms),))
            before=c.execute('SELECT count(*) FROM labs').fetchone()[0]
            ensure_space_registry(c);ensure_space_registry(c)
            self.assertEqual(c.execute('SELECT count(*) FROM labs').fetchone()[0],before+1)
            self.assertEqual(c.execute('SELECT abbreviation,is_classroom FROM labs WHERE is_classroom=1').fetchall()[0][:],('107',1))
            values=json.loads(c.execute('SELECT room_assignments FROM courses WHERE id=1').fetchone()[0])['periods']['Manhã']
            self.assertEqual(values[:3],['106','107','107'])
        catalog=self.store.catalog(1)
        self.assertTrue(any(row['is_classroom'] for row in catalog['spaces']))
        self.assertTrue(all(not row['is_classroom'] for row in catalog['labs']))
        self.assertTrue(all(not row['is_classroom'] for row in self.store.lab_schedule('2026-11-25')['labs']))

    def test_create_permissions_duplicates_course_selection_and_references(self):
        room=manage(self.store,2,{'entity':'labs','action':'create','is_classroom':True,'name':'Sala 701','abbreviation':'701','capacity':''})
        with self.assertRaises(PermissionError):manage(self.store,3,{'entity':'labs','action':'create','is_classroom':True,'name':'Sala 702','abbreviation':'702'})
        for p in [{'name':'Laboratório 701','abbreviation':'701'},{'name':'Outra sala','abbreviation':'Sala 701'},{'name':'Sala 0701','abbreviation':'0701'}]:
            with self.assertRaises(ValueError):manage(self.store,2,{'entity':'labs','action':'create',**p})
        with self.store.db() as c:
            course=dict(c.execute('SELECT * FROM courses WHERE id=1').fetchone())
        base={**course,'entity':'courses','action':'edit','periods':['Manhã'],'coordinator_id':4}
        with self.assertRaises(ValueError):manage(self.store,1,{**base,'room_assignments':{'Manhã':['999',None,None,None,None,None]}})
        manage(self.store,1,{**base,'room_assignments':{'Manhã':['701',None,None,None,None,None]}})
        with self.assertRaises(ValueError):manage(self.store,1,{'entity':'labs','action':'delete','id':room['id'],'confirmed':True})
        manage(self.store,2,{'entity':'labs','action':'edit','id':room['id'],'name':'Sala 702','abbreviation':'702','capacity':''})
        with self.store.db() as c:self.assertEqual(json.loads(c.execute('SELECT room_assignments FROM courses WHERE id=1').fetchone()[0])['periods']['Manhã'][0],'702')
        pending=self.store.request(2,{'kind':'avulsa','title':'Teste','dates':['2026-11-25'],'slots':[1]})
        with self.assertRaises(ValueError):self.store.approve(2,pending['id'],room['id'])

    def test_semester_copy_and_legacy_backup_preserve_room_registry(self):
        from backup_ops import export_backup,restore_backup
        import sqlite3
        from contextlib import closing
        room=manage(self.store,1,{'entity':'labs','action':'create','is_classroom':True,'name':'Sala 703','abbreviation':'703'})
        with self.store.db() as c:
            current=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
            c.execute('UPDATE courses SET room_assignments=? WHERE id=1',(json.dumps({'unit':'semestre','periods':{'Manhã':['703',None,None,None,None,None]}}),))
        from semester_ops import create_semester
        result=create_semester(self.store,1,{'year':2027,'semester':2,'start':'2027-08-01','end':'2027-12-20','confirmed':True,'source_semester_id':current})
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM labs WHERE semester_id=? AND is_classroom=1',(result['id'],)).fetchone()[0],1)
            self.assertEqual(json.loads(c.execute('SELECT room_assignments FROM courses WHERE semester_id=? ORDER BY id LIMIT 1',(result['id'],)).fetchone()[0])['periods']['Manhã'][0],'703')
        saved=fixture.contents(self.store.path);backup=export_backup(self.store)
        restore_backup(self.store,backup,False);self.assertEqual(fixture.contents(self.store.path),saved)
        legacy=self.root/'legacy-spaces.db';legacy.write_bytes(backup)
        with closing(sqlite3.connect(legacy)) as c:
            c.execute('DELETE FROM labs WHERE is_classroom=1')
            c.execute('ALTER TABLE labs DROP COLUMN is_classroom');c.commit()
        restore_backup(self.store,legacy.read_bytes(),False)
        with self.store.db() as c:self.assertEqual(c.execute('SELECT count(*) FROM labs WHERE is_classroom=1').fetchone()[0],2)

    def test_long_registered_label_can_be_selected_and_renamed(self):
        label='R'*61
        room=manage(self.store,1,{'entity':'labs','action':'create','is_classroom':True,'name':'Sala longa','abbreviation':label})
        with self.store.db() as c:course=dict(c.execute('SELECT * FROM courses WHERE id=1').fetchone())
        base={**course,'entity':'courses','action':'edit','periods':['Manhã'],'coordinator_id':4}
        manage(self.store,1,{**base,'room_assignments':{'Manhã':[label,None,None,None,None,None]}})
        longer='R'*120
        manage(self.store,2,{'entity':'labs','action':'edit','id':room['id'],'name':'Sala longa','abbreviation':longer})
        manage(self.store,1,{**base,'room_assignments':{'Manhã':[longer,None,None,None,None,None]}})


if __name__=='__main__':unittest.main()
