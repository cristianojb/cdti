import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class SpaceRegistryBrowserTest(unittest.TestCase):
    def test_combined_catalog_room_creation_and_course_selectors(self):
        with tempfile.TemporaryDirectory() as directory:
            store=fixture.Store(Path(directory)/'test.db');store.setup('admin123')
            with store.db() as c:
                c.execute("UPDATE labs SET category='Sala ambiente' WHERE id=1")
                c.execute("UPDATE courses SET periods='[\"Manhã\"]',period='Manhã',room_assignments=? WHERE id=1",(json.dumps({'unit':'semestre','periods':{'Manhã':['107','01',None,None,None,None]}}),))
            store=fixture.Store(store.path)
            previous,sessions=app.store,app.sessions.copy();app.store=store
            class QuietHandler(app.Handler):
                def log_message(self,*args):pass
            server=ThreadingHTTPServer(('127.0.0.1',0),QuietHandler)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            runtime=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
            script=r'''
const {chromium}=require(PLAYWRIGHT),assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();page.setDefaultTimeout(8000);page.on('dialog',dialog=>dialog.accept());await page.goto(BASE);
  async function login(user,password){await page.locator('#login').fill(user);await page.locator('#password').fill(password);await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor()}
  async function create(number){
   await page.locator('#create-classroom').click();const form=page.locator('#create-lab-dialog');
   assert.equal(await form.locator('select[name=category]').count(),0);
   await form.locator('[name=name]').fill('Sala '+number);await form.locator('[name=abbreviation]').fill(number);await form.locator('button[type=submit]').click();
   await form.waitFor({state:'detached'});assert((await page.locator('#content').textContent()).includes('Sala '+number));
  }
  await login('admin','admin123');assert.equal(await page.locator('.schedule-lab').count(),4);
  assert.equal(await page.locator('[data-tab="Consultar"],[data-tab="Consultar sala de aula"]').count(),0);
  await page.locator('[data-tab="Consultar geral"]').waitFor();await page.locator('[data-consult-space="all"]').waitFor();
  await page.waitForFunction(()=>document.querySelectorAll('.schedule-lab').length===4);
  assert.equal(await page.locator('.schedule-space-divider').count(),2);
  for(const height of [720,430]){
   await page.setViewportSize({width:1366,height});
   const layout=await page.evaluate(()=>({page:document.documentElement.scrollHeight,viewport:innerHeight,grid:document.querySelector('.schedule-scroll').getBoundingClientRect().bottom,controls:document.querySelector('.schedule-period-buttons').getBoundingClientRect().height,buttons:[...document.querySelectorAll('.schedule-period-buttons button')].map(b=>({text:b.textContent,h:b.offsetHeight,font:getComputedStyle(b).fontSize,padding:getComputedStyle(b).padding,margin:getComputedStyle(b).margin}))}));
   assert(layout.page<=layout.viewport+1,JSON.stringify(layout));assert(layout.grid<=layout.viewport,JSON.stringify(layout));assert(layout.controls<=20,JSON.stringify(layout));
  }
  await page.setViewportSize({width:1280,height:720});

  await page.locator('[data-consult-space="labs"]').click();await page.waitForFunction(()=>document.querySelectorAll('.schedule-lab').length===3);
  await page.locator('[data-consult-space="classrooms"]').click();await page.waitForFunction(()=>document.querySelector('[data-consult-space="classrooms"]').getAttribute('aria-pressed')==='true');
  assert((await page.locator('.lab-schedule-grid').textContent()).includes('107'));
  assert.equal(await page.locator('.schedule-lab').count(),2);
  assert((await page.locator('.lab-schedule-grid').textContent()).includes('01'));
  await page.locator('[data-schedule-period="morning"]').click();await page.waitForFunction(()=>document.querySelector('[data-schedule-period="morning"]').getAttribute('aria-pressed')==='true');
  assert.equal(await page.locator('[data-consult-space="classrooms"]').getAttribute('aria-pressed'),'true');
  await page.locator('[data-consult-space="all"]').click();await page.waitForFunction(()=>document.querySelectorAll('.schedule-lab').length===4);

  await page.locator('[data-tab="Laboratórios"]').click();
  assert.equal(await page.locator('[data-tab="Laboratórios"]').textContent(),'Laboratórios e Salas de Aula');
  await page.locator('#create-lab').waitFor();await page.locator('#create-classroom').waitFor();
  assert((await page.locator('#content').textContent()).includes('Sala 107'));await create('108');
  await page.locator('[data-menu="Cursos"]').click();await page.waitForFunction(()=>document.querySelector('#content h2')?.textContent==='Cursos');await page.locator('[data-action="edit"][data-id="1"]').click();
  let editor=page.locator('#admin-dialog');await editor.waitFor();const choices=editor.locator('select[name="room-Manhã"]');
  assert.equal(await choices.count(),6);assert.equal(await editor.locator('input[name^="room-"]').count(),0);
  assert.equal(await choices.nth(0).inputValue(),'107');assert.equal(await choices.nth(1).inputValue(),'01');
  await choices.nth(2).selectOption('108');await editor.locator('button[type=submit]').click();await editor.waitFor({state:'detached'});
  await page.locator('[data-action="edit"][data-id="1"]').click();editor=page.locator('#admin-dialog');await editor.waitFor();assert.equal(await editor.locator('select[name="room-Manhã"]').nth(2).inputValue(),'108');await editor.locator('[data-close],.close-dialog').first().click();
  await page.locator('#logout').click();await login('tecnico','tec123');await page.locator('[data-tab="Laboratórios"]').click();await page.locator('#create-classroom').waitFor();
  assert.equal(await page.locator('[data-action="delete"]').count(),0);await create('109');
  await page.locator('[data-tab="Consultar geral"]').click();await page.locator('#schedule-date').waitFor();assert((await page.locator('.schedule-panel').textContent()).includes('109'));
  await page.locator('[data-consult-space="labs"]').click();await page.waitForFunction(()=>document.querySelectorAll('.schedule-lab').length===3);
  await page.locator('#logout').click();await login('professor','prof123');
  await page.locator('[data-consult-space="classrooms"]').waitFor();
  await page.locator('[data-consult-space="classrooms"]').click();await page.waitForFunction(()=>document.querySelectorAll('.schedule-lab').length===4);
  assert((await page.locator('.lab-schedule-grid').textContent()).includes('01'));
  await page.locator('[data-tab="Laboratórios"]').click();
  await page.locator('#content .table').waitFor();assert.equal(await page.locator('#create-classroom,#create-lab,[data-action="edit"],[data-action="delete"]').count(),0);
  console.log('PASS: room import, combined catalog, creation permissions, course selections and isolated lab consultation');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=100)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join();app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
