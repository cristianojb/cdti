import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class TabAuthBrowserTest(unittest.TestCase):
    def test_chrome(self):self.run_browser('chrome')
    def test_edge(self):
        import os
        candidates=[Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe',Path(os.environ.get('PROGRAMFILES','C:/Program Files'))/'Microsoft/Edge/Application/msedge.exe']
        if not any(path.exists() for path in candidates):self.skipTest('Edge não instalado')
        self.run_browser('msedge')
    def run_browser(self,channel):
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
            script = r"""
const {chromium}=require(PLAYWRIGHT),assert=require('assert'),fs=require('fs'),os=require('os'),path=require('path');
(async()=>{
 const errors=[],report=[];
 const args=['--host-resolver-rules=MAP cdti-teste.invalid 127.0.0.1','--no-proxy-server'];
 const browser=await chromium.launch({channel:CHANNEL,headless:true,args});
 const context=await browser.newContext();
 async function logged(page,id){await page.waitForFunction(id=>typeof state!=='undefined'&&state?.user?.id===id&&document.querySelector('#logout'),id);assert.equal(await page.evaluate(async()=> (await api('state')).user.id),id)}
 async function login(page,name,password,id){await page.locator('#login').waitFor();await page.locator('#login').fill(name);await page.locator('#password').fill(password);await page.locator('#auth button').click();await logged(page,id)}
 function track(page){page.setDefaultTimeout(10000);page.on('pageerror',error=>errors.push(error.message));return page}
 try{
  const first=track(await context.newPage());await first.goto(BASE);await login(first,'professor','prof123',3);
  const saved=await first.evaluate(()=>sessionStorage.getItem('cdti-tab-auth-v1'));assert(saved);
  assert.equal(await first.evaluate(()=>localStorage.length),0);
  const second=track(await context.newPage());await second.goto(BASE);await second.locator('#login').waitFor();
  assert.equal(await second.evaluate(async()=> (await fetch('/api/state')).status),401);
  await login(second,'coordenador','coord123',4);await logged(first,3);report.push('duas abas/usuários distintos e nova aba sem autenticação');
  await first.reload();await logged(first,3);assert.equal(await first.evaluate(()=>sessionStorage.getItem('cdti-tab-auth-v1')),saved);report.push('refresh mantém a identidade da própria aba');
  const popupPromise=first.waitForEvent('popup');await first.evaluate(()=>window.open(location.href,'_blank'));const popup=track(await popupPromise);await popup.locator('#login').waitFor();await logged(first,3);assert.equal(await popup.evaluate(async()=> (await CDTITabAuth.fetch('/api/state')).status),401);report.push('window.open com cópia de sessionStorage exige login');
  const clone=track(await context.newPage());await clone.addInitScript(value=>{
   sessionStorage.setItem('cdti-tab-auth-v1',value);
   Object.defineProperty(PerformanceNavigationTiming.prototype,'type',{get:()=> 'reload'});
  },saved);await clone.goto(BASE);await clone.locator('#login').waitFor();await logged(first,3);report.push('clone que reporta reload bloqueado por propriedade exclusiva da aba');
  const httpBase=BASE.replace('127.0.0.1','cdti-teste.invalid');const lan=track(await context.newPage());await lan.goto(httpBase);await login(lan,'professor','prof123',3);assert.equal(await lan.evaluate(()=>isSecureContext),false);
  const lanSaved=await lan.evaluate(()=>sessionStorage.getItem('cdti-tab-auth-v1'));const lanClone=track(await context.newPage());await lanClone.addInitScript(value=>{sessionStorage.setItem('cdti-tab-auth-v1',value);Object.defineProperty(PerformanceNavigationTiming.prototype,'type',{get:()=> 'reload'})},lanSaved);await lanClone.goto(httpBase);await lanClone.locator('#login').waitFor();await logged(lan,3);await lan.reload();await logged(lan,3);report.push('HTTP de rede local sem Web Locks: clone bloqueado por BroadcastChannel e reload preservado');
  await first.clock.install();await first.clock.fastForward(24*60*60*1000);await second.bringToFront();await first.bringToFront();await logged(first,3);await logged(second,4);report.push('24 horas simuladas sem atividade e troca de foco não desconectam');
  await first.locator('#logout').click();await first.locator('#login').waitFor();await logged(second,4);report.push('logout isolado');
  await login(first,'professor','prof123',3);await first.close();await logged(second,4);report.push('fechar aba mantém outra conectada');
  const afterClose=track(await context.newPage());await afterClose.goto(BASE);await afterClose.locator('#login').waitFor();await login(afterClose,'professor','prof123',3);await afterClose.goto('about:blank');await afterClose.goBack();await afterClose.locator('#login').waitFor();report.push('retorno/restauração por histórico exige novo login');
  await second.locator('#logout').click();await second.locator('#login').waitFor();
  const sameOne=track(await context.newPage()),sameTwo=track(await context.newPage());await sameOne.goto(BASE);await login(sameOne,'professor','prof123',3);await sameTwo.goto(BASE);await login(sameTwo,'professor','prof123',3);await sameOne.locator('#logout').click();await sameOne.locator('#login').waitFor();await logged(sameTwo,3);report.push('logout não encerra outra aba do mesmo usuário');
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'cdti-browser-restore-'));
 let persistent;
 try{
  persistent=await chromium.launchPersistentContext(profile,{channel:CHANNEL,headless:true,args:['--restore-last-session']});const page=track(persistent.pages()[0]||await persistent.newPage());await page.goto(BASE);await login(page,'professor','prof123',3);await persistent.close();persistent=null;
  persistent=await chromium.launchPersistentContext(profile,{channel:CHANNEL,headless:true,args:['--restore-last-session']});
  let restored=persistent.pages().find(page=>page.url().startsWith(BASE));
  if(!restored){await new Promise(resolve=>setTimeout(resolve,1500));restored=persistent.pages().find(page=>page.url().startsWith(BASE))}
  assert(restored,'Chrome deve ter restaurado a URL do sistema com --restore-last-session.');track(restored);await restored.locator('#login').waitFor();assert.equal(await restored.evaluate(async()=> (await CDTITabAuth.fetch('/api/state')).status),401);report.push('Chrome fechado e reaberto com restauração da sessão exige login');
 }finally{if(persistent)await persistent.close();assert(profile.startsWith(path.resolve(os.tmpdir())+path.sep)&&path.basename(profile).startsWith('cdti-browser-restore-'));fs.rmSync(profile,{recursive:true,force:true})}
 console.log(JSON.stringify({browser:CHANNEL,checks:report}));
})().catch(error=>{console.error(error);process.exitCode=1});
"""
            config='const PLAYWRIGHT='+json.dumps(str(runtime/'node_modules/playwright'))+',BASE='+json.dumps('http://127.0.0.1:'+str(server.server_port))+',CHANNEL='+json.dumps(channel)+';\n'
            try:
                result=subprocess.run([str(runtime/'bin/node.exe'),'-'],input=config+script,text=True,encoding='utf-8',capture_output=True,timeout=180)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store=previous;app.sessions.clear();app.sessions.update(sessions)


if __name__=='__main__':unittest.main()
