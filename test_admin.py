import unittest, tempfile
from pathlib import Path
from test_support import Store
from admin_ops import manage

class AdminTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(Path(self.tmp.name)/'test.db'); self.store.setup('admin123')
    def tearDown(self): self.tmp.cleanup()
    def test_permission_and_details(self):
        with self.assertRaises(PermissionError): manage(self.store,2,{'entity':'users','action':'view','id':3})
        r=manage(self.store,1,{'entity':'users','action':'view','id':3})
        self.assertNotIn('hash',r)
    def test_edit_and_password(self):
        manage(self.store,1,{'entity':'users','action':'edit','id':3,'name':'Ana editada','login':'ana','role':'professor'})
        manage(self.store,1,{'entity':'users','action':'password','id':3,'password':'nova123'})
        self.assertEqual(self.store.login('ana','nova123')['name'],'Ana editada')
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'users','action':'password','id':3,'password':'abcdef'})
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'users','action':'delete','id':1,'confirmed':True})
    def test_reference_guards(self):
        for entity,rid in [('users',3),('users',4),('courses',1)]:
            with self.assertRaises(ValueError): manage(self.store,1,{'entity':entity,'action':'delete','id':rid,'confirmed':True})
        self.store.request(3,{'kind':'pontual','subject':1,'dates':['2026-10-26'],'slots':[1]})
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'subjects','action':'delete','id':1,'confirmed':True})
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'subjects','action':'edit','id':1,'name':'Web','course':1,'professor':3,'weekday':1,'slots':[1]})
    def test_edit_catalog_and_confirmed_delete(self):
        manage(self.store,1,{'entity':'labs','action':'edit','id':3,'name':'Laboratório 03A','capacity':35})
        self.assertEqual(manage(self.store,1,{'entity':'labs','action':'view','id':3})['capacity'],35)
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'labs','action':'delete','id':3})
        manage(self.store,1,{'entity':'labs','action':'delete','id':3,'confirmed':True})
        with self.assertRaises(ValueError): manage(self.store,1,{'entity':'labs','action':'view','id':3})
    def test_course_subject_and_coordinator_links(self):
        manage(self.store,1,{'entity':'courses','action':'edit','id':1,'name':'ADS atualizado','coordinator_id':4})
        manage(self.store,1,{'entity':'users','action':'edit','id':4,'name':'Carla atualizada','login':'coordenador','role':'coordenador'})
        course=manage(self.store,1,{'entity':'courses','action':'view','id':1})
        self.assertEqual(course['coordinator'],'Carla atualizada')
        self.assertEqual(course['name'],'ADS atualizado')
        manage(self.store,1,{'entity':'subjects','action':'edit','id':3,'name':'Informática atualizada','course':1,'professor':3,'weekday':4,'slots':[3],'semester':'2º semestre','period':'Noite'})
        subject=manage(Store(self.store.path),1,{'entity':'subjects','action':'view','id':3})
        self.assertEqual(subject['course'],1)
        self.assertEqual(subject['slots'],'[3]')
        self.assertEqual((subject['semester'],subject['period']),('2º semestre','Noite'))

if __name__=='__main__': unittest.main()
