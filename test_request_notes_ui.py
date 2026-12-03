import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class RequestNotesUITest(unittest.TestCase):
    def test_optional_single_field_and_disclosure_across_request_flows(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:c.execute("UPDATE subjects SET period='Manhã',semester='1',weekday=0,slots='[1,2]',schedules=NULL WHERE id=1")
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
  page.setDefaultTimeout(8000);page.on('dialog',dialog=>dialog.accept());
  async function login(user,password){await page.locator('#login').fill(user);await page.locator('#password').fill(password);await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor()}
  await login('professor','prof123');await page.locator('[data-menu="Reservas"]').click();await page.getByRole('button',{name:'Pedir reserva de atividade avulsa',exact:true}).click();
  const text='Python e VS Code\nPrecisa de internet. <img src=x onerror=alert(1)>';
  assert.equal(await page.locator('#request [name=programs_notes]').count(),1);assert.equal(await page.locator('#request [name=programs_notes]').getAttribute('required'),null);
  await page.locator('#title').fill('Atividade com observações');await page.locator('#request [name=programs_notes]').fill(text);await page.locator('#request .slot input[value="1"]').check();await page.locator('#date').fill('2026-11-23');await page.locator('#addDate').click();await page.locator('#request [type=submit]').click();
  await page.waitForFunction(()=>state.requests.some(r=>r.title==='Atividade com observações'));
  const rid=await page.evaluate(()=>state.requests.find(r=>r.title==='Atividade com observações').id);
  let disclosure=page.locator('.request-programs-notes');await disclosure.waitFor();assert.equal(await disclosure.getAttribute('open'),null);await disclosure.locator('summary').click();assert.equal(await disclosure.locator('p').textContent(),text);assert.equal(await disclosure.locator('img').count(),0);
  await page.locator('#logout').click();await login('tecnico','tec123');await page.locator('[data-menu="Reservas"]').click();await page.locator('[data-edit-pending="'+rid+'"]').click();let editor=page.locator('#pending-request-dialog');await editor.locator('[name=programs_notes]').waitFor();assert.equal(await editor.locator('[name=programs_notes]').inputValue(),text);await editor.locator('[name=programs_notes]').fill('LibreOffice');await editor.locator('[type=submit]').click();await editor.waitFor({state:'detached'});await page.waitForFunction(id=>state.requests.find(r=>r.id===id)?.programs_notes==='LibreOffice',rid);
  await page.locator('#lab'+rid+'-day0').selectOption('1');await page.locator('[data-approve="'+rid+'"]').click();await page.waitForFunction(id=>state.requests.find(r=>r.id===id)?.status==='Aprovada',rid);
  await page.locator('[data-change-reservation="'+rid+'"]').click();editor=page.locator('#change-reservation-dialog');await editor.locator('[name=programs_notes]').waitFor();assert.equal(await editor.locator('[name=programs_notes]').inputValue(),'LibreOffice');await editor.locator('[name=programs_notes]').fill('Python atualizado');await editor.locator('[type=submit]').click();await editor.waitFor({state:'detached'});await page.waitForFunction(id=>state.requests.find(r=>r.id===id)?.programs_notes==='Python atualizado',rid);
  await page.locator('[data-change-reservation="'+rid+'"]').click();editor=page.locator('#change-reservation-dialog');await editor.locator('[name=programs_notes]').fill('');await editor.locator('[type=submit]').click();await editor.waitFor({state:'detached'});await page.waitForFunction(id=>state.requests.find(r=>r.id===id)?.programs_notes==='',rid);assert.equal(await page.locator('.request-programs-notes').count(),0);
  await page.locator('#logout').click();await login('professor','prof123');await page.locator('[data-menu="Cursos"]').click();await page.locator('[data-subject-request="1"]').click();await page.locator('#request [name=programs_notes]').fill('Java para a disciplina');
  await page.locator('[data-multi-kind="pontual"]').click();assert.equal(await page.locator('#request [name=programs_notes]').inputValue(),'Java para a disciplina');await page.locator('#extra-classes').check();assert.equal(await page.locator('#request [name=programs_notes]').inputValue(),'Java para a disciplina');
  await page.locator('[data-multi-kind="semanal"]').click();await page.locator('[data-day-slot="0"][value="1"]').check();await page.locator('#request [type=submit]').click();await page.waitForFunction(()=>state.requests.some(r=>r.kind==='semanal'&&r.programs_notes==='Java para a disciplina'));
  console.log('PASS: one optional field, escaped collapsible display, pending/approved edits, blank clearing, weekly draft preserved');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
