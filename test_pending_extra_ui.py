import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class PendingExtraUITest(unittest.TestCase):
    def test_extra_visibility_and_expanded_days(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:c.execute("UPDATE subjects SET period='Manhã',weekday=0,slots='[1,2]',schedules=NULL WHERE id=1")
            rid=store.request(3,{'kind':'semanal','subject':1,'weekday':0,'slots':[1]})['id']
            previous, sessions = app.store, app.sessions.copy()
            app.store = store
            class QuietHandler(app.Handler):
                def log_message(self,*args): pass
            server = ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
            thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            runtime = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
            script = r'''
const {chromium}=require(PLAYWRIGHT),assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  await page.locator('#schedule-date').waitFor();
  await page.evaluate(id=>openPendingRequestEditor(id),ID);
  const dialog=page.locator('#pending-request-dialog');
  const extra=dialog.locator('[name=extra]');
  assert.equal(await extra.isVisible(),false,'Aulas extras must not be displayed for weekly requests');
  await dialog.locator('[name=kind]').selectOption('pontual');assert.equal(await extra.isVisible(),true);
  const limited=await dialog.locator('[data-pending-day]').count();assert(limited<7);
  await extra.check();assert.equal(await dialog.locator('[data-pending-day]').count(),7);
  assert.equal(await dialog.locator('[data-pending-day="1"] [data-pending-edit-slot]').count(),await page.evaluate(()=>state.slots.length));
  await extra.uncheck();assert.equal(await dialog.locator('[data-pending-day]').count(),limited);
  console.log('PASS: extra classes expand all weekdays and times only for punctual requests');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+',ID='+str(rid)+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
