import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class AdministrativeVaultUITest(unittest.TestCase):
    def test_users_and_shared_vault_reauthentication(self):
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
  const page=await browser.newPage();await page.context().grantPermissions(['clipboard-read','clipboard-write']);await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();

  page.on('dialog',dialog=>dialog.accept());
  await page.locator('#schedule-date').waitFor();
  assert.equal(await page.locator('[data-menu="Usuários"]').textContent(),'♙ &nbsp; Administrativo'.replace('&nbsp;',' '));
  await page.locator('[data-menu="Usuários"]').click();await page.locator('#create-new-user').waitFor();
  assert.equal(await page.locator('[data-tab="Criar usuário"]').count(),0);
  await page.locator('#create-new-user').click();await page.locator('#create-user-form').waitFor();
  await page.locator('#create-user-form [name=name]').fill('Funcionário Teste');await page.locator('#create-user-form [name=login]').fill('funcionarioteste');await page.locator('#create-user-form [name=role]').selectOption('funcionario');
  await page.locator('#create-user-form [type=submit]').click();await page.locator('#create-new-user').waitFor();
  assert((await page.locator('#content').textContent()).includes('Funcionário Teste'));
  await page.locator('[data-tab="Cofres de senhas"]').click();await page.locator('#create-vault').click();
  let dialog=page.locator('#vault-dialog');await dialog.locator('[name=name]').fill('Cofre de teste');await dialog.locator('[name=username]').fill('usuario.cofre');await dialog.locator('[name=notes]').fill('Observação do cofre');await dialog.locator('[name=password]').fill('segredo-vault-987');await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});
  assert(!(await page.locator('#content').textContent()).includes('segredo-vault-987'));
  async function open(action,auth){await page.locator('[data-vault-action="'+action+'"]').click();dialog=page.locator('#vault-dialog');assert.equal(await dialog.locator('[name=current_password]').inputValue(),'');await dialog.locator('[name=current_password]').fill(auth);await dialog.locator('[type=submit]').click()}
  await open('view','errada');await dialog.locator('[data-vault-error]').filter({hasText:'incorreta'}).waitFor();assert.equal(await dialog.locator('[name=password]').count(),0);
  await dialog.locator('[name=current_password]').fill('admin123');await dialog.locator('[type=submit]').click();await dialog.locator('[name=password]').waitFor();assert.equal(await dialog.locator('[name=password]').inputValue(),'segredo-vault-987');assert.equal(await dialog.locator('[name=notes]').inputValue(),'Observação do cofre');
  await dialog.locator('[data-copy-vault="username"]').click();assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'usuario.cofre');
  await dialog.locator('[data-copy-vault="password"]').click();assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),'segredo-vault-987');assert.equal(await dialog.locator('[name=password]').getAttribute('type'),'password');
  await page.evaluate(()=>{window.originalClipboard=navigator.clipboard;Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true})});
  await dialog.locator('[data-copy-vault="username"]').click();assert.equal(await page.evaluate(()=>window.originalClipboard.readText()),'usuario.cofre');
  await dialog.locator('[data-copy-vault="password"]').click();assert.equal(await page.evaluate(()=>window.originalClipboard.readText()),'segredo-vault-987');assert.equal(await page.locator('.vault-copy-buffer').count(),0);
  await page.evaluate(()=>{Object.defineProperty(navigator,'clipboard',{value:window.originalClipboard,configurable:true});delete window.originalClipboard});

  await dialog.locator('[data-close]').first().click();await dialog.waitFor({state:'detached'});
  await open('edit','admin123');await dialog.locator('[name=password]').fill('senha-alterada-123');await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});
  await page.locator('#logout').click();await page.locator('#login').fill('tecnico');await page.locator('#password').fill('tec123');await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor();
  await page.locator('[data-menu="Usuários"]').click();await page.locator('[data-tab="Cofres de senhas"]').click();await page.locator('[data-vault-action="view"]').waitFor();
  await open('view','tec123');await dialog.locator('[name=password]').waitFor();assert.equal(await dialog.locator('[name=password]').inputValue(),'senha-alterada-123');await dialog.locator('[data-close]').first().click();await dialog.waitFor({state:'detached'});
  await open('delete','tec123');await dialog.waitFor({state:'detached'});await page.waitForFunction(()=>document.querySelector('#content').textContent.includes('Nenhum cofre cadastrado'));
  console.log('PASS: administrative user creation, shared vault, authentication on every opening, edit/delete and no plaintext in list');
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
