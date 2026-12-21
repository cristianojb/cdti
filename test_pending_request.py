import unittest,json
import test_backup
from pending_request_ops import edit_pending_request

class PendingRequestTest(unittest.TestCase):
    setUp=test_backup.BackupTest.setUp
    tearDown=test_backup.BackupTest.tearDown
    def test_staff_edit_preserves_identity_and_pending_state(self):
        original=self.store.request(3,{'kind':'avulsa','title':'Original','dates':['2026-08-03'],'slots':[1]})
        for uid in [1,2]:
            edit_pending_request(self.store,uid,{'id':original['id'],'confirmed':True,'kind':'avulsa','title':'Editada','dates':['2026-08-04'],'slots':[2]})
            row=next(r for r in self.store.requests(1) if r['id']==original['id'])
            for key in ['id','display_id','owner','requested_by','request_origin','semester_id','status','created']:self.assertEqual(row[key],original[key])
            self.assertEqual(row['title'],'Editada');self.assertEqual(row['slots'],[2]);self.assertEqual(row['dates'],['2026-08-04'])
    def test_weekly_two_days_and_validation_rollback(self):
        with self.store.db() as c:c.execute("UPDATE subjects SET period='Manhã',schedules=? WHERE id=1",(json.dumps([{'weekday':0,'slots':[1,2]},{'weekday':2,'slots':[3,4]}]),))
        original=self.store.request(3,{'kind':'avulsa','title':'Original','dates':['2026-08-03'],'slots':[1]})
        payload={'id':original['id'],'confirmed':True,'kind':'semanal','subject':1,'schedules':[{'weekday':0,'slots':[1]},{'weekday':2,'slots':[3]}]}
        edit_pending_request(self.store,1,payload)
        row=next(r for r in self.store.requests(1) if r['id']==original['id']);self.assertEqual(len(row['schedule_details']),2)
        with self.assertRaises(ValueError):edit_pending_request(self.store,2,{**payload,'schedules':[{'weekday':0,'slots':[1]},{'weekday':2,'slots':[11]}]})
        self.assertEqual(row,next(r for r in self.store.requests(1) if r['id']==original['id']))
    def test_permissions_confirmation_and_approved_state(self):
        row=self.store.request(3,{'kind':'avulsa','title':'Original','dates':['2026-08-03'],'slots':[1]})
        payload={'id':row['id'],'confirmed':True,'kind':'avulsa','title':'Editada','dates':['2026-08-03'],'slots':[1]}
        for uid in [3,4]:
            with self.assertRaises(PermissionError):edit_pending_request(self.store,uid,payload)
        with self.assertRaises(ValueError):edit_pending_request(self.store,1,{**payload,'confirmed':False})
        self.store.approve(2,row['id'],3)
        with self.assertRaises(ValueError):edit_pending_request(self.store,1,payload)

    def test_http_route_permissions_and_same_pending_request(self):
        import app,threading
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        old_store,old_sessions=app.store,app.sessions
        from tab_sessions import TabSession
        app.store=self.store;app.sessions={role:TabSession(uid,'t'*32) for role,uid in [('admin',1),('tecnico',2),('professor',3)]}
        with self.store.db() as c:c.execute('UPDATE users SET must_change_password=0 WHERE id=2')
        server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        original=self.store.request(3,{'kind':'avulsa','title':'Original','dates':['2026-08-03'],'slots':[1]})
        before=len(self.store.requests(1));payload={'id':original['id'],'confirmed':True,'kind':'avulsa','title':'Editada via HTTP','dates':['2026-08-04'],'slots':[2]}
        def post(role):return urlopen(Request('http://127.0.0.1:'+str(server.server_port)+'/api/edit-request',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+role,'X-CDTI-Tab':'t'*32,'Content-Type':'application/json'}))
        try:
            with self.assertRaises(HTTPError) as denied:post('professor')
            self.assertEqual(denied.exception.code,403)
            for role in ['admin','tecnico']:
                with post(role) as response:self.assertTrue(json.load(response)['ok'])
            self.assertEqual(len(self.store.requests(1)),before)
            changed=next(r for r in self.store.requests(1) if r['id']==original['id'])
            self.assertEqual(changed['status'],'Pendente');self.assertEqual(changed['title'],'Editada via HTTP')
        finally:server.shutdown();server.server_close();worker.join();app.store=old_store;app.sessions=old_sessions

if __name__=='__main__':unittest.main()
