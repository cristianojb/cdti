import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class MultipleExceptionLabsBrowserTest(unittest.TestCase):
    def test_keep_original_repeated_date_and_duplicate_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                semester = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                rid = c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,'semanal','Aula semanal','[\"2026-11-25\",\"2026-12-02\"]','[1]','Aprovada',1,?)", (semester,)).lastrowid
            previous, sessions = app.store, app.sessions.copy()
            app.store = store
            class QuietHandler(app.Handler):
                def log_message(self, *args): pass
            server = ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            runtime = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
            script = r'''
const {chromium}=require(PLAYWRIGHT),assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();await page.clock.install({time:new Date('2026-11-25T12:00:00')});
  page.on('dialog',dialog=>dialog.accept());await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  await page.locator('[data-menu="Reservas"]').click();await page.locator('[data-change-reservation="'+ID+'"]').click();
  const dialog=page.locator('#change-reservation-dialog');
  await dialog.locator('#reservation-exceptions-toggle').check();
  const keep=dialog.locator('#reservation-keep-original');assert(await keep.isVisible());
  assert(await keep.evaluate(element=>!!element.closest('label').previousElementSibling.querySelector('[data-exception-date]')),'Keep original option must be beneath the date list');
  async function add(lab,keepOriginal=false){
   await dialog.locator('[data-exception-date][value="2026-11-25"]').check();
   await dialog.locator('#reservation-exception-lab').selectOption(String(lab));
   await keep.setChecked(keepOriginal);await dialog.locator('#add-reservation-exception').click();
  }
  await add(2,true);await add(3);
  assert.equal(await dialog.locator('.reservation-exception-group').count(),2);
  await add(2);assert.equal(await dialog.locator('.reservation-exception-group').count(),2);
  assert((await dialog.locator('.reservation-change-error').textContent()).includes('mesmo laboratório'));
  await dialog.locator('[data-exception-date]:checked').uncheck();await dialog.locator('#reservation-exception-lab').selectOption('');
  await page.route('**/api/status',route=>route.fulfill({json:{installed:true}}));
  await dialog.locator('button[type=submit]').click();
  await page.waitForFunction(()=>document.querySelector('.reservation-change-error')?.textContent.includes('Reinicie o computador'));
  assert.equal(await page.evaluate(id=>state.requests.find(row=>row.id===id).lab_exceptions.length,ID),0,'An older server must not silently discard the keep-original flag');
  await page.unroute('**/api/status');
  await dialog.locator('button[type=submit]').click();await dialog.waitFor({state:'detached'});
  const labs=await page.evaluate(async()=>{const data=await api('lab-schedule?date=2026-11-25');return data.reservations.map(row=>row.lab)});
  assert.deepEqual(labs.sort(),[1,2,3]);
  await page.locator('[data-change-reservation="'+ID+'"]').click();
  assert.equal(await page.locator('.reservation-exception-group').count(),2,'Saved groups survive reopening');
  assert((await page.locator('#reservation-exception-groups').textContent()).includes('Mantém laboratório original'));
  await page.locator('#change-reservation-dialog [data-close]').first().click();
  await page.locator('[data-menu="Laboratórios"]').click();
  await page.waitForFunction(()=>document.querySelectorAll('.schedule-booking').length===3);
  assert.equal(await page.locator('.schedule-booking-orange').count(),2);
  console.log('PASS: keep original, same date in different labs, duplicate rejection, persistence and consultation colors');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config = 'const PLAYWRIGHT=' + json.dumps(str(runtime / 'node_modules/playwright')) + ',BASE=' + json.dumps('http://127.0.0.1:' + str(server.server_port)) + ',ID=' + str(rid) + ';\n'
            try:
                result = subprocess.run([str(runtime / 'bin/node.exe'), '-'], input=config + script, text=True, encoding='utf-8', capture_output=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store = previous
                app.sessions.clear();app.sessions.update(sessions)


if __name__ == '__main__': unittest.main()
