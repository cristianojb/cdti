import unittest, tempfile
from pathlib import Path
from test_support import Store

class ReservationsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name)/'test.db')
        self.store.setup('admin123')
    def tearDown(self): self.tmp.cleanup()
    def test_request_is_pending_until_technical_allocation(self):
        r = self.store.request(3, {'kind':'pontual','subject':1,'dates':['2026-10-26'],'slots':[1]})
        self.assertEqual(r['status'], 'Pendente')
        self.assertIsNone(r['lab'])
        self.store.approve(2,r['id'],1)
        self.assertEqual(self.store.requests(3)[0]['status'],'Aprovada')
    def test_invalid_schedule_and_unauthorized_approval(self):
        with self.assertRaises(ValueError): self.store.request(3,{'kind':'pontual','subject':1,'dates':['2026-10-27'],'slots':[1]})
        with self.assertRaises(ValueError): self.store.request(3,{'kind':'avulsa','title':'Evento','dates':['2027-01-01'],'slots':[1]})
        r=self.store.request(3,{'kind':'avulsa','title':'Evento','dates':['2026-10-26'],'slots':[1]})
        with self.assertRaises(PermissionError): self.store.approve(3,r['id'],1)
    def test_conflict_and_persistence(self):
        payload={'kind':'semanal','subject':1,'slots':[1]}
        a=self.store.request(3,payload); b=self.store.request(3,payload)
        self.store.approve(2,a['id'],1)
        with self.assertRaises(ValueError): self.store.approve(2,b['id'],1)
        self.assertEqual(len(Store(self.store.path).requests(3)),2)
    def test_password(self):
        with self.assertRaises(ValueError): self.store.setup('abcdef')
        self.assertEqual(self.store.login('professor','prof123')['id'],3)
        with self.assertRaises(ValueError): self.store.login('professor','errada')

if __name__=='__main__': unittest.main()
