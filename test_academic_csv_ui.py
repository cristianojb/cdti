import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class AcademicCsvUITest(unittest.TestCase):
    def test_batch_forms_blocked_records_and_completion(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:c.execute('UPDATE courses SET periods=? WHERE id=1',('["Manhã"]',))
            previous, sessions = app.store, app.sessions.copy()
            app.store = store
            class QuietHandler(app.Handler):
                def log_message(self,*args): pass
            server = ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
            thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            runtime = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
            script = r"""
const {chromium}=require(PLAYWRIGHT),assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage(),errors=[],dialogs=[];page.on('pageerror',e=>errors.push(e.message));
  page.on('dialog',async d=>{dialogs.push(d.message());await d.accept()});await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  page.setDefaultTimeout(10000);await page.locator('#schedule-date').waitFor();
  await page.locator('[data-menu="Cursos"]').click();await page.locator('[data-action="add-subject"][data-id="1"]').click();
  let dialog=page.locator('#new-subject-dialog');await dialog.waitFor();assert.equal(await dialog.locator('[name=mode]').count(),0);
  assert.deepEqual(await dialog.locator('.modal-actions button').allTextContents(),['Cancelar','Criar em lote','Criar disciplina']);
  await dialog.locator('[data-batch-subjects]').click();dialog=page.locator('#batch-academic-dialog');await dialog.waitFor();
  const [download]=await Promise.all([page.waitForEvent('download'),dialog.locator('[data-template]').click()]);
  assert.equal((await require('fs/promises').readFile(await download.path(),'utf8')).replace(/^\uFEFF/,'').trim(),'Nome;Abreviação;Semestre/Ano;Período');
  await dialog.locator('[data-file]').setInputFiles({name:'disciplinas.csv',mimeType:'text/csv',buffer:Buffer.from('Nome;Abreviação;Semestre/Ano;Período\nNova Disciplina;Nova Disciplina;1;Manhã')});
  await dialog.locator('[data-validate]').click();await dialog.locator('[data-create]').waitFor();await dialog.locator('[data-create]').click();await dialog.waitFor({state:'detached'});
  await page.waitForFunction(()=>state.subjects.some(s=>s.name==='Nova Disciplina'));
  let row=page.locator('#content tbody tr').filter({hasText:'Nova Disciplina'});await row.waitFor();assert.equal(await row.locator('.space-incomplete').count(),1);
  const sid=await page.evaluate(()=>state.subjects.find(s=>s.name==='Nova Disciplina').id);
  await row.locator('[data-delegated-subject]').click();assert(dialogs.at(-1).includes('Cadastro incompleto'));assert.equal(await page.locator('#request').count(),0);
  await row.locator('[data-action=edit]').click();dialog=page.locator('#admin-dialog');await dialog.locator('[name=professor]').selectOption('3');await dialog.locator('[data-add-edit-schedule]').click();await dialog.locator('[name=slots_0][value="1"]').check();
  await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});await page.waitForFunction(id=>!state.subjects.find(s=>s.id===id).is_incomplete,sid);
  await page.locator('[data-menu="Usuários"]').click();await page.locator('#create-new-user').click();
  await page.locator('#create-user-form').waitFor();
  assert.deepEqual(await page.locator('#create-user-form .modal-actions button').allTextContents(),['Cancelar','Criar em lote','Criar usuário']);await page.locator('#create-users-batch').click();dialog=page.locator('#batch-academic-dialog');
  const [userTemplate]=await Promise.all([page.waitForEvent('download'),dialog.locator('[data-template]').click()]);assert.equal((await require('fs/promises').readFile(await userTemplate.path(),'utf8')).replace(/^\uFEFF/,'').trim(),'Nome;Login;Abreviação');
  await dialog.locator('[data-file]').setInputFiles({name:'usuarios.csv',mimeType:'text/csv',buffer:Buffer.from('Nome;Login;Abreviação\nNovo Docente;novo;Novo Docente')});await dialog.locator('[data-validate]').click();await dialog.locator('[data-create]').waitFor();await dialog.locator('[data-create]').click();await dialog.waitFor({state:'detached'});
  await page.waitForFunction(()=>state.users.some(u=>u.login==='novo'));row=page.locator('#content tbody tr').filter({hasText:'Novo Docente'});await row.waitFor();assert.equal(await row.locator('.space-incomplete').count(),1);assert((await row.textContent()).includes('Tipo não definido'));
  const blocked=await page.evaluate(async()=>{const r=await CDTITabAuth.fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({login:'novo',password:'teste123'})});return {status:r.status,body:await r.json()}});assert(blocked.status!==200);assert(JSON.stringify(blocked.body).includes('complet'));
  await row.locator('[data-action=edit]').click();dialog=page.locator('#admin-dialog');assert.equal(await dialog.locator('[name=role]').inputValue(),'');const roles=await dialog.locator('[name=role] option').evaluateAll(es=>es.map(e=>e.value));assert.deepEqual(roles.sort(),['','funcionario','professor']);
  await dialog.locator('[name=role]').selectOption('professor');await dialog.locator('[name=password]').fill('novo123');await dialog.locator('[name=confirmation]').fill('novo123');await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});await page.waitForFunction(()=>state.users.find(u=>u.login==='novo').is_incomplete===false);
  assert.equal(await page.locator('#content tbody tr').filter({hasText:'Novo Docente'}).locator('.space-incomplete').count(),0);
  assert.deepEqual(errors,[]);console.log('PASS: disciplina direta, modelos CSV, criação em lote, alerta de uso, conclusão e usuário bloqueado até preenchimento de tipo/senha');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
"""
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
