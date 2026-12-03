import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class CourseCoordinationUITest(unittest.TestCase):
    def test_course_assignment_controls_role_and_manual_role_is_absent(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            from admin_ops import manage
            employee=manage(store,1,{'entity':'users','action':'create','name':'Funcionário coord','login':'funcionariocoord','role':'funcionario','password':'teste123'})['id']
            with store.db() as c:c.execute("UPDATE courses SET period='Manhã',periods='[\"Manhã\"]' WHERE id=1")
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
  page.setDefaultTimeout(8000);page.on('dialog',dialog=>dialog.accept());await page.locator('#schedule-date').waitFor();
  await page.locator('[data-menu="Usuários"]').click();await page.locator('#create-new-user').click();await page.locator('#create-user-form').waitFor();assert.equal(await page.locator('#create-user-form [name=role] option[value=coordenador]').count(),0);await page.locator('#cancel-create-user').click();
  await page.locator('[data-menu="Cursos"]').click();await page.waitForFunction(()=>document.querySelector('#content h2')?.textContent==='Cursos');
  async function assign(value){await page.locator('[data-action="edit"][data-id="1"]').click();const editor=page.locator('#admin-dialog');await editor.locator('[name=coordinator_id]').selectOption(value);await editor.locator('[type=submit]').click();await editor.waitFor({state:'detached'})}
  await page.locator('[data-action="edit"][data-id="1"]').click();let editor=page.locator('#admin-dialog');await editor.locator('[name=coordinator_id]').waitFor();
  assert.equal(await editor.locator('[name=coordinator_id] option[value="1"],[name=coordinator_id] option[value="2"]').count(),0);
  assert.equal(await editor.locator('[name=coordinator_id] option[value="3"]').count(),1);assert.equal(await editor.locator('[name=coordinator_id] option[value="'+EMPLOYEE+'"]').count(),1);await editor.locator('[data-close],.close-dialog').first().click();
  await assign(String(EMPLOYEE));assert.equal(await page.evaluate(id=>state.users.find(u=>u.id===id).role,EMPLOYEE),'coordenador');
  await page.locator('[data-menu="Usuários"]').click();await page.locator('[data-action="edit"][data-id="'+EMPLOYEE+'"]').click();editor=page.locator('#admin-dialog');assert.equal(await editor.locator('[name=role]').count(),0);assert((await editor.textContent()).includes('Tipo anterior: Funcionário'));await editor.locator('[name=name]').fill('Funcionário renomeado');await editor.locator('[type=submit]').click();await editor.waitFor({state:'detached'});
  await page.locator('[data-menu="Cursos"]').click();await page.waitForFunction(()=>document.querySelector('#content h2')?.textContent==='Cursos');assert((await page.locator('#content').textContent()).includes('Funcionário renomeado'));
  await assign('');assert.equal(await page.evaluate(id=>state.users.find(u=>u.id===id).role,EMPLOYEE),'funcionario');
  await assign('3');await page.locator('#logout').click();await page.locator('#login').fill('professor');await page.locator('#password').fill('prof123');await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor();await page.locator('[data-menu="Coordenador"]').click();await page.waitForFunction(()=>document.querySelector('#content h2')?.textContent==='Cursos');
  assert((await page.locator('#content').textContent()).includes('Análise e Desenvolvimento de Sistemas'));assert(!(await page.locator('#content').textContent()).includes('Gestão Empresarial'));
  console.log('PASS: course-driven coordination, employee restoration, no manual coordinator type, IDs and isolated permissions');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+',EMPLOYEE='+str(employee)+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
