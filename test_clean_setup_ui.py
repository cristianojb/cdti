import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class CleanSetupUITest(unittest.TestCase):
    def test_clean_install_and_login_without_demo_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            store = app.Store(Path(directory) / 'clean.db')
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
  const page=await browser.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto(BASE);page.setDefaultTimeout(10000);
  await page.locator('#auth [name=year]').waitFor();
  assert.equal(await page.locator('.demo').count(),0);
  assert.equal(await page.locator('input[readonly]').inputValue(),'admin');
  await page.locator('#password').fill('inicial123');await page.locator('[name=year]').fill('2027');await page.locator('[name=term]').selectOption('1');await page.locator('[name=start]').fill('2027-02-01');await page.locator('[name=end]').fill('2027-06-30');
  const morning=page.locator('[data-timetable-period="Manhã"]');await morning.locator('[data-add-time]').click();await morning.locator('[data-time-start]').fill('07:10');await morning.locator('[data-time-end]').fill('07:55');
  await page.locator('#auth button[type=submit], #auth > button').click();await page.locator('#login').waitFor();
  const loginText=await page.locator('.login').innerText();
  for(const word of ['prof123','tec123','coord123','demonstração','fictícios'])assert(!loginText.includes(word),word);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('inicial123');await page.locator('#auth > button').click();await page.locator('#schedule-date').waitFor();
  assert.deepEqual(await page.evaluate(()=>({users:state.users.length,courses:state.courses.length,subjects:state.subjects.length,spaces:state.spaces.length,requests:state.requests.length,semester:state.semester.name})),{users:1,courses:0,subjects:0,spaces:0,requests:0,semester:'2027S1'});
  assert(!(await page.locator('aside').innerText()).includes('DEMONSTRATIVO'));assert.deepEqual(errors,[]);
  console.log('PASS: instalação limpa somente admin, semestre real configurável, login sem credenciais de exemplo e sem dados fictícios.');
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
