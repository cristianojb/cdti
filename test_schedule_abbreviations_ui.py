import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class ScheduleAbbreviationsUITest(unittest.TestCase):
    def test_stored_abbreviations_in_classroom_and_reservation_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                c.execute("UPDATE users SET abbreviation='AM-CUSTOM' WHERE id=3")
                c.execute("UPDATE courses SET abbreviation='ADS-CUSTOM',periods='[\"Manhã\"]',room_assignments=? WHERE id=1",(json.dumps({'unit':'semestre','periods':{'Manhã':['01']}}),))
                c.execute("UPDATE subjects SET abbreviation='PW-CUSTOM',semester='1',period='Manhã',weekday=0,slots='[1,2]',schedules=NULL WHERE id=1")
            request=store.request(3,dict(kind='pontual',subject=1,dates=['2026-11-23'],slots=[2]));store.approve(2,request['id'],1)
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
  const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  page.setDefaultTimeout(10000);await page.locator('#schedule-date').waitFor();
  await page.locator('#schedule-date').fill('2026-11-23');await page.locator('#schedule-date').dispatchEvent('change');
  await page.waitForFunction(()=>document.querySelectorAll('.schedule-booking').length&&[...document.querySelectorAll('.schedule-booking')].some(e=>e.textContent.includes('AM-CUSTOM')));
  const bookings=page.locator('.lab-schedule-grid .schedule-booking').filter({hasText:'PW-CUSTOM'});
  assert.equal(await bookings.count(),2,'Uma aula da turma no tempo 1 e uma reserva no tempo 2.');
  for(const text of await bookings.allTextContents()){
   assert(text.includes('AM-CUSTOM'));assert(text.includes('PW-CUSTOM (ADS-CUSTOM 1)'));assert(!text.includes('Ana Martins'));
  }
  assert.deepEqual(errors,[]);console.log('PASS: navegador mostra abreviações cadastradas na aula da turma e na reserva, sem duplicar a célula reservada.');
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
