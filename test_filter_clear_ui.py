"""Clear filters from collapsed headers, against disposable data."""
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import test_backup as fixture
import app


class FilterClearBrowserTest(unittest.TestCase):
    def test_clear_buttons_visible_when_collapsed_and_do_not_open_panels(self):
        with tempfile.TemporaryDirectory() as directory:
            store = fixture.Store(Path(directory) / 'test.db')
            store.setup('admin123')
            store = fixture.Store(store.path)
            with store.db() as c:
                semester = c.execute('SELECT semester_id FROM semester_selection').fetchone()[0]
                c.execute("INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab,semester_id,requested_by) VALUES(3,'pontual','Aula',1,'[\"2026-11-24\"]','[1]','Aprovada',1,?,2)", (semester,))
                c.executemany('INSERT INTO labs(name,abbreviation,capacity,display_order,semester_id) VALUES(?,?,30,?,?)',[(str(number),str(number),number,semester) for number in range(104,126)])
            previous, sessions = app.store, app.sessions.copy()
            app.store = store
            class QuietHandler(app.Handler):
                def log_message(self, *args): pass
            server = ThreadingHTTPServer(('127.0.0.1', 0), QuietHandler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            runtime = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node'
            script = r'''
const {chromium}=require(PLAYWRIGHT),assert=require('assert');
(async()=>{
 const browser=await chromium.launch({channel:'chrome',headless:true});
 try{
  const page=await browser.newPage();await page.goto(BASE);
  await page.locator('#login').fill('admin');await page.locator('#password').fill('admin123');await page.locator('#auth button').click();
  await page.locator('[data-menu="Cursos"]').click();
  async function verify(panelSelector,fieldSelector){
   const panel=page.locator(panelSelector),button=panel.getByRole('button',{name:'Limpar filtros',exact:true});
   await panel.waitFor();
   assert(await button.isVisible(),panelSelector+' clear button hidden when collapsed');
   await panel.locator('summary').click({position:{x:15,y:8}});
   const select=panel.locator(fieldSelector).first(),value=await select.locator('option').evaluateAll(options=>options.find(option=>option.value!=='').value);
   await select.selectOption(value);
   await panel.locator('summary').click({position:{x:15,y:8}});
   await page.waitForFunction(selector=>!document.querySelector(selector).open,panelSelector);
   await button.click();
   assert.equal(await panel.evaluate(element=>element.open),false,'Clearing must keep the panel collapsed');
   assert.equal(await panel.locator(fieldSelector).first().inputValue(),'');
  }
  await verify('#course-filters','[data-course-filter="coordinator"]');
  await page.locator('[data-tab="Disciplinas"]').click();
  await verify('#subject-filters','[data-subject-filter="semester"]');
  await page.locator('[data-menu="Usuários"]').click();
  await verify('#user-filters','[data-user-filter="role"]');
  await page.locator('[data-menu="Reservas"]').click();
  await verify('#reservation-filters','[data-reservation-filter="status"]');
  await verify('#reservation-filters','[data-reservation-filter="requester"]');
  await page.locator('#logout').click();
  await page.locator('#login').fill('tecnico');await page.locator('#password').fill('tec123');await page.locator('#auth button').click();
  await page.locator('[data-schedule-filters]').waitFor();
  await verify('[data-schedule-filters]','[data-schedule-filter="course"]');
  async function tableFirst(expected){
   assert.equal(await page.evaluate(()=>{
    const table=document.querySelector('#content .schedule-scroll').getBoundingClientRect();
    return table.top<document.querySelector('#content .schedule-toolbar').getBoundingClientRect().top&&table.top<document.querySelector('[data-schedule-filters]').getBoundingClientRect().top;
   }),expected,'Full screen must put the grid above the title and filters');
  }
  await tableFirst(false);
  const normalControlsHeight=await page.evaluate(()=>[...document.querySelector('#content .schedule-panel').children].filter(element=>!element.matches('.schedule-scroll,.schedule-day-reservations')).reduce((height,element)=>{const style=getComputedStyle(element);return height+element.getBoundingClientRect().height+parseFloat(style.marginTop)+parseFloat(style.marginBottom)},0));
  async function fitsScreen(){
   const layout=await page.evaluate(()=>{const content=document.querySelector('#content'),filters=document.querySelector('[data-schedule-filters]');return {height:content.clientHeight,scrollHeight:content.scrollHeight,filtersBottom:filters.getBoundingClientRect().bottom,screen:innerHeight}});
   assert(layout.scrollHeight<=layout.height+1,'Full screen must have no second vertical scrolling region: '+JSON.stringify(layout));
   assert(layout.filtersBottom<=layout.screen,'Filters must remain visible below the table');
  }
  async function actionsSameRow(){
   const positions=await page.evaluate(()=>{const period=document.querySelector('.schedule-period-buttons').getBoundingClientRect(),refresh=document.querySelector('#schedule-refresh').getBoundingClientRect();return {periodCenter:period.top+period.height/2,refreshCenter:refresh.top+refresh.height/2,periodRight:period.right,refreshLeft:refresh.left}});
   assert(Math.abs(positions.periodCenter-positions.refreshCenter)<=2,'Period and action buttons must share one row: '+JSON.stringify(positions));
   assert(positions.periodRight<=positions.refreshLeft,'Period buttons stay left of update/fullscreen/export buttons');
  }
  await page.locator('#schedule-fullscreen-toggle').click();
  await page.waitForFunction(()=>document.querySelector('#schedule-fullscreen-toggle').getAttribute('aria-pressed')==='true');
  await tableFirst(true);
  await fitsScreen();
  assert.equal(await page.locator('#schedule-show-reservations').isVisible(),false,'Full screen hides the daily reservations option');
  await actionsSameRow();
  for(const selector of ['.schedule-toolbar h2','.schedule-day-summary','.schedule-help'])assert.equal(await page.locator('#content '+selector).isVisible(),false,'Full screen hides descriptive toolbar text');
  assert(await page.locator('#schedule-refresh').isVisible());
  const fullButtonFont=await page.locator('#schedule-refresh').evaluate(element=>parseFloat(getComputedStyle(element).fontSize));
  assert(fullButtonFont>9&&fullButtonFont<=9.901,'Toolbar button fonts grow by at most ten percent');
  const fullControlsHeight=await page.evaluate(()=>[...document.querySelector('#content .schedule-panel').children].filter(element=>!element.matches('.schedule-scroll,.schedule-day-reservations')).reduce((height,element)=>{const style=getComputedStyle(element);return height+element.getBoundingClientRect().height+parseFloat(style.marginTop)+parseFloat(style.marginBottom)},0));
  assert(fullControlsHeight<=normalControlsHeight*.6,'Fullscreen controls must use roughly half their normal height: '+JSON.stringify({normalControlsHeight,fullControlsHeight}));
  await page.locator('[data-schedule-filters] summary').click({position:{x:15,y:8}});await fitsScreen();
  await page.locator('#schedule-next').click();
  await page.waitForFunction(()=>document.querySelector('#schedule-date').value==='2026-11-25');
  await tableFirst(true);
  await actionsSameRow();
  await page.locator('#schedule-fullscreen-toggle').click();await tableFirst(false);
  assert.equal(await page.locator('.schedule-panel > .schedule-period-buttons').count(),1,'Leaving full screen restores the ordinary button position');
  assert(await page.locator('#content .schedule-toolbar h2').isVisible());assert(await page.locator('#content .schedule-day-summary').isVisible());
  assert(await page.locator('#schedule-show-reservations').isVisible());
  await page.locator('#schedule-show-reservations').check();await page.locator('#schedule-day-reservations').waitFor();
  await page.setViewportSize({width:1000,height:500});
  await page.evaluate(()=>{document.querySelector('#content').classList.add('schedule-fullscreen');syncScheduleFullscreen()});
  await tableFirst(true);await fitsScreen();await actionsSameRow();
  assert.equal(await page.locator('#schedule-show-reservations').isVisible(),false);await fitsScreen();
  assert.equal(await page.locator('.schedule-scroll #schedule-day-reservations').count(),1,'Expanded reservation records share the table scroll area');
  await page.keyboard.press('Escape');await tableFirst(false);
  assert.equal(await page.locator('.schedule-panel > #schedule-day-reservations').count(),1,'Leaving full screen restores the ordinary record list position');
  await page.locator('[data-menu="Laboratórios"]').click();
  await page.locator('[data-tab="Consultar sala de aula"]').click();
  await page.waitForFunction(()=>document.querySelector('#classroom-refresh')||document.querySelector('#classroom-retry'));
  assert.equal(await page.locator('#classroom-retry').count(),0,'Classroom consultation must render without undefined lab reservation variables');
  assert.equal(await page.locator('.classroom-schedule table').count(),1);
  assert(await page.locator('.classroom-schedule').getByRole('button',{name:'Limpar filtros',exact:true}).isVisible());
  const classroomHeader=await page.evaluate(()=>{const toolbar=document.querySelector('.classroom-schedule .schedule-toolbar'),periods=document.querySelector('.classroom-schedule .schedule-period-buttons'),refresh=document.querySelector('#classroom-refresh');return {sameRow:toolbar.contains(periods),height:toolbar.getBoundingClientRect().height,periodY:periods.getBoundingClientRect().top+periods.getBoundingClientRect().height/2,refreshY:refresh.getBoundingClientRect().top+refresh.getBoundingClientRect().height/2,width:toolbar.getBoundingClientRect().width,tableWidth:document.querySelector('.classroom-schedule .schedule-scroll').getBoundingClientRect().width}});
  assert(classroomHeader.sameRow&&Math.abs(classroomHeader.periodY-classroomHeader.refreshY)<=2,'Classroom period buttons are beside Refresh');
  assert(classroomHeader.height<=28,'Classroom header uses about one third of the former two-row height: '+JSON.stringify(classroomHeader));
  assert(Math.abs(classroomHeader.width-classroomHeader.tableWidth)<=2,'The classroom header keeps the full available width');
  console.log('PASS: clear filters beside collapsed titles for courses, subjects, users, requests and schedule');
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
'''
            # A booked lesson supplies values for consultation highlighting filters.
            script = script.replace('await page.goto(BASE);', "await page.clock.install({time:new Date('2026-11-24T12:00:00')});await page.goto(BASE);")
            config = 'const PLAYWRIGHT=' + json.dumps(str(runtime / 'node_modules/playwright')) + ',BASE=' + json.dumps('http://127.0.0.1:' + str(server.server_port)) + ';\n'
            try:
                result = subprocess.run([str(runtime / 'bin/node.exe'), '-'], input=config + script, text=True, encoding='utf-8', capture_output=True, timeout=90)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            finally:
                server.shutdown();server.server_close();thread.join()
                app.store = previous
                app.sessions.clear();app.sessions.update(sessions)


if __name__ == '__main__': unittest.main()
