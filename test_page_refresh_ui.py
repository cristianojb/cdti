import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class PageRefreshUITest(unittest.TestCase):
    def test_refresh_restores_navigation_without_restoring_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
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
  await page.locator('[data-menu="Usuários"]').click();await page.locator('[data-tab="Cofres de senhas"]').click();await page.locator('#create-vault').waitFor();
  await page.reload();await page.locator('#create-vault').waitFor({timeout:5000});assert.equal(await page.locator('[data-tab="Cofres de senhas"]').getAttribute('class'),'active');
  await page.locator('[data-menu="Cursos"]').click();await page.locator('[data-tab="Disciplinas"]').click();await page.locator('#content .table').waitFor();
  await page.reload();await page.locator('#content .table').waitFor();assert.equal(await page.locator('[data-tab="Disciplinas"]').getAttribute('class'),'active');
  await page.locator('[data-menu="Laboratórios"]').click();await page.locator('#schedule-date').fill('2026-11-24');await page.locator('#schedule-date').dispatchEvent('change');await page.waitForFunction(()=>document.querySelector('#schedule-date')?.value==='2026-11-24');
  await page.locator('[data-consult-space="classrooms"]').click();await page.waitForFunction(()=>document.querySelector('[data-consult-space="classrooms"]')?.getAttribute('aria-pressed')==='true');
  await page.locator('[data-schedule-period="night"]').click();await page.waitForFunction(()=>document.querySelector('[data-schedule-period="night"]')?.getAttribute('aria-pressed')==='true');
  await page.reload();await page.locator('#schedule-date').waitFor();assert.equal(await page.locator('#schedule-date').inputValue(),'2026-11-24');assert.equal(await page.locator('[data-consult-space="classrooms"]').getAttribute('aria-pressed'),'true');assert.equal(await page.locator('[data-schedule-period="night"]').getAttribute('aria-pressed'),'true');
  await page.locator('[data-menu="Usuários"]').click();await page.locator('[data-tab="Cofres de senhas"]').click();await page.locator('#create-vault').click();const dialog=page.locator('#vault-dialog');await dialog.locator('[name=name]').fill('Nao salvar');await dialog.locator('[name=password]').fill('senha-nao-persistida');
  await page.reload();await page.locator('#create-vault').waitFor();assert.equal(await page.locator('#vault-dialog').count(),0);assert(!(await page.evaluate(()=>JSON.stringify(sessionStorage))).includes('senha-nao-persistida'));
  await page.locator('#logout').click();await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor();
  assert.equal(await page.locator('[data-tab="Consultar geral"]').getAttribute('class'),'active');
  console.log('PASS: reload retains menu, tab, consult date/period/type; no secrets saved; fresh login keeps default');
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
