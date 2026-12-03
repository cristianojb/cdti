"""Exercise restore and subsequent login in a browser using disposable data only."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer

import test_backup as fixture
import app


class BackupRestoreBrowserTest(unittest.TestCase):
    def test_restore_discards_previous_semester_consultation_state(self):
        runtime = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies'
        node = runtime / 'node/bin/node.exe'
        playwright = runtime / 'node/node_modules/playwright'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = fixture.Store(root / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as connection:
                semester = connection.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                for kind, title, lab in [('semanal', 'Semanal restaurada', 1), ('avulsa', 'Avulsa restaurada', 2)]:
                    connection.execute("INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab,semester_id) VALUES(3,?,?,?,?,'[1]','Aprovada',?,?)", (kind, title, 1 if kind == 'semanal' else None, '["2026-11-23"]', lab, semester))
            backup = root / 'restore.cdti-backup'
            backup.write_bytes(fixture.export_backup(store))
            previous_store = app.store
            previous_sessions = app.sessions.copy()
            app.store = store
            class QuietHandler(app.Handler):
                def log_message(self, *args):
                    pass
            server = ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            script = r'''
const {chromium}=require(PLAYWRIGHT);
const assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try {
  const page=await browser.newPage();
  await page.clock.install({time:new Date('2026-11-23T12:00:00')});
  page.on('dialog',dialog=>dialog.accept());
  await page.goto(BASE);
  async function login(){
   await page.locator('#login').fill('admin');
   await page.locator('#password').fill('admin123');
   await page.locator('#auth button').click();
   await page.locator('#schedule-date').waitFor();
  }
  await login();
  await page.waitForFunction(()=>document.querySelectorAll('.schedule-booking').length===2);
  await page.evaluate(async()=>{
   await api('semesters',{year:2027,semester:1,start:'2027-02-01',end:'2027-06-30',confirmed:true,source_semester_id:state.semester.semester_id});
   state=await api('state');
   labScheduleDate='2027-02-01';
   labScheduleShowReservations=true;
   scheduleFilters.course='old-course-id';
   await changeSection('Backup');
  });
  await page.locator('input[name=backup]').setInputFiles(BACKUP);
  await page.locator('input[name=backup_current]').uncheck();
  await page.locator('#restore-system-form button[type=submit]').click();
  await page.locator('#login').waitFor();
  await login();
  assert.equal(await page.locator('#schedule-date').inputValue(),'2026-11-23','Restored consultation retained the old semester date');
  await page.waitForFunction(()=>document.querySelectorAll('.schedule-booking').length===2);
  const kinds=await page.evaluate(()=>state.requests.map(row=>row.kind));
  assert(kinds.includes('semanal')&&kinds.includes('avulsa'));
  assert.equal(await page.evaluate(()=>labScheduleShowReservations),false);
  assert.equal(await page.evaluate(()=>scheduleFilters.course),undefined);
  console.log('PASS: restore, login, current date, weekly and standalone bookings without manual refresh');
 } finally {await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            configuration = 'const PLAYWRIGHT=' + json.dumps(str(playwright)) + ',BASE=' + json.dumps('http://127.0.0.1:' + str(server.server_port)) + ',BACKUP=' + json.dumps(str(backup)) + ';\n'
            try:
                result = subprocess.run([str(node), '-'], input=configuration + script, text=True, encoding='utf-8', capture_output=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
                app.store = previous_store
                app.sessions.clear()
                app.sessions.update(previous_sessions)


if __name__ == '__main__':
    unittest.main()
