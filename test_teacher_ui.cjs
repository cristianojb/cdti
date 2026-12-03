const fs=require('fs'),vm=require('vm'),assert=require('assert');
const context=vm.createContext({document:{addEventListener:()=>{}},window:{addEventListener:()=>{}}});vm.runInContext(fs.readFileSync('teacher.js','utf8'),context);
const rows=[{id:1,subject:1,status:'Aprovada'},{id:3,subject:1,status:'Rejeitada'},{id:2,subject:2,status:'Pendente'}];
context.rows=rows;
assert.equal(vm.runInContext('latestSubjectStatus(rows,1)',context),'Aprovada');
assert.equal(vm.runInContext('requestReference(rows,1)',context),'Pedido R1 · Aprovada');
assert.equal(vm.runInContext("latestSubjectStatus(rows.filter(row=>row.id!==1),1)",context),'Rejeitada');
assert.equal(vm.runInContext("latestSubjectStatus(rows.map(row=>row.id===1?{...row,status:'Reserva desfeita'}:row),1)",context),'Rejeitada');
assert.equal(vm.runInContext('latestSubjectStatus(rows,99)',context),'Sem solicitação');
for(const [filter,status] of [['Aprovadas','Aprovada'],['Ainda não aprovadas','Pendente'],['Rejeitadas','Rejeitada']]){
 context.filter=filter;context.status=status;
 assert.equal(vm.runInContext('rows.filter(r=>requestMatchesFilter(r,filter)).length',context),1);
 assert.equal(vm.runInContext('rows.filter(r=>requestMatchesFilter(r,filter))[0].status',context),status);
}
assert.equal(vm.runInContext("rows.filter(r=>requestMatchesFilter(r,'Todas')).length",context),3);
assert.equal(vm.runInContext("subjectForForm('avulsa',[{id:1}],1)",context),undefined);
assert.equal(vm.runInContext("subjectForForm('pontual',[{id:1}],1).id",context),1);
context.subjects=[{id:10,weekday:0,slots:'[1]',schedules:JSON.stringify([{weekday:0,slots:[1]},{weekday:2,slots:[2]}])}];
vm.runInContext('selectedScheduleDay=2',context);assert.equal(vm.runInContext("subjectForForm('semanal',subjects,10).weekday",context),2);assert.equal(vm.runInContext("subjectForForm('pontual',subjects,10).slots",context),'[2]');
for(const [status,color] of [['Sem solicitação','neutral'],['Pendente','pending'],['Aprovada','approved'],['Rejeitada','rejected']]){context.status=status;assert.equal(vm.runInContext('requestIndicator(status)',context),color)}
console.log('UI: filtros, prioridade de aprovação e quatro indicadores de estado: OK');
