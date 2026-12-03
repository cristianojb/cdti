import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class EditReservationAvailabilityTest(unittest.TestCase):
    def test_filters_follow_edited_slots_and_selected_exception_dates(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                semester = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                rid = c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,'semanal','Editar','[\"2026-11-25\",\"2026-12-02\"]','[1]','Aprovada',1,?)", (semester,)).lastrowid
                for kind, lab in [('semanal',2),('avulsa',3)]:
                    c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,?,'Ocupado','[\"2026-11-25\"]','[1]','Aprovada',?,?)", (kind,lab,semester))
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
  await page.locator('[data-menu="Reservas"]').click();await page.locator('[data-change-reservation="'+ID+'"]').click();
  const dialog=page.locator('#change-reservation-dialog'),main=dialog.locator('#labedit-'+ID),filter=dialog.locator('#reservation-available-labs');
  await filter.check();assert.equal(await main.locator('option[value="2"]').count(),0);
  assert.equal(await main.locator('option[value="1"]').count(),1,'Own reservation does not block its current laboratory');
  assert.equal(await main.locator('option[value="3"][data-special-lab]').count(),1);
  await dialog.locator('[data-change-slot][value="1"]').uncheck();await dialog.locator('[data-change-slot][value="2"]').check();
  assert.equal(await main.locator('option[value="2"]').count(),1,'Filter follows new times');
  await dialog.locator('[data-change-slot][value="2"]').uncheck();await dialog.locator('[data-change-slot][value="1"]').check();
  await dialog.locator('[data-change-weekday]').selectOption('3');
  assert.equal(await main.locator('option[value="2"]').count(),1,'Weekday changes recalculate the semester dates');
  await dialog.locator('[data-change-weekday]').selectOption('2');
  assert.equal(await main.locator('option[value="2"]').count(),0);
  await dialog.locator('#reservation-exceptions-toggle').check();
  const exception=dialog.locator('#reservation-exception-lab'),exceptionFilter=dialog.locator('#reservation-exception-available-labs');
  await exceptionFilter.check();
  await dialog.locator('[data-exception-date][value="2026-11-25"]').check();
  assert.equal(await exception.locator('option[value="2"]').count(),0);
  assert.equal(await exception.locator('option[value="3"][data-special-lab]').count(),1);
  await dialog.locator('#reservation-keep-original').check();
  assert.equal(await exception.locator('option[value="1"]').count(),0,'Already retained original cannot be added twice');
  await dialog.locator('[data-exception-date][value="2026-11-25"]').uncheck();await dialog.locator('[data-exception-date][value="2026-12-02"]').check();
  assert.equal(await exception.locator('option[value="2"]').count(),1,'Exception availability uses only selected dates');
  await dialog.locator('[data-exception-date][value="2026-11-25"]').check();
  assert.equal(await exception.locator('option[value="2"]').count(),0,'Every selected date must be available');
  await exceptionFilter.uncheck();assert.equal(await exception.locator('option[value="2"]').count(),1);
  await filter.uncheck();assert.equal(await main.locator('option[value="2"]').count(),1);
  console.log('PASS: editing and exception availability, changed times, selected dates, own allocations and special conflicts');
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
