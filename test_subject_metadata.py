import unittest,sqlite3,tempfile
from pathlib import Path
from subject_metadata import ensure_subject_metadata

class SubjectMetadataTest(unittest.TestCase):
    def test_migration_preserves_ids_links_and_schedules(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.execute('CREATE TABLE subjects(id INTEGER PRIMARY KEY,name TEXT,course INTEGER,professor INTEGER,weekday INTEGER,slots TEXT,schedules TEXT)')
        c.execute('INSERT INTO subjects VALUES(17,?,11,9,0,?,?)',('Algoritmos — 1º semestre · Manhã','[1,2]','[{"weekday":0,"slots":[1,2]}]'))
        c.execute('INSERT INTO subjects VALUES(18,?,11,9,0,?,NULL)',('Nome sem informação de turma','[1]'))
        ensure_subject_metadata(c)
        row=dict(c.execute('SELECT * FROM subjects WHERE id=17').fetchone())
        self.assertEqual((row['name'],row['semester'],row['period']),('Algoritmos','1º semestre','Manhã'))
        self.assertEqual((row['id'],row['course'],row['professor'],row['slots']),(17,11,9,'[1,2]'))
        self.assertEqual(c.execute('SELECT semester FROM subjects WHERE id=18').fetchone()[0],None)
        ensure_subject_metadata(c)
        self.assertEqual(dict(c.execute('SELECT * FROM subjects WHERE id=17').fetchone()),row)
        c.close()
    def test_annual_label_is_preserved(self):
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.execute('CREATE TABLE subjects(id INTEGER PRIMARY KEY,name TEXT)');c.execute('INSERT INTO subjects VALUES(1,?)',('Matemática — 1º ano · Manhã',))
        ensure_subject_metadata(c)
        self.assertEqual(dict(c.execute('SELECT * FROM subjects').fetchone()),{'id':1,'name':'Matemática','semester':'1º ano','period':'Manhã','abbreviation':'Matemática'})
        c.close()

if __name__=='__main__':unittest.main()
