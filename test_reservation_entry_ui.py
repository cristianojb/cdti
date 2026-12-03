"""Reservation entry choices for teachers, coordinators and technicians."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class ReservationEntryBrowserTest(unittest.TestCase):
    def test_activity_form_and_subject_redirect(self):
        with tempfile.TemporaryDirectory() as directory:
            store=fixture.Store(Path(directory)/'test.db');store.setup('admin123');store=fixture.Store(store.path)
            with store.db() as c:
                c.execute("UPDATE subjects SET period='Manhã',semester='1',schedules='[{\"weekday\":2,\"slots\":[1]}]',weekday=2,slots='[1]'")
                c.execute('UPDATE subjects SET professor=4 WHERE id=2')
                semester=c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                for subject,status in [(1,'Aprovada'),(1,'Pendente'),(1,'Reserva removida'),(2,'Rejeitada')]:
                    c.execute("INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab,semester_id) VALUES(?,'semanal','Referência',?,'[\"2026-11-25\"]','[1]',?,1,?)",(4 if subject==2 else 3,subject,status,semester))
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
  const page=await browser.newPage();page.setDefaultTimeout(8000);await page.goto(BASE);
  for(const [login,password] of [['professor','prof123'],['coordenador','coord123'],['tecnico','tec123']]){
   await page.locator('#login').fill(login);await page.locator('#password').fill(password);await page.locator('#auth button').click();
   await page.locator('[data-menu="Reservas"]').click();
   await page.locator('[data-tab="Pedir reserva"]').click();
   await page.getByRole('button',{name:'Pedir reserva de atividade avulsa',exact:true}).waitFor();
   assert.equal(await page.locator('#request').count(),0,'First show two choices before the form');
   await page.getByRole('button',{name:'Pedir reserva de atividade avulsa',exact:true}).click();
   await page.locator('#title').fill('Atividade '+login);
   await page.locator('#request .slot input[value="1"]').check();await page.locator('#date').fill('2026-11-25');await page.locator('#addDate').click();
   assert(await page.getByRole('button',{name:'Pedir reserva de uma disciplina',exact:true}).isVisible());
   await page.locator('#request button[type=submit]').click();
   await page.waitForFunction(name=>state.requests.some(row=>row.title===name&&row.kind==='avulsa'),'Atividade '+login);
   await page.locator('[data-tab="Pedir reserva"]').click();
   assert.equal(await page.locator('#request').count(),0,'Returning to the entry tab shows the choices again');
   await page.getByRole('button',{name:'Pedir reserva de uma disciplina',exact:true}).click();
   await page.waitForFunction(()=>section==='Cursos'&&tab==='Disciplinas'&&document.querySelector('[data-menu="Cursos"]').classList.contains('active'));
   assert(await page.locator('[data-menu="Cursos"]').evaluate(element=>element.classList.contains('active')));
   assert.equal(await page.locator('[data-reservation-entry]').count(),0);
   const reservationButtons=await page.locator('.reservation-r').evaluateAll(buttons=>buttons.map(button=>({text:button.textContent.trim(),width:button.getBoundingClientRect().width,height:button.getBoundingClientRect().height,color:getComputedStyle(button).backgroundColor,statusClass:button.classList.contains('approved')||button.classList.contains('pending')||button.classList.contains('rejected'),fits:button.scrollWidth<=button.clientWidth})));
   assert(reservationButtons.length>0);assert(reservationButtons.every(button=>button.text==='Pedir reserva'&&button.width===36&&button.height===36&&!button.statusClass&&button.fits),'Buttons keep their size, show the new text and have no status colors: '+JSON.stringify(reservationButtons));
   assert.equal(new Set(reservationButtons.map(button=>button.color)).size,1);
   if(login==='professor'||login==='tecnico'){
    assert((await page.locator('.subject-request-counts').allTextContents()).some(text=>text.includes('1 pendente')&&text.includes('1 aprovada')&&text.includes('1 reserva removida')),'Teachers and technicians see every status count');
    assert((await page.locator('.subject-request-reference').allTextContents()).every(text=>text==='Pedidos'),'Disclosure replaces the former latest-request reference in the same location');
    const empty=page.getByText('Nenhum pedido para essa disciplina',{exact:true});assert(await empty.isVisible());
    assert.equal(await empty.locator('..').locator('details,.subject-request-counts').count(),0,'An empty subject shows only its empty message, without disclosure or counts');
   }
   const summaryHeights=await page.locator('.subject-request-summary').evaluateAll(elements=>elements.map(element=>element.getBoundingClientRect().height));
   assert(summaryHeights.length>0&&summaryHeights.every(height=>height<=18),'Summary uses about one third of its previous height: '+JSON.stringify(summaryHeights));
   const requestList=page.locator('.subject-request-details[data-subject-requests="'+(login==='coordenador'?2:1)+'"]');
   assert.equal(await requestList.evaluate(element=>element.open),false,'Request list starts collapsed');
   assert(await requestList.evaluate(element=>{const counts=element.parentElement.querySelector('.subject-request-counts').getBoundingClientRect(),button=element.closest('td').querySelector('.reservation-r').getBoundingClientRect();return button.bottom<=counts.top&&counts.bottom<=element.getBoundingClientRect().top+.1}),'Status counts are between the request button and the expandable request list');
   await requestList.locator('summary').click();
   const subjectId=await requestList.getAttribute('data-subject-requests');
   const expectedRequests=await page.evaluate(id=>state.requests.filter(row=>row.subject===+id).length,subjectId);
   assert.equal(await requestList.locator('li').count(),expectedRequests,'Expanded list contains all requests for that subject');
   if(login==='professor'||login==='tecnico'){
    const text=await requestList.textContent();assert(text.includes('Aprovada')&&text.includes('Pendente')&&text.includes('Reserva removida'));
    assert(!text.includes('Rejeitada'),'Requests belonging to other subjects stay out of the list');
   }
   await requestList.locator('summary').click();
   const reserve=page.locator('[data-subject-request],[data-delegated-subject]').first();await reserve.click();
   await page.locator('#request').waitFor();assert.equal(await page.evaluate(()=>kind),'semanal','Existing subject reservation flow remains available');
   await page.locator('#logout').click();
  }
  console.log('PASS: two entry options, standalone request submission and course/subject redirect for all eligible roles');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=90)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join();app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
