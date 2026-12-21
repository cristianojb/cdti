const fs=require('fs'),vm=require('vm'),assert=require('assert');
const appSource=fs.readFileSync('app.js','utf8');
const navigation=appSource.split('\n').filter(line=>/^(let refreshSequence|async function refreshView|async function changeSection|function changeSection|async function changeTab|function refreshVisibleData)/.test(line)).join('\n');
async function scenario(status,section,tab){
 const old={user:{id:3,role:'professor'},subjects:[{id:1,professor:3}],requests:[{id:9,subject:1,status:'Pendente'}]};
 const fresh={...old,requests:[{id:9,subject:1,status}]};
 const ctx=vm.createContext({document:{addEventListener(){}},classroomConsultActive:()=>false,coordinatorLabConsultActive:()=>false,state:old,section:'Reservas',tab:'Pedidos de reserva',staff:()=>false,api:async()=>fresh,notify:()=>{},renders:[]});
 vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
 vm.runInContext('function render(){renders.push(latestSubjectStatus(state.requests,1))}',ctx);
 vm.runInContext(navigation,ctx);
 if(tab)await ctx.changeTab(tab);else await ctx.changeSection(section);
 assert.equal(ctx.renders.at(-1),status,'A navegação precisa consultar o estado atual antes de renderizar');
 assert.equal(ctx.state.requests[0].status,status);
}
(async()=>{
 await scenario('Rejeitada','Disciplinas');
 await scenario('Aprovada','Disciplinas');
 await scenario('Rejeitada',null,'Pedidos de reserva');
 const waiting=[];
 const ctx=vm.createContext({document:{addEventListener(){}},classroomConsultActive:()=>false,coordinatorLabConsultActive:()=>false,state:{user:{id:3,role:'professor'},requests:[]},section:'Reservas',tab:'Pedidos de reserva',staff:()=>false,api:()=>new Promise(resolve=>waiting.push(resolve)),notify:()=>{},render:()=>{}});
 vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);vm.runInContext(navigation,ctx);
 const first=ctx.changeSection('Disciplinas');const second=ctx.changeTab('Visão geral');
 waiting[1]({user:{id:3,role:'professor'},requests:[{id:9,status:'Aprovada'}]});await second;
 waiting[0]({user:{id:3,role:'professor'},requests:[{id:9,status:'Pendente'}]});await first;
 assert.equal(ctx.state.requests[0].status,'Aprovada','Resposta antiga não pode sobrescrever atualização mais recente');
 ctx.section='Cursos';ctx.tab='Solicitar reserva';ctx.refreshVisibleData();assert.equal(waiting.length,2,'Retomar foco não deve interromper formulário');
 ctx.tab='Disciplinas';ctx.refreshVisibleData();assert.equal(waiting.length,3,'Retomar foco deve atualizar consulta');
 waiting[2]({user:{id:3,role:'professor'},requests:[{id:9,status:'Rejeitada'}]});
 await new Promise(resolve=>setImmediate(resolve));assert.equal(ctx.state.requests[0].status,'Rejeitada');
 console.log('Navegação: rejeição/aprovação de outra sessão aparecem sem reload ou logout: OK');
})().catch(e=>{console.error(e);process.exitCode=1});
