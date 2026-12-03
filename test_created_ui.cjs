const fs=require('fs'),vm=require('vm'),assert=require('assert');
const ctx=vm.createContext({Intl,Date});vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
for(const raw of ['2026-10-23 17:50:40','2026-10-23T17:50:40Z','2026-10-23T14:50:40-03:00']){ctx.raw=raw;assert.equal(vm.runInContext('creationLabel(raw)',ctx),'Solicitado em 23/10/2026 às 14:50')}
ctx.raw='2026-10-24 01:30:00';assert.equal(vm.runInContext('creationLabel(raw)',ctx),'Solicitado em 23/10/2026 às 22:30');
for(const raw of [null,undefined,'','inválida']){ctx.raw=raw;assert.equal(vm.runInContext('creationLabel(raw)',ctx),'Data de criação indisponível')}
const content={innerHTML:''};ctx.document={querySelector:()=>content,querySelectorAll:()=>[]};ctx.esc=String;ctx.fmt=String;ctx.staff=()=>false;ctx.bindTeacherFilter=()=>{};ctx.bindRejections=()=>{};
ctx.state={user:{id:3,role:'professor'},slots:['07:10–08:00'],labs:[],requests:['semanal','pontual','avulsa'].map((kind,i)=>({id:i+1,subject:null,kind,title:kind,status:['Pendente','Aprovada','Rejeitada'][i],dates:['2026-11-01'],slots:[1],created:'2026-10-23 17:50:40'}))};ctx.tab='Pedidos de reserva';
vm.runInContext(fs.readFileSync('app.js','utf8').split('\n').find(l=>l.startsWith('function list()')),ctx);
for(const [filter,count] of [['Todas',3],['Aprovadas',1],['Ainda não aprovadas',1],['Rejeitadas',1]]){ctx.filter=filter;vm.runInContext('teacherFilter=filter;list()',ctx);assert.equal((content.innerHTML.match(/Solicitado em 23\/10\/2026 às 14:50/g)||[]).length,count)}
ctx.state.user.role='admin';ctx.staff=()=>true;ctx.tab='Reservas aprovadas';vm.runInContext('list()',ctx);assert.equal((content.innerHTML.match(/Solicitado em 23\/10\/2026 às 14:50/g)||[]).length,1);
console.log('Criação: fuso São Paulo, ausência de data e exibição nos três tipos/quatro filtros: OK');
