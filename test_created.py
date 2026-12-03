import unittest, tempfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
from test_support import Store

class CreatedTest(unittest.TestCase):
    def test_creation_persists_and_decisions_do_not_change_it(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(Path(folder)/'created.db');store.setup('admin123')
            before=datetime.now(timezone.utc)-timedelta(seconds=1)
            originals={}
            for kind in ['semanal','pontual','avulsa']:
                r=store.request(3,{'kind':kind,'subject':1,'title':'Oficina','slots':[1],'dates':['2026-10-26']})
                created=datetime.strptime(r['created'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
                self.assertLessEqual(before,created)
                self.assertLessEqual(created,datetime.now(timezone.utc))
                originals[r['id']]=r['created']
            store.approve(2,1,1);store.reject(2,2)
            persisted=Store(store.path).requests(3)
            self.assertEqual({r['id']:r['created'] for r in persisted},originals)

if __name__=='__main__':unittest.main()
