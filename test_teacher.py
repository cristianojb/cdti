import unittest, tempfile, json
from pathlib import Path
from test_support import Store, password

class TeacherTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.store=Store(Path(self.tmp.name)/'test.db'); self.store.setup('admin123')
        with self.store.db() as c:
            self.other=c.execute('INSERT INTO users(name,login,role,hash) VALUES(?,?,?,?)',('Outro professor','outro','professor',password('outro123'))).lastrowid
            c.execute('INSERT INTO subjects(id,name,course,professor,weekday,slots) VALUES(4,?,?,?,?,?)',('Outra disciplina',1,self.other,0,'[1,2]'))
    def tearDown(self): self.tmp.cleanup()
    def test_catalog_is_scoped(self):
        own=self.store.catalog(3)
        self.assertEqual({s['id'] for s in own['subjects']},{1,2,3})
        self.assertEqual([s['id'] for s in self.store.catalog(self.other)['subjects']],[4])
        self.assertNotIn(4,[s['id'] for s in own['subjects']])
    def test_request_ownership_and_three_types(self):
        with self.assertRaises(ValueError): self.store.request(3,{'kind':'semanal','subject':4,'slots':[1]})
        with self.assertRaises(ValueError): self.store.request(self.other,{'kind':'pontual','subject':1,'slots':[1],'dates':['2026-10-26']})
        for kind in ['semanal','pontual','avulsa']:
            r=self.store.request(3,{'kind':kind,'subject':1,'title':'Oficina','slots':[1],'dates':['2026-10-26']})
            self.assertEqual(r['status'],'Pendente')
        self.assertEqual(self.store.requests(self.other),[])
    def test_rejection_permissions_and_final_states(self):
        r=self.store.request(3,{'kind':'semanal','subject':1,'slots':[1]})
        with self.assertRaises(PermissionError): self.store.reject(3,r['id'])
        self.store.reject(2,r['id'])
        self.assertEqual(self.store.requests(3)[0]['status'],'Rejeitada')
        self.assertIsNone(self.store.requests(3)[0]['lab'])
        with self.assertRaises(ValueError): self.store.approve(2,r['id'],1)
        with self.assertRaises(ValueError): self.store.reject(1,r['id'])
        a=self.store.request(3,{'kind':'pontual','subject':1,'slots':[1],'dates':['2026-10-26']})
        self.store.approve(1,a['id'],1)
        with self.assertRaises(ValueError): self.store.reject(2,a['id'])

if __name__=='__main__': unittest.main()
