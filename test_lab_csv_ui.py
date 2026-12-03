import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class LabCsvUITest(unittest.TestCase):
    def test_templates_preview_batch_creation_and_completion(self):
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
  page.setDefaultTimeout(8000);page.on('dialog',dialog=>dialog.accept());await page.locator('#schedule-date').waitFor();await page.locator('[data-tab="Laboratórios"]').click();await page.locator('#create-lab').waitFor();
  await page.locator('#create-lab').click();let dialog=page.locator('#create-lab-dialog');assert.deepEqual(await dialog.locator('.modal-actions button').allTextContents(),['Cancelar','Criar laboratórios em lote','Criar laboratório']);await dialog.locator('#create-labs-batch').click();dialog=page.locator('#batch-labs-dialog');await dialog.waitFor();
  const [download]=await Promise.all([page.waitForEvent('download'),dialog.locator('#batch-labs-template').click()]);const csvModel=await require('fs/promises').readFile(await download.path(),'utf8');assert.equal(csvModel.replace(/^\uFEFF/,'').trim(),'Nome;Abreviação;Capacidade');assert.equal(csvModel.trim().split(/\r?\n/).length,1);
  const original=await page.evaluate(()=>state.spaces.length);
  let releaseOld,markOld;const oldGate=new Promise(resolve=>releaseOld=resolve),oldSeen=new Promise(resolve=>markOld=resolve);
  await page.route('**/api/labs-csv',async route=>{if(route.request().postDataJSON()?.csv?.includes('ANTIGO')){markOld();await oldGate}await route.continue()});
  await dialog.locator('#batch-labs-file').setInputFiles({name:'antigo.csv',mimeType:'text/csv',buffer:Buffer.from('Nome;Abreviação;Capacidade\nANTIGO;90001;30')});await dialog.locator('#batch-labs-validate').click();await oldSeen;
  await dialog.locator('#batch-labs-file').setInputFiles({name:'novo.csv',mimeType:'text/csv',buffer:Buffer.from('Nome;Abreviação;Capacidade\nNOVO;90002;30')});
  const oldResponse=page.waitForResponse(response=>response.url().endsWith('/api/labs-csv')&&response.request().postDataJSON()?.csv?.includes('ANTIGO'));releaseOld();await (await oldResponse).finished();await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  assert.equal(await dialog.locator('#batch-labs-create').isVisible(),false);assert(!(await dialog.locator('#batch-labs-preview').textContent()).includes('ANTIGO'));await page.unroute('**/api/labs-csv');

  await dialog.locator('#batch-labs-file').setInputFiles({name:'laboratorios.csv',mimeType:'text/csv',buffer:Buffer.from('\ufeffNome;Abreviação;Capacidade\r\nLaboratório 501;501;30\r\nLaboratório 502;502;25\r\n','utf8')});await dialog.locator('#batch-labs-validate').click();await dialog.locator('#batch-labs-create').waitFor();assert.equal(await page.evaluate(()=>state.spaces.length),original);assert.equal(await dialog.locator('.space-incomplete').count(),2);await dialog.locator('#batch-labs-create').click();await dialog.waitFor({state:'detached'});await page.waitForFunction(n=>state.spaces.length===n+2,original);
  let row=page.locator('#content tbody tr').filter({hasText:'Laboratório 501'});assert((await row.textContent()).includes('(Falta preencher: tipo)'));assert.equal(await row.locator('.space-incomplete').evaluate(e=>getComputedStyle(e).color),'rgb(217, 48, 37)');
  await page.locator('#create-classroom').click();await page.locator('#create-labs-batch').click();dialog=page.locator('#batch-labs-dialog');await dialog.waitFor();assert((await dialog.textContent()).includes('Criar salas de aula em lote'));assert.equal(await dialog.locator('[name=category]').count(),0);
  const [roomDownload]=await Promise.all([page.waitForEvent('download'),dialog.locator('#batch-labs-template').click()]);assert.equal(roomDownload.suggestedFilename(),'modelo_salas_de_aula.csv');
  await dialog.locator('#batch-labs-file').setInputFiles({name:'salas.csv',mimeType:'text/csv',buffer:Buffer.from('Nome,Abreviacao,Capacidade\nSala 601,601,30','utf8')});await dialog.locator('#batch-labs-validate').click();await dialog.locator('#batch-labs-create').waitFor();await dialog.locator('#batch-labs-create').click();await dialog.waitFor({state:'detached'});await page.waitForFunction(()=>state.spaces.some(s=>s.abbreviation==='601'));
  const roomid=await page.evaluate(()=>state.spaces.find(s=>s.abbreviation==='601').id);row=page.locator('#content tbody tr').filter({hasText:'Sala 601'});assert.equal(await row.locator('.space-incomplete').count(),1);await row.locator('[data-action=edit]').click();dialog=page.locator('#admin-dialog');await dialog.locator('[name=category]').selectOption('Sala ambiente');await dialog.locator('[type=submit]').click();await dialog.waitFor({state:'detached'});await page.waitForFunction(id=>state.spaces.find(s=>s.id===id)?.is_incomplete===false,roomid);
  row=page.locator('#content tbody tr').filter({hasText:'Sala 601'});assert.equal(await row.locator('.space-incomplete').count(),0);
  await page.locator('[data-tab="Consultar geral"]').click();await page.locator('#schedule-date').waitFor();const heading=page.locator('.schedule-lab-heading').filter({has:page.locator('b',{hasText:'501'})});assert.equal(await heading.count(),0);assert.equal(await page.locator('.schedule-lab-heading').filter({has:page.locator('b',{hasText:'601'})}).count(),1);
  console.log('PASS: header-only CSV templates, button placement, preview without writes, lab/room creation, red incomplete alert and completion by edit');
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
