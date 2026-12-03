"""Selecting one reservation highlights its cells and only its row/column headers."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class ScheduleSelectionBrowserTest(unittest.TestCase):
    def test_shared_request_cells_gray_headers_and_outside_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            store=fixture.Store(Path(directory)/'test.db');store.setup('admin123');store=fixture.Store(store.path)
            with store.db() as c:
                semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                c.execute("UPDATE labs SET category='Sala ambiente'")
                rid=c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id,lab_exceptions) VALUES(3,'semanal','Aula semanal','[\"2026-11-25\"]','[1,2]','Aprovada',1,?,?)",(semester,json.dumps([{'date':'2026-11-25','lab':2,'keep_original':True},{'date':'2026-11-25','lab':3}]))).lastrowid
                other=c.execute("INSERT INTO requests(owner,kind,title,dates,slots,status,lab,semester_id) VALUES(3,'avulsa','Outra atividade','[\"2026-11-25\"]','[3]','Aprovada',1,?)",(semester,)).lastrowid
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
  const page=await browser.newPage();page.setDefaultTimeout(8000);await page.clock.install({time:new Date('2026-11-25T12:00:00')});await page.goto(BASE);
  async function login(user,password){await page.locator('#login').fill(user);await page.locator('#password').fill(password);await page.locator('#auth button').click();await page.locator('#schedule-date').waitFor()}
  await login('admin','admin123');
  async function select(root,prefix=''){
   const first=root.locator('[data-schedule-reservation="'+prefix+ID+'"]').first();await first.waitFor();
   const original=await first.evaluate(element=>getComputedStyle(element.closest('td')).backgroundColor);
   const labColors=await root.locator('tbody th[scope="row"] b').evaluateAll(elements=>elements.map(element=>getComputedStyle(element).color));
   await first.click();
   assert.equal(await root.locator('td.schedule-reservation-selected').count(),6,'All slots in all laboratories for the same request are selected');
   assert.equal(await root.locator('thead th.schedule-selection-time').count(),2);
   assert.equal(await root.locator('tbody th.schedule-selection-room').count(),3);
   assert.equal(await first.evaluate(element=>getComputedStyle(element.closest('td')).backgroundColor),'rgb(219, 234, 254)');
   assert.equal(await root.locator('th.schedule-selection-time').first().evaluate(element=>getComputedStyle(element).backgroundColor),'rgb(107, 107, 107)');
   assert.deepEqual(await root.locator('tbody th[scope="row"] b').evaluateAll(elements=>elements.map(element=>getComputedStyle(element).color)),labColors,'Selecting a reservation changes laboratory header backgrounds without changing their type colors');
   await root.locator('[data-schedule-reservation="'+prefix+OTHER+'"]').click();
   assert.equal(await root.locator('td.schedule-reservation-selected').count(),1,'Selecting another request replaces the highlight');
   assert.equal(await root.locator('thead th.schedule-selection-time').count(),1);assert.equal(await root.locator('tbody th.schedule-selection-room').count(),1);
   await page.locator('.page-title').click();
   assert.equal(await root.locator('.schedule-reservation-selected,.schedule-selection-time,.schedule-selection-room').count(),0);
   assert.equal(await first.evaluate(element=>getComputedStyle(element.closest('td')).backgroundColor),original,'Outside click restores existing ownership/filter colors');
  }
  await select(page.locator('#content'));
  await page.locator('[data-menu="Reservas"]').click();await select(page.locator('#reservation-schedule'));
  await page.locator('[data-menu="Semestre"]').click();await page.locator('[data-tab="Consultar semestre"]').click();await select(page.locator('#content'));
  await page.locator('[data-menu="Laboratórios"]').click();await page.locator('[data-tab="Consultar sala de aula"]').click();await select(page.locator('#content'),'reservation-');
  await page.locator('#logout').click();await login('coordenador','coord123');
  await page.locator('[data-menu="Coordenador"]').click();await page.locator('[data-tab="Consultar laboratórios"]').click();await select(page.locator('#content'));
  await page.locator('#logout').click();await login('professor','prof123');
  await page.locator('[data-schedule-filters] summary').click({position:{x:15,y:8}});
  await page.locator('[data-schedule-filter="title"]').selectOption('Aula semanal');
  await select(page.locator('#content'));
  console.log('PASS: blue matching cells, gray time/room headers, replacement and outside reset across every consultation surface');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+',ID='+str(rid)+',OTHER='+str(other)+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=100)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join();app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
