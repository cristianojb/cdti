const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const context=vm.createContext({document:{addEventListener(){}},console});
vm.runInContext(fs.readFileSync(__dirname+'/lab_schedule.js','utf8'),context);
const input={rooms:['307','308'],classes:[
 {id:185,room:'307',title:'Gestão Ambiental Aplicada',course:'GPI',slots:[9]},
 {id:186,room:'307',title:'Gestão da Cadeia de Suprimentos',course:'GPI',slots:[9,10,11]},
 {id:187,room:'307',title:'Outra aula',course:'ADS',slots:[8,9]},
 {id:188,room:'308',title:'Aula em outra sala',course:'ADS',slots:[9]}
]};
const reservations={labs:[{id:7,name:'Laboratório 307',abbreviation:'307'}],reservations:[
 {id:169,lab:7,title:'Gestão da Cadeia de Suprimentos',course:'GPI',slots:[9,10,11]}
]};
const original=JSON.stringify(input);
const result=JSON.parse(JSON.stringify(context.mergeClassroomReservations(input,reservations)));
assert.equal(result.classes.filter(row=>row.room==='307'&&row.slots.includes(9)).length,1,'Só a reserva deve aparecer no tempo ocupado, mesmo com outra disciplina/curso.');
assert.equal(result.classes.find(row=>row.room==='307'&&row.slots.includes(9)).id,'reservation-169');
assert.deepEqual(result.classes.find(row=>row.id===187).slots,[8],'Tempos sem reserva devem manter a aula da turma.');
assert.deepEqual(result.classes.find(row=>row.id===188).slots,[9],'Outra sala não pode ser afetada.');
assert.equal(JSON.stringify(input),original,'A grade original não pode ser alterada.');
const combined=context.combinedConsultData(reservations,input,[{id:7,name:'Laboratório 307',abbreviation:'307',is_classroom:false}],[],'all');
assert.equal(combined.reservations.filter(row=>row.lab===7&&row.slots.includes(9)).length,1,'A consulta unificada também deve mostrar somente a reserva.');
const empty=JSON.parse(JSON.stringify(context.mergeClassroomReservations(input,{...reservations,reservations:[]})));
assert.deepEqual(empty.classes,input.classes,'Sem reservas, as aulas da turma permanecem.');
const unexpected=context.mergeClassroomReservations(input,{...reservations,reservations:[...reservations.reservations,{id:170,lab:7,title:'Outra reserva',slots:[9]}]});
assert.equal(unexpected.classes.filter(row=>String(row.id).startsWith('reservation-')&&row.slots.includes(9)).length,2,'Esta prioridade não pode esconder um conflito entre duas reservas aprovadas.');
console.log('PASS: reserva tem prioridade na grade, preservando tempos livres, outras salas e dados originais.');
