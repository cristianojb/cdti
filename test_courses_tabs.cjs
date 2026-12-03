const fs=require('fs'),vm=require('vm'),assert=require('assert');
const content={innerHTML:''};
const ctx=vm.createContext({state:{user:{id:3,role:'professor'},requests:[],courses:[{id:11,name:'ADS'}],subjects:[{id:10,name:'Algoritmos',semester:'1º semestre',period:'Manhã',course:11,professor:3},{id:20,name:'Privada de outro professor',semester:'2º semestre',period:'Noite',course:11,professor:8}]},section:'Cursos',tab:'Disciplinas',esc:String,iconPaths:{view:''},document:{querySelector:()=>content,querySelectorAll:()=>[]},render:()=>{}});
vm.runInContext(fs.readFileSync('teacher.js','utf8'),ctx);
vm.runInContext("function staff(){return ['admin','tecnico'].includes(state.user.role)}",ctx);
vm.runInContext(fs.readFileSync('app.js','utf8').split('\n').filter(l=>/^function (sidebarMenus|sectionTabs)\(/.test(l)).join('\n'),ctx);
for(const role of ['admin','tecnico','professor','coordenador']){ctx.state.user.role=role;const menus=vm.runInContext('sidebarMenus()',ctx);assert(menus.includes('Cursos'));assert(!menus.includes('Disciplinas'));assert.equal(JSON.stringify(vm.runInContext('sectionTabs()',ctx)),JSON.stringify(['Cursos','Disciplinas']))}
ctx.state.user.role='professor';vm.runInContext('teacherSubjects()',ctx);
assert(content.innerHTML.includes('<th>Disciplina</th><th>Semestre</th><th>Período</th><th>Curso</th>'));
assert(content.innerHTML.includes('<td>Algoritmos</td><td>1º semestre</td><td>Manhã</td><td>ADS</td>'));
assert(!content.innerHTML.includes('Privada de outro professor'));
vm.runInContext('openSubjectRequest(10)',ctx);assert.equal(ctx.section,'Cursos');assert.equal(ctx.tab,'Solicitar reserva');
console.log('Cursos/Disciplinas: abas, colunas separadas, leitura própria e fluxo R preservados: OK');
