import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class TabAuthApiTest(unittest.TestCase):
 def setUp(self):
  self.directory=tempfile.TemporaryDirectory()
  self.store=fixture.Store(Path(self.directory.name)/'test.db');self.store.setup('admin123')
  self.previous=app.store;self.previous_sessions=app.sessions.copy();app.store=self.store;app.sessions.clear()
  class Quiet(app.Handler):
   def log_message(self,*args):pass
  self.server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
  self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join()
  app.store=self.previous;app.sessions.clear();app.sessions.update(self.previous_sessions);self.directory.cleanup()
 def call(self,path,data=None,headers=None):
  client=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
  try:
   client.request('POST' if data is not None else 'GET','/api/'+path,body=json.dumps(data) if data is not None else None,headers={'Content-Type':'application/json',**(headers or {})})
   response=client.getresponse();raw=response.read()
   return response.status,json.loads(raw) if response.headers.get_content_type()=='application/json' else raw,dict(response.getheaders())
  finally:client.close()
 def login(self,login,password,tab):
  status,result,headers=self.call('login',dict(login=login,password=password),{'X-CDTI-Tab':tab})
  self.assertEqual(status,200,result);self.assertIn('session_token',result)
  self.assertNotIn('session='+result['session_token'],headers.get('Set-Cookie',''))
  return {'Authorization':'Bearer '+result['session_token'],'X-CDTI-Tab':tab}
 def test_independent_users_and_no_cookie_or_query_bypass(self):
  first=self.login('professor','prof123','a'*32);second=self.login('coordenador','coord123','b'*32)
  self.assertEqual(self.call('state',headers=first)[1]['user']['id'],3)
  self.assertEqual(self.call('state',headers=second)[1]['user']['id'],4)
  for path in ['state','backup','lab-schedule?date=2026-11-23']:
   self.assertEqual(self.call(path)[0],401)
   self.assertEqual(self.call(path,headers={'Cookie':'session='+first['Authorization'][7:]})[0],401)
  self.assertEqual(self.call('state?session_token='+first['Authorization'][7:])[0],401)
  self.assertEqual(self.call('state',headers={'Authorization':first['Authorization']})[0],401)
  self.assertEqual(self.call('state',headers={**first,'X-CDTI-Tab':'c'*32})[0],401)
 def test_logout_revokes_only_current_session_even_for_same_user(self):
  first=self.login('professor','prof123','a'*32);second=self.login('professor','prof123','b'*32)
  self.assertEqual(self.call('logout',{},first)[0],200)
  self.assertEqual(self.call('state',headers=first)[0],401)
  self.assertEqual(self.call('state',headers=second)[1]['user']['id'],3)
 def test_login_requires_tab_and_legacy_cookie_is_rejected(self):
  self.assertEqual(self.call('login',dict(login='professor',password='prof123'))[0],400)
  app.sessions['old-cookie']=3
  self.assertEqual(self.call('state',headers={'Cookie':'session=old-cookie'})[0],401)
  self.assertEqual(self.call('state',headers={'Authorization':'Bearer old-cookie','X-CDTI-Tab':'a'*32})[0],401)
 def test_password_change_keeps_current_tab_but_revokes_other_sessions(self):
  first=self.login('professor','prof123','a'*32);second=self.login('professor','prof123','b'*32)
  status,result,_=self.call('change-password',dict(current_password='prof123',new_password='nova123',confirmation='nova123',confirmed=True),first)
  self.assertEqual(status,200,result)
  self.assertEqual(self.call('state',headers=first)[0],200)
  self.assertEqual(self.call('state',headers=second)[0],401)
 def test_downloads_and_restore_use_tab_credentials(self):
  import base64
  admin=self.login('admin','admin123','a'*32)
  professor=self.login('professor','prof123','b'*32)
  status,backup,_=self.call('backup',headers=admin)
  self.assertEqual(status,200);self.assertTrue(backup.startswith(b'SQLite format 3'))
  status,workbook,_=self.call('export-lab-schedule',headers=admin)
  self.assertEqual(status,200);self.assertTrue(workbook.startswith(b'PK'))
  self.assertEqual(self.call('restore',dict(file=base64.b64encode(backup).decode(),confirmed=True,backup_current=False),admin)[0],200)
  self.assertEqual(self.call('state',headers=admin)[0],401)
  self.assertEqual(self.call('state',headers=professor)[0],401)
  replacement=self.login('admin','admin123','c'*32)
  self.assertEqual(self.call('state',headers=replacement)[0],200)

if __name__=='__main__':unittest.main()
