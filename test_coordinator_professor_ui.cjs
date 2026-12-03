const fs=require('fs'),vm=require('vm'),assert=require('assert');
const content={innerHTML:''},ctx=vm.createContext({document:{querySelector:selector=>['#app','#content'].includes(selector)?content:null,querySelectorAll:()=>[],addEventListener:()=>{}},window:{addEventListener:()=>{}},setTimeout,clearTimeout});
for(const file of ['admin.js','teacher.js','lab_schedule.js','app.js'])vm.runInContext(fs.readFileSync(file,'utf8').replace(/^init\(\);\s*$/m,''),ctx);
vm.runInContext(`state={user:{id:4,name:'Carla',role:'coordenador'},semester:{semester_id:1},courses:[{id:1,name:'ADS',coordinator:'Carla'}],subjects:[{id:1,name:'Minha aula',course:1,professor:4},{id:2,name:'Outro professor',course:1,professor:9}],requests:[{id:1,subject:1,status:'Aprovada'},{id:2,subject:1,status:'Rejeitada'}],coordinated_requests:[{id:3,subject:2,status:'Aprovada'},{id:4,subject:2,status:'Rejeitada'}]};section='Cursos';tab='Disciplinas';catalog()`,ctx);
assert(content.innerHTML.includes('data-subject-request="1"'),'Coordenador deve ter botão R nas próprias aulas');assert(content.innerHTML.includes('data-subject-view="1"'));assert(!content.innerHTML.includes('Outro professor'));assert(!content.innerHTML.includes('data-action="edit"'));
assert.match(content.innerHTML,/reservation-r" data-subject-request="1"/);
vm.runInContext("section='Coordenador';tab='Disciplinas';catalog()",ctx);assert(content.innerHTML.includes('Outro professor'));assert(content.innerHTML.includes('data-action="edit"'));
assert.match(content.innerHTML,/reservation-r" data-delegated-subject="2"/);
console.log('Coordenador: ações de professor em Cursos e gestão preservada em Coordenador OK');
