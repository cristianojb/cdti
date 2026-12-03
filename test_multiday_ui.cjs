const fs=require('fs'),vm=require('vm'),assert=require('assert');
const ctx=vm.createContext({kind:'semanal',state:{slots:['A','B','C','D'],semester:{start:'2026-08-03',end:'2026-12-19'}},weekdays:['Segunda','Terça','Quarta','Quinta','Sexta','Sábado','Domingo'],fmt:String,esc:String});
vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
ctx.sub={schedules:JSON.stringify([{weekday:1,slots:[1,2]},{weekday:2,slots:[3,4]}])};
let html=vm.runInContext('multiDayFields(sub)',ctx);assert(html.includes('Terça')&&html.includes('Quarta'));assert(html.includes('data-day-slot="1"')&&html.includes('data-day-slot="2"'));
vm.runInContext('multiDaySelections={1:{slots:[1],dates:[]},2:{slots:[3,4],dates:[]}}',ctx);assert.equal(vm.runInContext('multiDayPayload(sub).length',ctx),2);
vm.runInContext('multiDaySelections[1].slots=[]',ctx);assert.equal(vm.runInContext('multiDayPayload(sub).length',ctx),1);
ctx.kind='pontual';html=vm.runInContext('multiDayFields(sub)',ctx);assert(html.includes('data-day-date="1"')&&html.includes('data-day-date="2"'));
console.log('Vários dias: blocos simultâneos, tempos separados, datas por dia e envio selecionado OK');
