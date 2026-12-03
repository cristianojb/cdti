import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class CoordinatorWithdrawalUITest(unittest.TestCase):
    def test_subject_edit_requests_withdrawal_without_freeing_lab(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                c.execute("UPDATE courses SET period='Manhã',periods='[\"Manhã\"]' WHERE id=1")
                c.execute("UPDATE subjects SET period='Manhã',semester='1',weekday=0,slots='[1,2]',schedules='[{\"weekday\":0,\"slots\":[1,2]}]' WHERE id=1")
                rid=c.execute("INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab,semester_id) VALUES(3,'semanal','Disciplina teste',1,'[\"2026-11-23\"]','[1,2]','Aprovada',1,?)",(semester,)).lastrowid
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
  const page=await browser.newPage();page.setDefaultTimeout(8000);await page.goto(BASE);
  page.on('dialog',dialog=>dialog.accept());
  await page.locator('#login').fill('coordenador');await page.locator('#password').fill('coord123');await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor();
  await page.locator('[data-menu="Coordenador"]').click();await page.locator('[data-tab="Disciplinas"]').click();await page.waitForFunction(()=>document.querySelector('#content h2')?.textContent==='Disciplinas');await page.locator('[data-action="edit"][data-id="1"]').click();
  const dialog=page.locator('#admin-dialog');await dialog.locator('[name=weekday_0]').selectOption('1');await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});
  await page.waitForFunction(id=>state.coordinated_requests?.find(r=>r.id===id)?.cancellation_status==='Pendente',ID);
  const row=await page.evaluate(id=>state.coordinated_requests.find(r=>r.id===id),ID);assert.equal(row.status,'Aprovada');assert.equal(row.cancellation_status,'Pendente');
  assert((await page.locator('#toast').textContent()).includes('horários da disciplina foram mantidos'));
  await page.locator('[data-action="view"][data-id="1"]').click();assert((await page.locator('#admin-dialog').textContent()).includes('Segunda-feira'));await page.locator('#admin-dialog .close-dialog').first().click();
  await page.locator('#logout').click();await page.locator('#login').fill('tecnico');await page.locator('#password').fill('tec123');await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor();
  await page.locator('[data-menu="Reservas"]').click();await page.locator('[data-tab="Solicitações de retirada"]').click();await page.locator('[data-cancellation="accept"][data-reservation="'+ID+'"]').click();await page.locator('dialog [data-submit]').click();await page.waitForFunction(id=>state.requests.find(r=>r.id===id)?.status==='Reserva desfeita',ID);
  console.log('PASS: coordinator creates withdrawal request only; subject and reservation preserved until technician accepts');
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
