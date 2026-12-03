const fs=require('fs'),vm=require('vm'),assert=require('assert');
const content={innerHTML:''};
const ctx=vm.createContext({state:{user:{id:4,name:'Carla',role:'coordenador'},courses:[{id:1,name:'Coordeno',coordinator:'Carla'},{id:2,name:'Leciono',coordinator:'Outro'},{id:3,name:'Ambos',coordinator:'Carla'}],subjects:[{id:1,name:'Outra docente',course:1,professor:7},{id:2,name:'Minha aula',course:2,professor:4},{id:3,name:'Minha coordenada',course:3,professor:4}]},section:'Cursos',tab:'Cursos',esc:String,staff:()=>false,isTeacher:()=>false,document:{querySelector:()=>content,querySelectorAll:()=>[]}});
vm.runInContext(fs.readFileSync('admin.js','utf8'),ctx);
vm.runInContext(fs.readFileSync('app.js','utf8').split('\n').filter(l=>/^function (sidebarMenus|sectionTabs)\(/.test(l)).join('\n'),ctx);
assert.deepEqual(Array.from(vm.runInContext('sidebarMenus()',ctx)),['Reservas','Cursos','Coordenador','Laboratórios']);
vm.runInContext('adminCatalog()',ctx);assert(!content.innerHTML.includes('<td>Coordeno'));assert(content.innerHTML.includes('Leciono'));assert(content.innerHTML.includes('Ambos'));assert(!content.innerHTML.includes('data-action="edit"'));
ctx.tab='Disciplinas';vm.runInContext('adminCatalog()',ctx);assert(!content.innerHTML.includes('Outra docente'));assert(content.innerHTML.includes('Minha aula'));assert(!content.innerHTML.includes('data-action="edit"'));
ctx.section='Coordenador';ctx.tab='Cursos';assert.deepEqual(Array.from(vm.runInContext('sectionTabs()',ctx)),['Cursos','Disciplinas']);vm.runInContext('adminCatalog()',ctx);assert(content.innerHTML.includes('Coordeno'));assert(!content.innerHTML.includes('<td>Leciono'));assert(content.innerHTML.includes('data-action="edit"'));
ctx.tab='Disciplinas';vm.runInContext('adminCatalog()',ctx);assert(content.innerHTML.includes('Outra docente'));assert(!content.innerHTML.includes('Minha aula'));assert(content.innerHTML.includes('Minha coordenada'));
for(const role of ['professor','tecnico','admin']){ctx.state.user.role=role;assert(!vm.runInContext('sidebarMenus()',ctx).includes('Coordenador'))}
console.log('Separação Cursos/Coordenador: escopo, abas e edição OK');
