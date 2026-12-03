// Cenário capturado por leitura da API principal em 23/10/2026, sem dados de senha.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const rows=JSON.parse(fs.readFileSync('fixtures/status-multiple.json','utf8'));
const ctx=vm.createContext({rows,document:{addEventListener:()=>{}},window:{addEventListener:()=>{}}});vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
assert.equal(vm.runInContext('latestSubjectRequest(rows,1).id',ctx),4);
assert.equal(vm.runInContext('latestSubjectStatus(rows,1)',ctx),'Aprovada');
assert.equal(vm.runInContext("rows.find(r=>r.id===1).status",ctx),'Rejeitada');
assert.equal(vm.runInContext('requestReference(rows,1)',ctx),'Pedido R4 · Aprovada');
assert.equal(vm.runInContext('requestCounts(rows,1)',ctx),'1 aprovada · 1 rejeitada');
assert.equal(vm.runInContext('requestCounts(rows,2)',ctx),'1 pendente · 1 aprovada');
assert.equal(vm.runInContext('latestSubjectStatus(rows,3)',ctx),'Pendente');
const titlesBefore=JSON.stringify(rows);
for(const row of rows){ctx.row=row;const title=vm.runInContext('displayRequestTitle(row)',ctx);if(row.title.startsWith('[DEMONSTRAÇÃO]'))assert(!/\b(Pendente|Aprovada|Rejeitada)\b/i.test(title));else assert.equal(title,row.title)}
assert.equal(JSON.stringify(rows),titlesBefore,'Exibição não deve alterar registros');
ctx.row={title:'Atividade real — Pendente',status:'Rejeitada'};assert.equal(vm.runInContext('displayRequestTitle(row)',ctx),'Atividade real — Pendente');
ctx.changed=rows.map(r=>r.id===1?{...r,status:'Pendente'}:r);assert.equal(vm.runInContext('latestSubjectStatus(changed,1)',ctx),'Aprovada','Decisão de pedido antigo não troca o R do pedido novo');
ctx.changed=[...rows,{id:8,subject:1,status:'Pendente',created:'2026-10-23 18:59:00'}];assert.equal(vm.runInContext('latestSubjectStatus(changed,1)',ctx),'Aprovada');assert.equal(vm.runInContext('requestCounts(changed,1)',ctx),'1 pendente · 1 aprovada · 1 rejeitada');
ctx.changed=rows.map(r=>r.id===7?{...r,status:'Rejeitada'}:r);assert.equal(vm.runInContext('requestReference(changed,3)',ctx),'Pedido R7 · Rejeitada');
console.log('Cenário real: #1 rejeitado e #4 aprovado, títulos neutros, contagem sem ocultar pendentes: OK');
