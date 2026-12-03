import unittest,tempfile
from pathlib import Path
from test_support import Store
from lab_classification import import_labs
class LabClassificationTest(unittest.TestCase):
 def test_classification_preserves_existing_and_is_idempotent(self):
  with tempfile.TemporaryDirectory() as tmp:
   s=Store(Path(tmp)/'db');s.setup('admin123')
   with s.db() as c:
    before=[tuple(r) for r in c.execute('SELECT id,name,capacity FROM labs')]
    import_labs(c);import_labs(c)
    rows=[dict(r) for r in c.execute('SELECT * FROM labs WHERE id>3')]
    self.assertEqual(len(rows),21)
    self.assertEqual(sum(r['category']=='Sala ambiente' for r in rows),11)
    self.assertEqual(sum(r['category']=='Laboratório geral' for r in rows),8)
    self.assertEqual({r['name'] for r in rows if r['category']=='Laboratório simples'},{'Laboratório 303','Laboratório 404'})
    self.assertTrue(all(r['capacity']==30 for r in rows))
    self.assertEqual([(r[0],r[1],30) for r in before],[tuple(r) for r in c.execute('SELECT id,name,capacity FROM labs WHERE id<=3')])
if __name__=='__main__':unittest.main()
