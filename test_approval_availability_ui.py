"""Pending allocation controls exercised against a disposable HTTP server."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class ApprovalAvailabilityBrowserTest(unittest.TestCase):
    def test_weekday_controls_filter_and_special_colors(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                semester = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                c.execute('DELETE FROM labs WHERE id>2')
                details = [{'weekday': 1, 'dates': ['2026-11-24', '2026-12-01'], 'slots': [1]}, {'weekday': 2, 'dates': ['2026-11-25'], 'slots': [2]}]
                pending = c.execute("INSERT INTO requests(owner,kind,title,dates,slots,schedule_details,status,semester_id) VALUES(3,'avulsa','Pedido de teste',?,'[1,2]',?,'Pendente',?)", (json.dumps(['2026-11-24','2026-11-25','2026-12-01']), json.dumps(details), semester)).lastrowid
                for kind, day, slot, lab in [('semanal', '2026-12-01', 1, 1), ('pontual', '2026-11-24', 1, 2), ('semanal', '2026-11-25', 2, 1), ('semanal', '2026-11-25', 2, 2)]:
                    c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,?,'Ocupado',?,?,'Aprovada',?,?)", (kind, json.dumps([day]), json.dumps([slot]), lab, semester))
            previous = app.store
            sessions = app.sessions.copy()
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
  const page=await browser.newPage();await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  await page.locator('[data-menu="Reservas"]').click();
  const tuesday=page.locator('#lab'+ID+'-day1'),wednesday=page.locator('#lab'+ID+'-day2');
  await tuesday.waitFor();assert(await wednesday.isVisible());
  assert.equal(await page.locator('#day-labs'+ID+' option[value="1"]').count(),2);
  const shared=page.locator('[data-free-labs="'+ID+'"]'),individual=page.locator('[data-individual-labs="'+ID+'"]');
  await shared.check();
  assert.equal(await tuesday.locator('option[value="2"]').count(),0,'A lab occupied on Wednesday cannot appear in shared mode on Tuesday');
  assert(await tuesday.locator('..').getByText('Não tem laboratório livre para todos os dias e tempos do pedido',{exact:true}).last().isVisible());
  await individual.check();assert.equal(await shared.isChecked(),false);
  assert.equal(await tuesday.locator('option[value="1"]').count(),0);
  assert.equal(await tuesday.locator('option[value="2"][data-special-lab]').count(),1);
  await tuesday.selectOption('2');assert.equal(await tuesday.evaluate(el=>getComputedStyle(el).color),'rgb(180, 83, 9)');
  assert(await wednesday.locator('..').getByText('Não tem laboratório livre para esse dia',{exact:true}).last().isVisible());
  await individual.uncheck();
  assert.equal(await tuesday.inputValue(),'2');assert.equal(await wednesday.locator('option[value="1"]').count(),1);
  await tuesday.selectOption('none');await wednesday.selectOption('none');
  const payload=await page.evaluate(id=>approvalPayload(id),ID);assert.equal(payload.allocations.length,2);assert(payload.allocations.every(day=>day.lab===null));
  await page.evaluate(id=>openReservationChange(id,{approval:approvalPayload(id),editExceptions:true}),ID);
  const exceptionDialog=page.locator('#change-reservation-dialog');
  await exceptionDialog.locator('#reservation-exception-available-labs').check();
  await exceptionDialog.locator('[data-exception-date][value="2026-11-24"]').check();
  await exceptionDialog.locator('[data-exception-date][value="2026-12-01"]').check();
  assert.equal(await exceptionDialog.locator('#reservation-exception-lab option[value="1"]').count(),0);
  assert.equal(await exceptionDialog.locator('#reservation-exception-lab option[value="2"][data-special-lab]').count(),1);
  await exceptionDialog.locator('[data-close]').first().click();
  await page.locator('[data-approve="'+ID+'"]').click();
  await page.waitForFunction(id=>state.requests.find(row=>row.id===id)?.status==='Aprovada',ID);
  console.log('PASS: weekday selectors, availability toggle, orange special lab, no-free message and approval');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config = 'const PLAYWRIGHT=' + json.dumps(str(runtime / 'node_modules/playwright')) + ',BASE=' + json.dumps('http://127.0.0.1:' + str(server.server_port)) + ',ID=' + str(pending) + ';\n'
            try:
                result = subprocess.run([str(runtime / 'bin/node.exe'), '-'], input=config + script, text=True, encoding='utf-8', capture_output=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store = previous
                app.sessions.clear();app.sessions.update(sessions)


if __name__ == '__main__': unittest.main()
