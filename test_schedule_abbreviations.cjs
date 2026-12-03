const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const context=vm.createContext({document:{addEventListener(){}},console,esc:value=>String(value??''),state:{user:{id:99},courses:[]},section:'Laboratórios',tab:'Consultar geral',requestCode:()=> 'R1'});
vm.runInContext(fs.readFileSync(__dirname+'/lab_schedule.js','utf8'),context);
const row={id:1,lab:7,slots:[2],title:'Disciplina Nome Completo',abbreviation:'DISC-ABR',course:'Curso Nome Completo',course_abbreviation:'CUR-ABR',professor:'Primeiro Meio Último',professor_abbreviation:'USUARIO-ABR',subject_semester:'4',kind:'semanal'};
for(const html of [context.classroomCell([row]),context.scheduleCell([row],7,2)]){
 assert(html.includes('USUARIO-ABR'),'Usar a abreviação cadastrada do usuário, sem recalcular primeiro/último nome.');
 assert(html.includes('DISC-ABR (CUR-ABR 4)'));
 assert(!html.includes('>Primeiro Último<'));
}
console.log('PASS: células de salas e laboratórios mostram abreviações cadastradas.');
