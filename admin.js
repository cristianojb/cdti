function coursePeriods(course){const periods=course?.periods;return (typeof periods==='string'?JSON.parse(periods):periods)|| (course?.period?[course.period]:[])}
function coursePeriodFields(course){const values=coursePeriods(course);return `<fieldset data-course-periods><legend>Períodos</legend><div class="slots">${['Manhã','Tarde','Noite'].map(period=>`<label class="slot"><input type="checkbox" name="periods" value="${period}" ${values.includes(period)?'checked':''}>${period}</label>`).join('')}</div></fieldset>`}

function courseRooms(course){
 return course.room_assignments?JSON.parse(course.room_assignments):{unit:course.name==='Engenharia de Produção'?'ano':'semestre',periods:{}};
}

function courseRoomSlots(rooms,period){
 const count=rooms.unit==='ano'?5:6;
 return Array.from({length:count},(_,index)=>({
  stage:`${index+1}º ${rooms.unit}`,room:rooms.periods[period]?.[index]??''
 }));
}

function courseRoomLabel(room){
 return !room?'Sem sala':/^\d+$/.test(room)?'Sala '+room:room;
}

function courseRoomDetails(course){
 if(!Object.hasOwn(course,'room_assignments'))return '<p>Cadastro de salas indisponível.</p>';
 const rooms=courseRooms(course);
 return coursePeriods(course).map(period=>`<div class="course-room-group"><strong>${esc(period)}</strong><dl class="course-room-grid">${courseRoomSlots(rooms,period).map(({stage,room})=>detailRow(stage,courseRoomLabel(room))).join('')}</dl></div>`).join('')||'<p>Período não definido.</p>';
}

function courseRoomEditor(course){
 if(!Object.hasOwn(course,'room_assignments'))return '';
 const rooms=courseRooms(course),periods=coursePeriods(course);
 return `<div class="course-room-editor"><h3>Salas por turma</h3>${['Manhã','Tarde','Noite'].map(period=>`<fieldset data-course-room-period="${period}" ${periods.includes(period)?'':'hidden disabled'}><legend>${period}</legend><div class="course-room-grid">${courseRoomSlots(rooms,period).map(({stage,room})=>`<label>${stage}${courseRoomChoice(period,room)}</label>`).join('')}</div></fieldset>`).join('')}</div>`;
}
function registeredSpaceLabel(space){return String(space.abbreviation||space.name).replace(/^(?:Sala|Laborat[oó]rio)\s+(?=\d+$)/i,'').trim()}
function courseRoomChoice(period,room){
 if(!Array.isArray(state.spaces))return `<input name="room-${period}" value="${esc(room)}" maxlength="60" placeholder="Sem sala">`;
 const spaces=state.spaces.filter(space=>space.active!==0).sort((a,b)=>compareOptionLabels(registeredSpaceLabel(a),registeredSpaceLabel(b)));
 return `<select name="room-${period}"><option value="">Sem sala</option>${spaces.map(space=>{const value=registeredSpaceLabel(space);return `<option value="${esc(value)}" ${space.is_incomplete?'style="color:#d93025"':''} ${value===room?'selected':''}>${esc(value)} · ${space.is_classroom?'Sala de aula':'Laboratório'}${space.is_incomplete?' (Falta preencher: tipo)':''}</option>`}).join('')}</select>`;
}

function bindCourseRoomEditor(dialog){
 if(!dialog.querySelector('.course-room-editor'))return;
 dialog.querySelector('[data-course-periods]').addEventListener('change',()=>{
  const selected=new Set(new FormData(dialog.querySelector('form')).getAll('periods'));
  dialog.querySelectorAll('[data-course-room-period]').forEach(group=>{
   group.hidden=group.disabled=!selected.has(group.dataset.courseRoomPeriod);
  });
 });
}
const courseFiltersByView=new Map();
function currentCourseFilters(){
 const key=state.user.id+':'+section+':'+state.semester.semester_id;
 if(!courseFiltersByView.has(key))courseFiltersByView.set(key,{open:false,values:{}});
 return courseFiltersByView.get(key);
}
function filterCourseRows(rows){
 const values=currentCourseFilters().values;
 return rows.filter(course=>(!values.period||coursePeriods(course).includes(values.period))&&(!values.coordinator||(course.coordinator||'none')===values.coordinator));
}
function courseFilterControl(rows){
 const filters=currentCourseFilters();
 const periods=['Manhã','Tarde','Noite'].filter(period=>rows.some(course=>coursePeriods(course).includes(period)));
 const coordinators=[...new Set(rows.map(course=>course.coordinator||'none'))].map(value=>[value,value==='none'?'Coordenador não definido':value]).sort((a,b)=>a[1].localeCompare(b[1],'pt-BR',{sensitivity:'base'}));
 const field=(key,label,options)=>`<label>${label}<select id="course-filter-${key}" data-course-filter="${key}"><option value="">Todos</option>${options.map(([value,text])=>`<option value="${esc(value)}" ${filters.values[key]===value?'selected':''}>${esc(text)}</option>`).join('')}</select></label>`;
 return `<details class="reservation-filters" id="course-filters" ${filters.open?'open':''}><summary>Filtros<button type="button" class="secondary filter-clear-button" id="clear-course-filters">Limpar filtros</button></summary><div class="reservation-filter-fields">${adminSemesterFilterField('courses')}${field('period','Período',periods.map(value=>[value,value]))}${field('coordinator','Coordenador',coordinators)}</div></details>`;
}
function bindCourseFilters(renderList){
 bindAdminSemesterFilters();
 const panel=document.querySelector('#course-filters');if(!panel)return;
 const filters=currentCourseFilters();panel.ontoggle=()=>filters.open=panel.open;
 panel.querySelectorAll('[data-course-filter]').forEach(select=>select.onchange=()=>{filters.values[select.dataset.courseFilter]=select.value;filters.open=true;preserveFilterPosition(renderList)});
 panel.querySelector('#clear-course-filters').onclick=event=>{event.preventDefault();event.stopPropagation();filters.values={};filters.open=panel.open;preserveFilterPosition(renderList)};
}
function readOnlyCourses(){
 const allRows=state.courses,rows=filterCourseRows(allRows);
 document.querySelector('#content').innerHTML=`<section class="panel"><h2>Cursos</h2>${courseFilterControl(allRows)}<div style="overflow:auto"><table class="table"><thead><tr><th>Curso</th><th>Sigla</th><th>Coordenador</th><th>Salas por turma</th></tr></thead><tbody>${rows.map(course=>`<tr><td>${esc(course.name)}</td><td>${esc(course.abbreviation||'Não informada')}</td><td>${esc(course.coordinator||'Não definido')}</td><td><details><summary>Ver salas</summary>${courseRoomDetails(course)}</details></td></tr>`).join('')}</tbody></table></div>${rows.length?'':'<p>Nenhum curso encontrado com esses filtros.</p>'}</section>`;
 bindCourseFilters(readOnlyCourses);
}
const userFiltersByUser=new Map();
function currentUserFilters(){
 const key=state.user.id;
 if(!userFiltersByUser.has(key))userFiltersByUser.set(key,{open:false,values:{}});
 return userFiltersByUser.get(key);
}
function userCourseIds(user){
 const ids=new Set(state.subjects.filter(subject=>subject.professor===user.id).map(subject=>subject.course));
 if(user.role==='coordenador')state.courses.filter(course=>course.coordinator_id===user.id).forEach(course=>ids.add(course.id));
 return ids;
}
function filterUserRows(rows){
 const values=currentUserFilters().values;
 return rows.filter(user=>(!values.role||user.role===values.role)&&(!values.semester||state.user.role==='admin'||user.semester_id===+values.semester)&&(!values.course||userCourseIds(user).has(+values.course)));
}
function userFilterControl(rows){
 const filters=currentUserFilters(),roles=[...new Set(rows.map(user=>user.role))];
 const courses=[...state.courses].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR',{numeric:true,sensitivity:'base'}));
 const field=(key,label,options)=>`<label>${label}<select id="user-filter-${key}" data-user-filter="${key}"><option value="">Todos</option>${options.map(([value,text])=>`<option value="${esc(value)}" ${filters.values[key]===String(value)?'selected':''}>${esc(text)}</option>`).join('')}</select></label>`;
 return `<details class="reservation-filters" id="user-filters" ${filters.open?'open':''}><summary>Filtros<button type="button" class="secondary filter-clear-button" id="clear-user-filters">Limpar filtros</button></summary><div class="reservation-filter-fields">${adminSemesterFilterField('users')}${field('role','Tipo',sortOptions(roles.map(role=>[role,roleName[role]])))}${state.user.role==='admin'?'':field('semester','Semestre vigente',[[state.semester.semester_id,state.semester.name]])}${field('course','Curso',courses.map(course=>[course.id,course.name]))}</div></details>`;
}
function bindUserFilters(){
 bindAdminSemesterFilters();
 const panel=document.querySelector('#user-filters');if(!panel)return;
 const filters=currentUserFilters();panel.ontoggle=()=>filters.open=panel.open;
 panel.querySelectorAll('[data-user-filter]').forEach(select=>select.onchange=()=>{filters.values[select.dataset.userFilter]=select.value;filters.open=true;preserveFilterPosition(adminCatalog)});
 panel.querySelector('#clear-user-filters').onclick=event=>{event.preventDefault();event.stopPropagation();filters.values={};filters.open=panel.open;preserveFilterPosition(adminCatalog)};
}
function hasSemesterMembership(entity,row){return ['courses','subjects'].includes(entity)||(entity==='users'&&['professor','coordenador','funcionario'].includes(row.role))}
function semesterMembershipLabel(row){return state.semesters?.find(semester=>semester.id===row.semester_id)?.name||'Não informado'}
function semesterMembershipFields(id=state.semester.semester_id){if(!staff())return '';const name=state.semesters?.find(semester=>semester.id===id)?.name||'Não informado';return `<div data-semester-memberships><label>Semestre vigente<input type="text" value="${esc(name)}" readonly></label></div>`}
const adminEntities={'Usuários':'users','Disciplinas':'subjects','Cursos':'courses','Laboratórios':'labs'};
function adminScheduleRow(schedule,index){return `<fieldset data-schedule-index="${index}"><legend>Horário ${index+1}</legend>${selectField('Dia da semana','weekday_'+index,schedule.weekday,weekdays.map((d,i)=>[i,d]))}<div class="slots">${state.slots.map((time,i)=>`<label class="slot"><input name="slots_${index}" type="checkbox" value="${i+1}" ${schedule.slots.includes(i+1)?'checked':''}>${time}</label>`).join('')}</div><button type="button" class="secondary" data-remove-edit-schedule>Remover horário</button></fieldset>`}
function adminScheduleFields(subject){return '<h3>Dias e tempos de aula</h3><div data-edit-schedules>'+subjectSchedules(subject).map(adminScheduleRow).join('')+'</div><button type="button" class="secondary" data-add-edit-schedule>Adicionar horário</button><p><small>Alterações incompatíveis com reservas existentes serão apresentadas para confirmação ao salvar.</small></p>'}
function bindSubjectScheduleEditor(dialog){
 const list=dialog.querySelector('[data-edit-schedules]'),add=dialog.querySelector('[data-add-edit-schedule]');
 let nextIndex=list.querySelectorAll('[data-schedule-index]').length;
 const refresh=()=>{
  const rows=[...list.querySelectorAll('[data-schedule-index]')];
  const days=rows.map(row=>+row.querySelector('select').value);
  rows.forEach((row,index)=>{
   row.querySelector('legend').textContent='Horário '+(index+1);
   const select=row.querySelector('select');
   [...select.options].forEach(option=>option.disabled=option.value!==select.value&&days.includes(+option.value));
   select.onchange=refresh;
   row.querySelector('[data-remove-edit-schedule]').onclick=()=>{row.remove();refresh()};
  });
  add.disabled=rows.length>=7;
 };
 add.onclick=()=>{
  const used=[...list.querySelectorAll('select')].map(select=>+select.value);
  const day=weekdays.findIndex((_,index)=>!used.includes(index));
  if(day<0)return;
  list.insertAdjacentHTML('beforeend',adminScheduleRow({weekday:day,slots:[]},nextIndex++));
  bindSubjectPeriodEditor(dialog);refresh();
 };
 refresh();
}

const actionLabels={'add-subject':'Adicionar disciplina',view:'Ver detalhes',edit:'Editar',delete:'Excluir',cancel:'Cancelar disciplina',password:'Definir senha temporária'};
const iconPaths={cancel:'<path d="M5 5l14 14M19 5L5 19"/>','add-subject':'<path d="M12 5v14M5 12h14"/>',view:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',edit:'<path d="m15 5 4 4M4 20l5-1L21 7a2.8 2.8 0 0 0-4-4L5 15l-1 5Z"/>',delete:'<path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7"/>',password:'<circle cx="8" cy="8" r="5"/><path d="m12 12 9 9m-3-3 3-3m-6 0 3-3"/>'};
function coordinatesCourse(id){return state.user.role==='coordenador'&&state.courses.some(c=>c.id===id&&c.coordinator_id===state.user.id)}
function canEditAcademic(row,entity){return ['admin','tecnico'].includes(state.user.role)||(section==='Coordenador'&&coordinatesCourse(entity==='courses'?row.id:row.course))}
function adminActions(row,entity){const actions=state.user.role==='admin'?['view','edit','delete',...(entity==='users'?['password']:[])]:state.user.role==='tecnico'&&entity==='users'&&hasSemesterMembership('users',row)?['view','edit','delete','password']:['view',...(canEditAcademic(row,entity)?['edit']:[])];if(entity==='subjects'&&row.schedule_status==='Cancelada')actions.splice(0,actions.length,'view');if(entity==='subjects'&&row.schedule_status!=='Cancelada'&&state.user.role==='admin')actions.push('cancel');if(row.active===0)actions.splice(0,actions.length,...(entity==='subjects'&&row.schedule_status==='Horários pendentes'&&state.user.role==='admin'?['view','edit','cancel']:['view']));if(row.active!==0&&state.user.role==='admin'&&entity==='courses')actions.splice(actions.indexOf('delete'),0,'add-subject');return `<div class="row-actions">${actions.map(action=>`<button type="button" class="icon-button ${action==='delete'?'danger':''}" data-action="${action}" data-id="${row.id}" title="${actionLabels[action]}" aria-label="${actionLabels[action]}: ${esc(row.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths[action]}</svg></button>`).join('')}${delegatedRequestButton(row,entity)}</div>${entity==='subjects'&&state.user.role==='tecnico'?subjectRequestSummary(state.requests,row.id):''}`}
function academicRows(entity){
 if(entity==='labs'&&state.spaces)return state.spaces.filter(space=>state.user.role==='admin'||space.active!==0);
 if(entity==='labs')return state.labs[0]&&!Object.hasOwn(state.labs[0],'display_order')
  ?sortedLabs(state.user.role==='admin')
  :state.labs.filter(lab=>state.user.role==='admin'||lab.active!==0);
 if(entity==='users'&&state.user.role==='tecnico')return state.users.filter(u=>u.active!==0&&hasSemesterMembership('users',u));
 if(state.user.role!=='coordenador'||!['courses','subjects'].includes(entity))return state[entity];
 if(section==='Coordenador')return state[entity].filter(row=>coordinatesCourse(entity==='courses'?row.id:row.course));
 const ownSubjects=state.subjects.filter(subject=>subject.professor===state.user.id);
 return entity==='subjects'?ownSubjects:state.courses.filter(course=>ownSubjects.some(subject=>subject.course===course.id));
}
function labOrderControls(lab,index,count){
 if(!staff()||!Object.hasOwn(lab,'display_order')||lab.active===0||(lab.semester_id??state.view_semester_id)!==state.semester.semester_id)return '';
 return `<span class="lab-order-controls">${[['up','↑','Subir',index===0],['down','↓','Descer',index===count-1]].map(([direction,arrow,label,disabled])=>
  `<button type="button" class="icon-button" id="lab-move-${direction}-${lab.id}" data-lab-move="${direction}" data-lab-id="${lab.id}" aria-label="${label} ${esc(lab.name)}" title="${label} ${esc(lab.name)}" ${disabled?'disabled':''}>${arrow}</button>`
 ).join('')}</span>`;
}

function bindLabOrderControls(){
 const buttons=[...document.querySelectorAll('[data-lab-move]')];
 buttons.forEach(button=>button.onclick=async()=>{
  const semester=state.view_semester_id;
  const renderedTable=button.closest('table');
  if(renderedTable.getAttribute('aria-busy')==='true')return;
  renderedTable.setAttribute('aria-busy','true');
  try{
   await preserveFilterPosition(async()=>{
    await api('admin',{entity:'labs',action:'move',id:Number(button.dataset.labId),direction:button.dataset.labMove});
    if(section==='Laboratórios'&&tab==='Laboratórios'&&state.view_semester_id===semester&&renderedTable.isConnected)await refreshView();
   });
  }catch(error){notify(error.message);}
  finally{renderedTable.removeAttribute('aria-busy');}
 });
}
function adminCatalog(){const area=['Cursos','Coordenador'].includes(section)?tab:section,entity=adminEntities[area], allRows=academicRows(entity),rows=entity==='subjects'?filterSubjectRows(allRows):entity==='users'?filterUserRows(allRows):entity==='courses'?filterCourseRows(allRows):allRows;const headings={users:['Nome','Abreviação','Usuário','Tipo'],subjects:['Disciplina','Semestre/Ano','Período','Curso'],courses:['Curso','Sigla','Coordenador'],labs:['Identificação','Abreviação','Classificação']};const name=r=>r.name+(entity==='subjects'&&r.schedule_status&&r.schedule_status!=='Ativa'?' · '+r.schedule_status:'')+(r.active===0?' · '+(state.semesters?.find(semester=>semester.id===r.semester_id)?.name||'')+' · Inativo':'');const cells=r=>entity==='users'?[name(r),r.abbreviation||'—',r.login,(r.batch_pending&1)?'Tipo não definido':roleName[r.role]]:entity==='subjects'?[name(r),r.semester||'Não informado',r.period||'Não informado',state.courses.find(c=>c.id===r.course)?.name]:entity==='courses'?[name(r)+(section==='Coordenador'&&coordinatesCourse(r.id)?' · Você coordena':''),r.abbreviation||'Não informada',r.coordinator]:[name(r),r.abbreviation,r.is_classroom?'Sala de aula':r.category||'Não informada'];document.querySelector('#content').innerHTML=`<section class="panel">${entity==='labs'?`<div class="lab-catalog-heading"><h2>Laboratórios e Salas de Aula</h2>${staff()&&(state.user.role!=='admin'||adminSelectedSemester().id===state.semester.semester_id)?'<div class="space-create-actions"><button type="button" id="create-lab">Criar laboratório</button>'+ (state.spaces?'<button type="button" id="create-classroom">Criar sala de aula</button>':'')+'</div>':''}</div>`:`<h2>${area}</h2>`}${entity==='subjects'?subjectFilterControl(allRows):entity==='users'&&staff()?userFilterControl(allRows):entity==='courses'?courseFilterControl(allRows):entity==='labs'&&state.user.role==='admin'?`<details class="reservation-filters" id="lab-filters"><summary>Filtros</summary><div class="reservation-filter-fields">${adminSemesterFilterField('labs')}</div></details>`:''}<div class="catalog-instructions"><p>${state.user.role==='coordenador'&&section==='Cursos'?'Consulte os cursos e disciplinas em que você leciona. Para gerenciar sua coordenação, use o menu Coordenador.':'Consulte os detalhes ou use as ações para gerenciar cada registro.'}</p>${entity==='users'&&staff()?'<button type="button" id="create-new-user">Criar novo usuário</button>':''}</div><div style="overflow:auto"><table class="table"><thead><tr>${headings[entity].map(h=>`<th>${h}</th>`).join('')}<th class="actions-heading">Ações</th></tr></thead><tbody>${rows.map((r,index)=>`<tr>${cells(r).map((v,column)=>`<td>${entity==='labs'&&column===0?labOrderControls(r,index,rows.length):''}${column===0&&r.is_incomplete?`<span class="space-incomplete">${esc(v)} <small>(Falta preencher: ${esc((r.missing_fields||['tipo']).join(', '))})</small></span>`:esc(v)}</td>`).join('')}<td>${adminActions(r,entity)}</td></tr>`).join('')}</tbody></table></div>${rows.length?'':['subjects','users','courses'].includes(entity)&&allRows.length?'<p>Nenhum registro encontrado com esses filtros.</p>':'<p>Nenhum registro encontrado.</p>'}</section>`;document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>b.dataset.action==='add-subject'?addSubjectDialog(+b.dataset.id):adminDialog(entity,+b.dataset.id,b.dataset.action));document.querySelectorAll('[data-delegated-subject]').forEach(b=>b.onclick=()=>openDelegatedSubjectRequest(+b.dataset.delegatedSubject));const createUser=document.querySelector('#create-new-user');if(createUser)createUser.onclick=()=>changeTab('Criar usuário');const createLab=document.querySelector('#create-lab');if(createLab)createLab.onclick=()=>createLabDialog();const createClassroom=document.querySelector('#create-classroom');if(createClassroom)createClassroom.onclick=()=>createLabDialog(true);if(entity==='labs')bindLabOrderControls();if(entity==='subjects')bindSubjectFilters(adminCatalog);if(entity==='users'&&staff())bindUserFilters();if(entity==='courses')bindCourseFilters(adminCatalog);bindAdminSemesterFilters()}
function detailRow(label,value){return `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`}

function labColorField(color){
 return `<div class="lab-color-fields"><label>Cor do nome na tabela<input name="color" type="color" value="${esc(color||'#00b0f0')}"></label></div>`;
}

function labColorLabel(color){
 return color?`<span class="lab-color-label"><span aria-hidden="true" style="background-color:${esc(color)}"></span> ${esc(color.toUpperCase())}</span>`:'Cor ainda não definida';
}

function labTypeField(value){
 const types=(state.lab_types||[]).map(type=>[type.name,type.name]);
 const selected=types.some(([name])=>name===value)?value:'';
 return selectField('Tipo de laboratório','category',selected,[['','Não informado'],...types],false);
}

function labTypesView(){
 if(state.user.role!=='admin')return;
 const types=[...state.lab_types].sort((a,b)=>compareOptionLabels(a.name,b.name));
 const content=document.querySelector('#content');
 content.innerHTML=`<section class="panel"><div class="lab-catalog-heading"><h2>Tipos de laboratório</h2><button type="button" id="create-lab-type">Criar tipo de laboratório</button></div><div style="overflow:auto"><table class="table"><thead><tr><th>Tipo de laboratório</th><th>Cor</th><th class="actions-heading">Ações</th></tr></thead><tbody>${types.map(type=>`<tr><td>${esc(type.name)}</td><td>${labColorLabel(type.color)}</td><td><div class="row-actions">${['view','edit','delete'].map(action=>`<button type="button" class="icon-button ${action==='delete'?'danger':''}" data-lab-type-action="${action}" data-lab-type-id="${type.id}" title="${actionLabels[action]}" aria-label="${actionLabels[action]}: ${esc(type.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths[action]}</svg></button>`).join('')}</div></td></tr>`).join('')}</tbody></table></div>${types.length?'':'<p>Nenhum tipo de laboratório cadastrado.</p>'}</section>`;
 content.querySelector('#create-lab-type').onclick=()=>labTypeDialog('create');
 content.querySelectorAll('[data-lab-type-action]').forEach(button=>{
  button.onclick=()=>labTypeDialog(button.dataset.labTypeAction,types.find(type=>type.id===Number(button.dataset.labTypeId)));
 });
}

async function labTypeDialog(action,type){
 if(action==='view'){
  try{type=await api('admin',{entity:'lab_types',action,id:type.id});}
  catch(error){notify(error.message);return;}
 }
 const title={create:'Criar tipo de laboratório',view:'Detalhes do tipo de laboratório',edit:'Editar tipo de laboratório',delete:'Excluir tipo de laboratório'}[action];
 const fields=action==='view'
  ?`<dl class="record-details">${detailRow('Nome',type.name)}<div><dt>Cor</dt><dd>${labColorLabel(type.color)}</dd></div>${detailRow('É sala de aula',type.is_classroom?'Sim':'Não')}${detailRow('Laboratórios vinculados',type.lab_count)}</dl>`
  :action==='delete'? `<p>Deseja excluir o tipo <strong>${esc(type.name)}</strong>?</p>`
  :inputField('Nome do tipo de laboratório','name',type?.name||'','text','maxlength="120"')+labColorField(type?.color)+`<label><input type="checkbox" name="is_classroom" ${type?.is_classroom?'checked':''}> É sala de aula</label>`;
 const submitLabel={create:'Criar tipo',edit:'Salvar alterações',delete:'Confirmar exclusão'}[action];
 const dialog=document.createElement('dialog');
 dialog.className='admin-dialog';
 dialog.innerHTML=`<form><div class="modal-heading"><h2>${title}</h2><button type="button" class="icon-button close-dialog" aria-label="Fechar">×</button></div>${fields}<div data-lab-type-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary close-dialog">${action==='view'?'Fechar':'Cancelar'}</button>${submitLabel?`<button type="submit" class="${action==='delete'?'delete-button':''}">${submitLabel}</button>`:''}</div></form>`;
 document.body.append(dialog);
 dialog.querySelectorAll('.close-dialog').forEach(button=>button.onclick=()=>dialog.close());
 dialog.addEventListener('close',()=>dialog.remove());
 dialog.querySelector('form').onsubmit=async event=>{
  event.preventDefault();
  if(action==='view'||(action==='edit'&&!window.confirm('Você deseja realmente salvar as alterações?')))return;
  const button=event.submitter;
  button.disabled=true;
  try{
   const data=Object.fromEntries(new FormData(event.target));
   await api('admin',{...data,is_classroom:event.target.elements.is_classroom?.checked||false,entity:'lab_types',action,id:type?.id,confirmed:['delete','cancel'].includes(action)});
   state=await api('state');
   dialog.close();
   render();
   notify({create:'Tipo de laboratório criado.',edit:'Tipo de laboratório atualizado.',delete:'Tipo de laboratório excluído.'}[action]);
  }catch(error){
   dialog.querySelector('[data-lab-type-error]').innerHTML=`<div class="error">${esc(error.message)}</div>`;
   button.disabled=false;
  }
 };
 dialog.showModal();
}

function createLabDialog(isClassroom=false){
 if(!staff())return;
 if(isClassroom&&!state.spaces)return notify('Reinicie o sistema para ativar o cadastro de salas de aula.');
 const createLabel=isClassroom?'Criar sala de aula':'Criar laboratório';
 document.querySelector('#create-lab-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='create-lab-dialog';dialog.className='admin-dialog';
 dialog.innerHTML=`<form><div class="modal-heading"><h2>${createLabel}</h2><button type="button" class="icon-button close-dialog" aria-label="Fechar">×</button></div>${inputField(isClassroom?'Identificação da sala de aula':'Identificação do laboratório','name','','text','maxlength="120"')}${inputField('Abreviação','abbreviation','','text','maxlength="120"')}${isClassroom?'':labTypeField('Laboratório geral')}<label>Capacidade (lugares)<input name="capacity" type="number" min="1" max="10000" step="1" value="${isClassroom?'':30}" ${isClassroom?'':'required'}></label><div id="create-lab-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary close-dialog">Cancelar</button><button type="button" class="secondary" id="create-labs-batch">${isClassroom?'Criar em lote':'Criar laboratórios em lote'}</button><button type="submit">${createLabel}</button></div></form>`;
 document.body.append(dialog);dialog.querySelectorAll('.close-dialog').forEach(button=>button.onclick=()=>dialog.close());dialog.querySelector('#create-labs-batch').onclick=()=>{dialog.close();createLabsBatchDialog(isClassroom)};dialog.addEventListener('close',()=>dialog.remove());dialog.showModal();
 dialog.querySelector('form').onsubmit=async event=>{
  event.preventDefault();const button=dialog.querySelector('[type="submit"]');button.disabled=true;
  try{await api('admin',{...Object.fromEntries(new FormData(event.target)),entity:'labs',action:'create',is_classroom:isClassroom});state=await api('state');dialog.close();render();notify(isClassroom?'Sala de aula criada.':'Laboratório criado.');}
  catch(error){dialog.querySelector('#create-lab-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;button.disabled=false;}
 };
}
function createLabsBatchDialog(isClassroom=false){
 if(!staff())return;
 document.querySelector('#batch-labs-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='batch-labs-dialog';dialog.className='admin-dialog';
 const title=isClassroom?'Criar salas de aula em lote':'Criar laboratórios em lote';
 const semesterId=state.semester.semester_id;
 let checkedPayload=null,previewSequence=0;
 dialog.innerHTML=`<form><div class="modal-heading"><h2>${title}</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div><p class="batch-csv-instructions">Baixe o modelo e preencha uma linha por ${isClassroom?'sala de aula':'laboratório'}, com Nome, Abreviação e Capacidade. O arquivo aceita separador ponto e vírgula ou vírgula. Até 500 registros e 1 MB.</p><button type="button" class="secondary" id="batch-labs-template">Baixar modelo CSV</button><label>Arquivo CSV<input id="batch-labs-file" type="file" accept=".csv,text/csv" required></label><p class="batch-csv-instructions">Os cadastros serão criados sem tipo, válidos e ativos. O nome aparecerá em vermelho com “(Falta preencher: tipo)” até completar o cadastro pelo lápis.</p><div id="batch-labs-error" role="alert"></div><div id="batch-labs-preview" class="batch-csv-preview" hidden></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit" id="batch-labs-validate">Conferir arquivo</button><button type="button" id="batch-labs-create" hidden>Criar em lote</button></div></form>`;
 const form=dialog.querySelector('form'),input=dialog.querySelector('#batch-labs-file'),preview=dialog.querySelector('#batch-labs-preview'),errorBox=dialog.querySelector('#batch-labs-error'),create=dialog.querySelector('#batch-labs-create');
 function reset(){previewSequence++;checkedPayload=null;preview.replaceChildren();preview.hidden=true;create.hidden=true;errorBox.textContent='';dialog.querySelector('#batch-labs-validate').disabled=false}
 input.onchange=reset;
 dialog.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>dialog.close());
 dialog.onclose=()=>{checkedPayload=null;dialog.remove()};
 dialog.querySelector('#batch-labs-template').onclick=()=>{
  const url=URL.createObjectURL(new Blob(['\ufeffNome;Abreviação;Capacidade\r\n'],{type:'text/csv;charset=utf-8'}));
  const anchor=document.createElement('a');anchor.href=url;anchor.download=isClassroom?'modelo_salas_de_aula.csv':'modelo_laboratorios.csv';dialog.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
 form.onsubmit=async event=>{
  event.preventDefault();reset();const sequence=previewSequence,button=dialog.querySelector('#batch-labs-validate');button.disabled=true;
  try{
   const file=input.files[0];
   if(!file||!file.name.toLowerCase().endsWith('.csv'))throw Error('Selecione um arquivo com extensão .csv.');
   if(file.size>1024*1024)throw Error('O arquivo deve ter até 1 MB.');
   const bytes=await file.arrayBuffer();let text;
   try{text=new TextDecoder('utf-8',{fatal:true}).decode(bytes)}catch{text=new TextDecoder('windows-1252').decode(bytes)}
   const payload={action:'preview',csv:text,is_classroom:isClassroom,semester_id:semesterId};
   const result=await api('labs-csv',payload);if(!dialog.isConnected||sequence!==previewSequence||input.files[0]!==file)return;
   checkedPayload=payload;
   preview.innerHTML=`<p>${result.rows.length} ${isClassroom?'sala(s) de aula':'laboratório(s)'} para criar:</p><table class="table"><thead><tr><th>Nome</th><th>Abreviação</th><th>Capacidade</th></tr></thead><tbody>${result.rows.map(row=>`<tr><td class="space-incomplete">${esc(row.name)} <small>(Falta preencher: tipo)</small></td><td>${esc(row.abbreviation)}</td><td>${row.capacity}</td></tr>`).join('')}</tbody></table>`;
   preview.hidden=false;create.hidden=false;create.textContent=`Criar ${result.rows.length} ${isClassroom?(result.rows.length===1?'sala de aula':'salas de aula'):(result.rows.length===1?'laboratório':'laboratórios')}`;
  }catch(error){if(dialog.isConnected&&sequence===previewSequence)errorBox.textContent=error.message}
  finally{if(sequence===previewSequence)button.disabled=false}
 };
 create.onclick=async()=>{
  if(!checkedPayload)return;
  const payload=checkedPayload;create.disabled=true;input.disabled=true;dialog.querySelector('#batch-labs-validate').disabled=true;errorBox.textContent='';
  try{
   const result=await api('labs-csv',{...payload,action:'create'});
   dialog.close();state=await api('state');render();notify(`${result.created} ${isClassroom?'sala(s) de aula criada(s)':'laboratório(s) criado(s)'}. Falta preencher o tipo pelo lápis.`);
  }catch(error){if(dialog.isConnected){errorBox.textContent=error.message;create.disabled=false;input.disabled=false;dialog.querySelector('#batch-labs-validate').disabled=false}}
 };
 document.body.append(dialog);dialog.showModal();
}
function inputField(label,name,value,type='text',extra=''){return `<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" required ${extra}></label>`}
function selectField(label,name,value,options,required=true){if(!name.startsWith('weekday_'))options=sortOptions(options);return `<label>${label}<select name="${name}"${required?' required':''}>${options.map(([v,t])=>`<option value="${esc(v)}" ${String(value)===String(v)?'selected':''}>${esc(t)}</option>`).join('')}</select></label>`}
function bindSubjectPeriodEditor(dialog){
 const period=dialog.querySelector('[name=period]');
 const refresh=()=>dialog.querySelectorAll('input[name^="slots_"]').forEach(input=>{
  input.disabled=!slotAllowedInPeriod(period.value,+input.value);
  if(input.disabled)input.checked=false;
  input.closest('label')?.classList.toggle('unavailable-slot',input.disabled);
 });
 period.onchange=refresh;refresh();
}
async function saveSubjectAwareEdit(payload){
 if(state.user.role==='coordenador'&&payload.entity==='subjects'&&payload.action==='edit'&&!(await api('status')).coordinator_withdrawal_only)throw Error('Aguarde a atualização do serviço antes de alterar a disciplina.');
 try{return await api('admin',payload)}catch(error){
  if(payload.entity!=='subjects'||payload.action!=='edit'||!error.affectedRequests?.length)throw error;
  const coordinator=state.user.role==='coordenador';
  const requests=error.affectedRequests.map(request=>requestCode(request)+' — '+request.title).join('\n');
  if(!window.confirm(error.message+'\n\n'+requests+'\n\n'+(coordinator?'Deseja solicitar a retirada dessas reservas? Elas continuarão ativas e os horários da disciplina serão mantidos até o aceite de um técnico ou administrador.':'Deseja salvar a alteração e marcar esses pedidos como removidos?')))return null;
  return api('admin',{...payload,cancel_incompatible_requests:error.affectedRequests.map(request=>request.id)});
 }
}
function offerSubjectReservationRefill(subjectId,result){
 if(result.invalidated_requests?.some(request=>request.kind==='semanal')&&window.confirm('A alteração foi salva e as reservas incompatíveis foram desfeitas ou removidas. Deseja refazer o pedido de reserva semanal com os novos horários?'))openDelegatedSubjectRequest(subjectId);
}
async function adminDialog(entity,id,action,onSaved){let r;try{r=await api('admin',{entity,id,action:'view',...(entity==='users'&&state.user.role==='admin'?{semester_id:adminSelectedSemester().id}:{})})}catch(e){notify(e.message);return}document.querySelector('#admin-dialog')?.remove();let dialog=document.createElement('dialog');dialog.id='admin-dialog';dialog.className='admin-dialog';const recordSemester=state.semesters?.find(semester=>semester.id===r.semester_id)||state.semester;let fields='';
if(action==='view'){
 let details=[detailRow('ID',r.display_id??r.id),detailRow(entity==='labs'?'Identificação':'Nome',r.name)];
 if(r.active===0)details.push(detailRow('Situação','Inativo'));
 if(entity==='users')details.push(detailRow('Abreviação',r.abbreviation||'Não informada'));
 if(entity==='users')details.push(detailRow('Usuário',r.login),detailRow('Tipo',(r.batch_pending&1)?'Tipo não definido':roleName[r.role]));
 if(entity==='courses')details.push(detailRow('Sigla',r.abbreviation||'Não informada'),detailRow('Períodos',coursePeriods(r).join(' · ')||'Não informado'),detailRow('Coordenador',r.coordinator),detailRow('Disciplinas',academicRows('subjects').filter(s=>s.course===id).map(s=>s.name).join(' · ')||'Nenhuma disciplina vinculada'));
 if(entity==='subjects')details.push(detailRow('Abreviação',r.abbreviation||'Não informada'),detailRow('Semestre/Ano',r.semester||'Não informado'),detailRow('Período',r.period||'Não informado'),detailRow('Curso',state.courses.find(c=>c.id===r.course)?.name),detailRow('Professor',r.professor_name||state.users?.find(u=>u.id===r.professor)?.name||'Professor indefinido'),detailRow('Horários cadastrados',subjectScheduleText(r)));
 if(entity==='labs')details.push(detailRow('Abreviação',r.abbreviation),detailRow('Classificação',r.is_classroom?'Sala de aula':r.category||'Não informada'),`<div><dt>Cor do nome na tabela</dt><dd>${labColorLabel(r.display_color)}</dd></div>`,detailRow('Capacidade',r.capacity==null?'Não informada':r.capacity+' lugares'),detailRow('Semestre',recordSemester.name+' · '+fmt(recordSemester.start)+' — '+fmt(recordSemester.end)));
 if(staff()&&hasSemesterMembership(entity,r))details.push(detailRow('Semestre vigente',semesterMembershipLabel(r)));
 fields=`<dl class="record-details">${details.join('')}</dl>`;
 if(entity==='courses')fields+='<h3>Salas por turma</h3>'+courseRoomDetails(r);
 if(entity==='labs'&&r.is_classroom&&r.requires_type)fields+=`<dl class="record-details">${detailRow('Tipo de laboratório',r.category||'Não preenchido')}</dl>`;
if(['users','subjects'].includes(entity)&&r.is_incomplete)fields+='<p class="space-incomplete">Cadastro bloqueado até completar: '+esc(r.missing_fields.join(', '))+'.</p>';
if(entity==='labs'&&r.is_incomplete)fields+='<p class="space-incomplete">Cadastro incompleto (Falta preencher: tipo). O espaço continua válido.</p>';
if(entity==='labs'&&!r.is_classroom)fields+=`<h3>Grade de reservas aprovadas</h3>${r.reservations.length?r.reservations.map(a=>`<div class="lab-schedule"><b>${esc(a.title)}</b><p>${JSON.parse(a.dates).map(fmt).join(' · ')}<br>${requestSlotsLabel({...a,slots:JSON.parse(a.slots)})}</p></div>`).join(''):'<p>Nenhuma reserva aprovada para este laboratório.</p>'}<details><summary>Tempos oficiais do semestre</summary><p>${state.slots.map(esc).join(' · ')}</p></details>`;
}else if(action==='cancel')fields=`<p>Cancelar a disciplina <b>${esc(r.name)}</b>? Os pedidos pendentes e aprovados serão cancelados.</p>`;
else if(action==='delete')fields=`<p>Deseja excluir <b>${esc(r.name)}</b>?</p><p>${entity==='users'&&['professor','coordenador'].includes(r.role)?'As disciplinas e reservas serão preservadas com professor indefinido. Os vínculos do usuário com os cursos serão removidos.':'Esta ação é definitiva. A exclusão será bloqueada se houver vínculos que precisem ser preservados.'}</p>`;
else if(action==='password')fields=`<p>Defina uma senha temporária para <b>${esc(r.name)}</b>. No próximo login, o usuário deverá trocar essa senha antes de acessar o sistema.</p>${inputField('Senha temporária','password','','password','minlength="6" autocomplete="new-password"')}${inputField('Confirme a senha temporária','confirmation','','password','minlength="6" autocomplete="new-password"')}<small>Mínimo de 6 caracteres, com pelo menos uma letra e um número. Caracteres especiais são opcionais.</small>`;
else{
 fields=inputField(entity==='labs'?(r.is_classroom?'Identificação da sala de aula':'Identificação do laboratório'):'Nome','name',r.name,'text',entity==='subjects'?'maxlength="240"':'maxlength="120"');
 if(entity==='users')fields+=inputField('Usuário / login','login',r.login,'text','maxlength="60" autocomplete="off"'+(r.role==='admin'?' readonly':''))+(r.role==='coordenador'?'<p>Tipo: <b>Coordenador</b>, definido pelo curso. Tipo anterior: '+esc(roleName[r.base_role]||roleName.professor)+'.</p>':selectField('Tipo','role',(r.batch_pending&1)?'':r.base_role||r.role,r.batch_pending?[['','Selecione'],['professor',roleName.professor],['funcionario',roleName.funcionario]]:r.role==='admin'?[['admin',roleName.admin]]:Object.entries(roleName).filter(([v])=>v!=='coordenador'&&(state.user.role==='tecnico'?['professor','funcionario'].includes(v):v!=='admin'))));
 if(entity==='users')fields+=inputField('Abreviação','abbreviation',r.abbreviation||(r.role==='admin'?'ADM':scheduleProfessorName(r.name)),'text','maxlength="120"'+(r.role==='admin'?' readonly':''));
 if(entity==='users'&&(r.batch_pending&2))fields+=inputField('Senha temporária','password','','password','minlength="6" autocomplete="new-password"')+inputField('Confirme a senha temporária','confirmation','','password','minlength="6" autocomplete="new-password"')+'<small>O usuário deverá trocar a senha no primeiro acesso.</small>';
 if(entity==='courses'){
 fields+=inputField('Sigla do curso','abbreviation',r.abbreviation||'','text','maxlength="37"')+coursePeriodFields(r)+courseRoomEditor(r);
 let options=state.users.filter(u=>u.active!==0&&!u.is_incomplete&&['professor','funcionario'].includes(u.base_role||u.role)&&(state.user.role!=='coordenador'||u.id===state.user.id)).map(u=>[u.id,u.name+' ('+u.login+')']);let current=r.coordinator_id;
 fields+=selectField('Coordenador','coordinator_id',current,state.user.role==='coordenador'?options:[['','Sem coordenador'],...options]);
 }
 if(entity==='subjects')fields+=inputField('Abreviação (até 28 caracteres)','abbreviation',r.abbreviation||'','text','maxlength="28"')+selectField('Semestre/Ano','semester',r.semester||'',[['','Selecione'],...['1','2','3','4','5','6'].map(n=>[n,n])])+selectField('Período','period',r.period,[['','Selecione'],...['Manhã','Tarde','Noite'].map(p=>[p,p])])+selectField('Curso','course',r.course,state.courses.filter(c=>(c.active!==0||c.id===r.course)&&(state.user.role!=='coordenador'||coordinatesCourse(c.id))).map(c=>[c.id,c.name]))+selectField('Professor','professor',r.professor,[['','Não informado — selecione'],...state.users.filter(u=>(u.active!==0||u.id===r.professor)&&!u.is_incomplete&&['professor','coordenador'].includes(u.role)).map(u=>[u.id,u.name])])+adminScheduleFields(r);
 if(entity==='labs')fields+=inputField('Abreviação','abbreviation',r.abbreviation,'text','maxlength="120"')+(r.is_classroom&&!r.requires_type?'':labTypeField(r.category))+`<label>Capacidade (lugares)<input name="capacity" type="number" min="1" max="10000" value="${r.capacity??''}"></label>`;
}
if(action==='edit'&&staff()&&(hasSemesterMembership(entity,r)||(entity==='users'&&r.role!=='admin')))fields+=semesterMembershipFields(r.semester_id??state.semester.semester_id);
 dialog.innerHTML=`<form id="admin-form"><div class="modal-heading"><h2>${actionLabels[action]}${action==='view'?' — '+esc(r.name):''}</h2><button type="button" class="icon-button close-dialog" aria-label="Fechar" title="Fechar">×</button></div>${fields}<div id="modal-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary close-dialog">${action==='view'?'Fechar':'Cancelar'}</button>${action==='view'?'':`<button type="submit" class="${action==='delete'?'delete-button':''}">${action==='cancel'?'Cancelar disciplina':action==='delete'?'Confirmar exclusão':action==='password'?'Salvar senha temporária':'Salvar alterações'}</button>`}</div></form>`;document.body.append(dialog);if(entity==='subjects'&&action==='edit'&&r.professor==null&&!r.batch_created)dialog.querySelector('[name=professor]').required=false;dialog.querySelectorAll('.close-dialog').forEach(b=>b.onclick=()=>dialog.close());dialog.addEventListener('close',()=>dialog.remove());if(entity==='subjects'&&action==='edit'){bindSubjectScheduleEditor(dialog);bindSubjectPeriodEditor(dialog)}dialog.showModal();
if(action==='edit'&&entity==='courses'){bindCourseRoomEditor(dialog);dialog.querySelector('[name=coordinator_id]').required=false;}
if(action==='edit'&&entity==='users'&&staff()){
 const roleInput=dialog.querySelector('[name=role]'),membershipFields=dialog.querySelector('[data-semester-memberships]');
 if(membershipFields&&roleInput){const update=()=>{membershipFields.hidden=!hasSemesterMembership('users',{role:roleInput.value})};roleInput.onchange=update;update()}
}
dialog.querySelector('form').onsubmit=async e=>{e.preventDefault();const formData=new FormData(e.target);let data=Object.fromEntries(formData);if(action==='edit'&&entity==='courses'){data.periods=formData.getAll('periods');if(dialog.querySelector('.course-room-editor'))data.room_assignments=Object.fromEntries(data.periods.map(period=>[period,formData.getAll('room-'+period)]));}let errorBox=dialog.querySelector('#modal-error');try{if(action==='password'&&data.password!==data.confirmation)throw Error('As senhas não coincidem.');if(entity==='subjects'&&action==='edit'){data.schedules=[...e.target.querySelectorAll('[data-schedule-index]')].map(el=>{const i=el.dataset.scheduleIndex;return {weekday:+new FormData(e.target).get('weekday_'+i),slots:new FormData(e.target).getAll('slots_'+i).map(Number)}});if(!data.schedules.length)throw Error('Adicione pelo menos um horário de aula.');if(data.schedules.some(schedule=>!schedule.slots.length))throw Error('Selecione pelo menos um tempo para cada horário.');if(new Set(data.schedules.map(schedule=>schedule.weekday)).size!==data.schedules.length)throw Error('Cada dia da semana pode aparecer uma única vez.');data.weekday=data.schedules[0].weekday;data.slots=data.schedules[0].slots;}if(action==='edit'&&!window.confirm('Você deseja realmente salvar as alterações?'))return;let save=e.submitter;if(save)save.disabled=true;const result=await saveSubjectAwareEdit({...data,entity,id,action,confirmed:['delete','cancel'].includes(action)});if(!result){if(save)save.disabled=false;return}dialog.close();try{state=await api('state');render();notify(result.withdrawal_requested?.length?'Solicitação de retirada enviada. Aguarde o aceite da TI; os horários da disciplina foram mantidos.':'Alteração salva.');if(entity==='subjects'&&action==='edit'){offerSubjectReservationRefill(id,result);if(onSaved&&!result.withdrawal_requested?.length)onSaved();}}catch{auth(false);notify('Alteração salva. Entre novamente com suas credenciais.')}}catch(e){errorBox.innerHTML=`<div class="error">${esc(e.message)}</div>`;let submit=dialog.querySelector('[type="submit"]');if(submit)submit.disabled=false}};
}

function addSubjectDialog(courseId){createNewSubjectDialog(courseId)}

function newSubjectScheduleFields(){return `<h3>Dias e tempos de aula</h3><fieldset data-new-schedule-editor><legend>Adicionar dia de aula</legend><label>Dia da semana<select data-new-weekday></select></label><div class="slots">${state.slots.map((time,index)=>`<label class="slot"><input type="checkbox" data-new-time value="${index+1}">${esc(time)}</label>`).join('')}</div><button type="button" class="secondary" data-add-schedule>Adicionar dia</button><div data-schedule-error role="alert"></div></fieldset><ul data-new-schedules class="new-subject-schedules"></ul>`}

function bindNewSubjectSchedules(dialog){
 let schedules=[];
 const list=dialog.querySelector('[data-new-schedules]'),day=dialog.querySelector('[data-new-weekday]'),add=dialog.querySelector('[data-add-schedule]'),error=dialog.querySelector('[data-schedule-error]');
 const times=[...dialog.querySelectorAll('[data-new-time]')];
 const draw=()=>{
  const previous=day.value,used=new Set(schedules.map(schedule=>schedule.weekday));
  const available=weekdays.map((name,index)=>({name,index})).filter(item=>!used.has(item.index));
  day.innerHTML=available.length?available.map(item=>`<option value="${item.index}">${esc(item.name)}</option>`).join(''):'<option value="">Todos os dias adicionados</option>';
  day.value=available.some(item=>String(item.index)===previous)?previous:String(available[0]?.index??'');
  day.disabled=add.disabled=!available.length;times.forEach(input=>{input.disabled=!available.length||!slotAllowedInPeriod(dialog.querySelector('[name=period]').value,+input.value);input.closest('label')?.classList.toggle('unavailable-slot',input.disabled)});
  list.innerHTML=schedules.map(schedule=>`<li><span><b>${esc(weekdays[schedule.weekday])}</b> · ${schedule.slots.map(slot=>esc(state.slots[slot-1])).join(' / ')}</span><button type="button" class="icon-button danger" data-remove-new-day="${schedule.weekday}" title="Remover dia" aria-label="Remover ${esc(weekdays[schedule.weekday])}">×</button></li>`).join('');
  list.querySelectorAll('[data-remove-new-day]').forEach(button=>button.onclick=()=>{schedules=schedules.filter(schedule=>schedule.weekday!==+button.dataset.removeNewDay);error.textContent='';draw()});
 };
 add.onclick=()=>{
  const weekday=+day.value,slots=times.filter(input=>input.checked&&!input.disabled).map(input=>+input.value);
  if(day.value===''||schedules.some(schedule=>schedule.weekday===weekday)){error.textContent='Selecione um dia que ainda não foi adicionado.';return}
  if(!slots.length){error.textContent='Selecione os tempos antes de adicionar o dia.';return}
  schedules.push({weekday,slots});schedules.sort((a,b)=>a.weekday-b.weekday);
  times.forEach(input=>input.checked=false);error.textContent='';draw();
 };
 const period=dialog.querySelector('[name=period]');
 period.onchange=()=>{
  const before=JSON.stringify(schedules);
  schedules=schedules.map(schedule=>({...schedule,slots:schedule.slots.filter(id=>slotAllowedInPeriod(period.value,id))})).filter(schedule=>schedule.slots.length);
  times.forEach(input=>{if(!slotAllowedInPeriod(period.value,+input.value))input.checked=false});
  draw();error.textContent=before!==JSON.stringify(schedules)?'Os tempos fora do novo período foram retirados. Confira os dias adicionados.':'';
 };
 draw();return ()=>schedules.map(schedule=>({...schedule,slots:[...schedule.slots]}));
}

function createNewSubjectDialog(courseId){
 if(state.user.role!=='admin')return;
 const course=state.courses.find(course=>course.id===courseId);if(!course)return;
 document.querySelector('#new-subject-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='new-subject-dialog';dialog.className='admin-dialog';
 const professors=state.users.filter(user=>user.active!==0&&!user.is_incomplete&&['professor','coordenador'].includes(user.role)).sort((a,b)=>compareOptionLabels(a.name,b.name));
 dialog.innerHTML=`<form><div class="modal-heading"><h2>Criar nova disciplina</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div><div class="grid">${inputField('Curso','course_name',course.name,'text','readonly')}${inputField('Nome da disciplina','name','','text','maxlength="240"')}${inputField('Abreviação (até 28 caracteres)','abbreviation','','text','maxlength="28"')}${selectField('Semestre/Ano','semester','',[['','Selecione'],...['1','2','3','4','5','6'].map(value=>[value,value])])}${selectField('Período','period','',[['','Selecione'],...coursePeriods(course).map(value=>[value,value])])}<label>Professor<select name="professor"><option value="">Professor não definido</option>${professors.map(user=>`<option value="${user.id}">${esc(user.name)} — ${esc(roleName[user.role])}</option>`).join('')}</select></label></div>${newSubjectScheduleFields()}<div data-new-subject-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="button" class="secondary" data-batch-subjects>Criar em lote</button><button type="submit">Criar disciplina</button></div></form>`;
 document.body.appendChild(dialog);dialog.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>dialog.close());dialog.onclose=()=>dialog.remove();
 const form=dialog.querySelector('form'),getSchedules=bindNewSubjectSchedules(dialog);
 dialog.querySelector('[data-batch-subjects]').onclick=()=>{dialog.close();createAcademicBatchDialog('subjects',courseId)};

 form.onsubmit=async event=>{
  event.preventDefault();const errorBox=dialog.querySelector('[data-new-subject-error]'),button=form.querySelector('[type=submit]');
  const values=new FormData(form),data=Object.fromEntries(values);
  data.schedules=getSchedules();
  if(!data.schedules.length||data.schedules.some(schedule=>!schedule.slots.length)){errorBox.textContent='Cadastre ao menos um dia e selecione os tempos de cada dia.';return}
  if(new Set(data.schedules.map(schedule=>schedule.weekday)).size!==data.schedules.length){errorBox.textContent='Cada dia da semana deve aparecer uma única vez.';return}
  if(dialog.querySelector('[data-new-time]:checked')){errorBox.textContent='Clique em Adicionar dia para incluir os tempos selecionados na lista.';return}
  if(!window.confirm('Deseja criar esta disciplina no curso '+course.name+'?'))return;
  button.disabled=true;
  try{await api('admin',{...data,entity:'courses',action:'create-subject',id:courseId,professor:data.professor?+data.professor:null,confirmed:true});state=await api('state');dialog.close();render();notify('Nova disciplina criada no curso.')}catch(e){errorBox.textContent=e.message;button.disabled=false}
 };
 dialog.showModal();
}

function createUserForm(){
 if(!['admin','tecnico'].includes(state.user.role))return;
 const roles=['professor','funcionario',...(state.user.role==='admin'?['tecnico']:[])];
 document.querySelector('#content').innerHTML=`<section class="panel"><h2>Criar usuário</h2><form id="create-user-form"><div class="grid">${inputField('Nome completo','name','','text','maxlength="120" autocomplete="name"')}${inputField('Usuário / login','login','','text','maxlength="60" autocomplete="off"')}${selectField('Tipo','role','professor',roles.map(role=>[role,roleName[role]]))}<label id="new-user-abbreviation">Abreviação<input name="abbreviation" maxlength="120"></label>${inputField('Senha inicial','password','teste123','password','minlength="6" autocomplete="new-password"')}${inputField('Confirme a senha','confirmation','teste123','password','minlength="6" autocomplete="new-password"')}</div>${semesterMembershipFields()}<small>Senha: mínimo de 6 caracteres, uma letra e um número.</small><div id="create-user-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" id="cancel-create-user">Cancelar</button><button type="button" class="secondary" id="create-users-batch">Criar em lote</button><button type="submit">Criar usuário</button></div></form></section>`;
 const form=document.querySelector('#create-user-form'),name=form.elements.namedItem('name'),abbr=form.elements.namedItem('abbreviation'),role=form.elements.namedItem('role');
 role.onchange=()=>{form.querySelector('[data-semester-memberships]').hidden=!hasSemesterMembership('users',{role:role.value})};
 let customized=false;abbr.oninput=()=>customized=!!abbr.value;
 name.oninput=()=>{if(!customized)abbr.value=scheduleProfessorName(name.value)};

 document.querySelector('#cancel-create-user').onclick=()=>changeTab('Usuários');
 document.querySelector('#create-users-batch').onclick=()=>createAcademicBatchDialog('users');
 form.onsubmit=async event=>{
  event.preventDefault();const submit=form.querySelector('[type=submit]');submit.disabled=true;
  try{const data=Object.fromEntries(new FormData(form));if(data.password!==data.confirmation)throw Error('As senhas não coincidem.');await api('admin',{...data,entity:'users',action:'create'});state=await api('state');tab='Usuários';render();notify('Usuário criado.');}
  catch(error){document.querySelector('#create-user-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false}
 };
}
