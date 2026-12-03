"""Period selectors across laboratory reservation consultation surfaces."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class SchedulePeriodsBrowserTest(unittest.TestCase):
    def run_browser(self, afternoon):
        with tempfile.TemporaryDirectory() as directory:
            store=fixture.Store(Path(directory)/'test.db')
            store.setup('admin123',{'Manhã':[{'start':'07:10','end':'07:55'}],'Tarde':[{'start':'13:00','end':'13:50'}] if afternoon else [],'Noite':[{'start':'18:45','end':'19:35'}]})
            store=fixture.Store(store.path)
            with store.db() as c:
                semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                c.execute("INSERT INTO users(name,login,role,hash,semester_id) SELECT 'Funcionário','funcionario','funcionario',hash,? FROM users WHERE login='professor'",(semester,))
                for index,title in enumerate(['Matutina','Vespertina','Noturna'] if afternoon else ['Matutina','Noturna'],1):
                    c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,'avulsa',?,'[\"2026-11-25\"]',?,'Aprovada',1,?)",(title,json.dumps([index]),semester))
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
  const page=await browser.newPage();page.setDefaultTimeout(10000);await page.clock.install({time:new Date('2026-11-25T12:00:00')});await page.goto(BASE);
  async function login(user,password){await page.locator('#login').fill(user);await page.locator('#password').fill(password);await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor()}
  await login('admin','admin123');
  assert((await page.locator('[data-menu="Laboratórios"]').textContent()).includes('Laboratórios e Salas de Aula'));
  assert.equal(await page.locator('[data-tab="Consultar"]').textContent(),'Consultar laboratório');
  assert(await page.locator('[data-tab="Consultar sala de aula"]').isVisible());
  await page.locator('[data-menu="Cursos"]').click();await page.locator('[data-tab="Consultar sala de aula"]').waitFor({state:'detached'});assert.equal(await page.locator('[data-tab="Consultar sala de aula"]').count(),0);
  await page.locator('[data-menu="Laboratórios"]').click();
  async function check(root){
   await root.locator('[data-schedule-period="all"]').waitFor();
   const date=await root.locator('.schedule-corner input[type=date]').inputValue();
   assert.equal(await root.locator('.schedule-corner label').textContent(),'Data da consulta: '+(date==='2026-11-25'?'quarta':'quinta'));
   assert.equal(await root.locator('[data-schedule-period="afternoon"]').count(),AFTERNOON?1:0);
   await root.locator('[data-schedule-period="night"]').click();
   await page.waitForFunction(()=>[...document.querySelectorAll('.schedule-scroll thead th[data-column-period]')].every(th=>th.dataset.columnPeriod==='Noite'));
   assert.equal(await root.locator('[data-schedule-period="night"]').getAttribute('aria-pressed'),'true');
   await root.locator('[data-schedule-period="all"]').click();
   await page.waitForFunction(()=>document.querySelector('.schedule-scroll thead th[data-column-period="Manhã"]')&&document.querySelector('.schedule-scroll thead th[data-column-period="Noite"]'));
   if(AFTERNOON){await root.locator('[data-schedule-period="afternoon"]').click();await page.waitForFunction(()=>[...document.querySelectorAll('.schedule-scroll thead th[data-column-period]')].every(th=>th.dataset.columnPeriod==='Tarde'));await root.locator('[data-schedule-period="all"]').click()}
  }
  await check(page.locator('#content'));
  await page.locator('[data-menu="Reservas"]').click();
  await check(page.locator('#reservation-schedule'));
  await page.locator('#reservation-day-only').check();
  await page.locator('#reservation-schedule [data-schedule-period="night"]').click();
  await page.waitForFunction(()=>document.querySelectorAll('.request-card').length===1&&document.querySelector('.request-card').textContent.includes('Noturna'));
  await page.locator('#reservation-schedule [data-schedule-period="all"]').click();
  await page.waitForFunction(expected=>document.querySelectorAll('.request-card').length===expected,AFTERNOON?3:2);
  await page.locator('[data-menu="Semestre"]').click();await page.locator('[data-tab="Consultar semestre"]').click();
  await check(page.locator('#content'));
  await page.locator('[data-menu="Laboratórios"]').click();await page.locator('[data-tab="Consultar sala de aula"]').click();
  await check(page.locator('#content'));
  await page.locator('#logout').click();await login('tecnico','tec123');
  const filters=page.locator('[data-schedule-filters]');await filters.waitFor();
  assert(await page.locator('.schedule-period-buttons').evaluate(element=>!!(element.compareDocumentPosition(document.querySelector('[data-schedule-filters]'))&Node.DOCUMENT_POSITION_FOLLOWING)),'Period buttons must precede filters');
  await page.locator('[data-schedule-period="night"]').click();await page.locator('#schedule-next').click();
  await page.waitForFunction(()=>document.querySelector('.schedule-corner label').textContent==='Data da consulta: quinta');
  assert.equal(await page.locator('[data-schedule-period="night"]').getAttribute('aria-pressed'),'true');
  await page.locator('#logout').click();await login('coordenador','coord123');
  await page.locator('[data-menu="Coordenador"]').click();await page.locator('[data-tab="Consultar laboratórios"]').click();
  await check(page.locator('#content'));
  await page.locator('#logout').click();await login('funcionario','prof123');
  assert.deepEqual(await page.locator('.tabs [data-tab]').allTextContents(),['Consultar laboratório','Consultar sala de aula']);
  await page.locator('[data-tab="Consultar sala de aula"]').click();await check(page.locator('#content'));
  console.log('PASS: period selectors in labs, reservations, semesters, classrooms and coordinator; All respects day-list mode');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+',AFTERNOON='+json.dumps(afternoon)+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=100)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join();app.store=previous;app.sessions.clear();app.sessions.update(sessions)

    def test_morning_afternoon_night_and_all(self):self.run_browser(True)
    def test_empty_afternoon_is_not_a_button(self):self.run_browser(False)


if __name__=='__main__':unittest.main()
