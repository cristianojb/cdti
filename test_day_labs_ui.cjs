const fs=require('fs'),vm=require('vm'),assert=require('assert');
const elements={'#separate-labs8':{checked:true},'#lab8-day1':{value:'1'},'#lab8-day2':{value:'2'}};
const ctx=vm.createContext({state:{requests:[{id:8,schedule_details:[{weekday:1},{weekday:2}]}],labs:[{id:1,name:'106',capacity:30},{id:2,name:'206',capacity:30}]},weekdays:['Seg','Ter','Qua','Qui','Sex','Sab','Dom'],esc:String,document:{querySelector:key=>elements[key]}});vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
assert.equal(JSON.stringify(vm.runInContext('approvalPayload(8)',ctx)),JSON.stringify({id:8,allocations:[{weekday:1,lab:1},{weekday:2,lab:2}]}));
ctx.r={id:8,status:'Aprovada',lab:1,schedule_details:[{weekday:1,lab:1},{weekday:2,lab:2}]};let html=vm.runInContext('requestLabLabel(r)',ctx);assert(html.includes('Ter')&&html.includes('106')&&html.includes('Qua')&&html.includes('206'));
html=vm.runInContext('approvalLabFields(r)',ctx);assert(html.includes('Definir um laboratório para cada dia'));assert(html.includes('lab8-day1')&&html.includes('lab8-day2'));
console.log('Laboratórios por dia: opção, alocações e exibição OK');
