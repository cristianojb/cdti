let requestProgramsNotes='';
function requestNotesField(value=''){
 return `<label>Programas pedidos e observações<textarea name="programs_notes" rows="3" maxlength="10000" placeholder="Opcional. Informe os programas necessários e outras observações para o laboratório.">${esc(value||'')}</textarea></label>`;
}
function bindRequestNotesDraft(root){
 const field=root?.querySelector('[name=programs_notes]');if(field)field.oninput=()=>{requestProgramsNotes=field.value};
}
function requestNotesDisclosure(request){
 const text=String(request.programs_notes||'');
 return text.trim()?`<details class="request-dates request-programs-notes"><summary>Programas pedidos e observações</summary><p>${esc(text)}</p></details>`:'';
}
let teacherFilter='Todas';
let selectedScheduleDay=null;
let multiDaySelections={};
let extraClasses=false;
let delegatedSubjectId=null;
const isTeacher=()=>state?.user.role==='professor';
function slotAllowedInPeriod(period,id){
 const text=state.slots[id-1];if(!text)return false;
 if(state.slot_periods)return state.slot_periods[id-1]===period;
 const values=text.match(/\d+/g)?.map(Number);if(!values||values.length!==4)return false;
 const start=values[0]*60+values[1],end=values[2]*60+values[3];
 return period==='Manhã'&&end<=780||period==='Tarde'&&start>=780&&end<=1080||period==='Noite'&&start>=1080;
}
function subjectPeriodSlots(period){return state.slots.map((_,index)=>index+1).filter(id=>slotAllowedInPeriod(period,id))}
function subjectSchedules(subject){return subject.schedules?JSON.parse(subject.schedules):[{weekday:subject.weekday,slots:JSON.parse(subject.slots||'[]')}]}
function subjectScheduleText(subject){if(subject.schedule_status&&subject.schedule_status!=='Ativa')return subject.schedule_status;return subjectSchedules(subject).map(s=>weekdays[s.weekday]+': '+s.slots.map(t=>state.slots[t-1]).join(' / ')).join(' · ')}
function readOnlySubjects(){const allRows=state.subjects.filter(s=>staff()||s.professor===state.user.id),rows=filterSubjectRows(allRows);document.querySelector('#content').innerHTML=`<section class="panel"><h2>Disciplinas</h2>${subjectFilterControl(allRows)}<div style="overflow:auto"><table class="table"><thead><tr><th>Disciplina</th><th>Semestre/Ano</th><th>Período</th><th>Curso</th></tr></thead><tbody>${rows.map(s=>`<tr><td>${incompleteRecordLabel(s)}${s.schedule_status&&s.schedule_status!=='Ativa'?' · '+esc(s.schedule_status):''}</td><td>${esc(s.semester||'Não informado')}</td><td>${esc(s.period||'Não informado')}</td><td>${esc(state.courses.find(c=>c.id===s.course)?.name)}</td></tr>`).join('')}</tbody></table></div></section>`;bindSubjectFilters(readOnlySubjects)}
function subjectForForm(kind,subjects,id){const subject=kind==='avulsa'?undefined:subjects.find(s=>String(s.id)===String(id));if(!subject)return;const schedules=subjectSchedules(subject);const schedule=schedules.find(s=>s.weekday===selectedScheduleDay)||schedules[0];return {...subject,weekday:schedule.weekday,slots:JSON.stringify(schedule.slots)}}
function addScheduleSelector(subject){if(!subject)return;const schedules=subjectSchedules(subject);if(schedules.length<2)return;const panel=document.querySelector('#request').querySelectorAll('.panel')[2];const holder=document.createElement('div');holder.innerHTML=`<label for="schedule-day">Dia cadastrado para esta solicitação</label><select id="schedule-day">${schedules.map(s=>`<option value="${s.weekday}" ${s.weekday===subject.weekday?'selected':''}>${weekdays[s.weekday]} · ${s.slots.map(t=>state.slots[t-1]).join(' / ')}</option>`).join('')}</select><small>Este pedido usa os tempos do dia selecionado. Para outro dia, envie outro pedido.</small>`;panel.insertBefore(holder,panel.children[1]);holder.querySelector('select').onchange=e=>{selectedScheduleDay=+e.target.value;selectedSlots=[];chosen=[];form()}}
function latestSubjectRequest(requests,id,status){
 return requests.filter(r=>r.subject===id&&(!status||r.status===status)).reduce((latest,r)=>!latest||r.id>latest.id?r:latest,null);
}
function subjectStatusRequest(requests,id){
 return latestSubjectRequest(requests,id,'Aprovada')||latestSubjectRequest(requests,id);
}
function latestSubjectStatus(requests,id){return subjectStatusRequest(requests,id)?.status||'Sem solicitação'}
function requestAcademicLabel(request){
 if(request.subject==null)return '';
 const subject=state.subjects?.find(subject=>subject.id===request.subject);
 const course=state.courses?.find(course=>course.id===(request.course_id??subject?.course));
 const abbreviation=request.course_abbreviation||course?.abbreviation;
 const semester=request.subject_semester||subject?.semester;
 return abbreviation&&semester?' ('+abbreviation+' '+semester+')':'';
}
function displayRequestTitle(request){const title=String(request.title||'');if(!title.startsWith('[DEMONSTRAÇÃO]'))return title;return title.replace(/\s*[—–-]\s*(Pendente|Aprovada|Rejeitada)\b/gi,'').replace(/\b(Pendente|Aprovada|Rejeitada)\b/gi,'').replace(/\s{2,}/g,' ').trim()}
function creationLabel(raw){if(typeof raw!=='string'||!raw.trim())return 'Data de criação indisponível';const value=raw.trim();const normalized=/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(value)?value.replace(' ','T')+'Z':value;if(!/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/i.test(normalized))return 'Data de criação indisponível';const created=new Date(normalized);if(Number.isNaN(created.getTime()))return 'Data de criação indisponível';const timeZone='America/Sao_Paulo';return 'Solicitado em '+new Intl.DateTimeFormat('pt-BR',{timeZone,day:'2-digit',month:'2-digit',year:'numeric'}).format(created)+' às '+new Intl.DateTimeFormat('pt-BR',{timeZone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(created)}
function requestCode(r){return (r.request_origin||'R')+(r.display_id??r.id)}
function requestReference(requests,id){const request=subjectStatusRequest(requests,id);return request?'Pedido '+requestCode(request)+' · '+request.status:'Sem solicitação'}
function requestCounts(requests,id){const rows=requests.filter(r=>r.subject===id);return ['Pendente','Aprovada','Rejeitada','Reserva desfeita','Reserva removida','Reserva cancelada'].map(status=>{const count=rows.filter(r=>r.status===status).length;return count?count+' '+({Pendente:count===1?'pendente':'pendentes',Aprovada:count===1?'aprovada':'aprovadas',Rejeitada:count===1?'rejeitada':'rejeitadas','Reserva desfeita':count===1?'reserva desfeita':'reservas desfeitas','Reserva removida':count===1?'reserva removida':'reservas removidas','Reserva cancelada':count===1?'reserva cancelada':'reservas canceladas'}[status]):''}).filter(Boolean).join(' · ')}
function subjectRequestSummary(requests,id){
 const rows=requests.filter(request=>request.subject===id).sort((a,b)=>Number(b.id)-Number(a.id));
 if(!rows.length)return '<div class="subject-request-summary"><small class="subject-request-empty">Nenhum pedido para essa disciplina</small></div>';
 return `<div class="subject-request-summary"><small class="subject-request-counts">${esc(requestCounts(requests,id))}</small><details class="subject-request-details" data-subject-requests="${id}"><summary class="subject-request-reference">Pedidos</summary><ul>${rows.map(request=>`<li>Pedido ${esc(requestCode(request))} · ${esc(request.status)}</li>`).join('')}</ul></details></div>`;
}
function requestRecordContext(r){const delegation=['RC','RT'].includes(r.request_origin)?`<p class="request-context">${r.request_origin==='RC'?'Solicitada pela coordenação':'Solicitada pelo técnico'}: ${esc(r.requested_by_name||r.requester_name||'Usuário excluído')} (${esc(r.request_origin)})</p>`:'';if(r.kind==='avulsa'&&r.requested_by!=null&&r.requested_by!==r.owner)return `<p class="request-context">Solicitada por ${esc(r.requested_by_name||r.requester_name||'Usuário excluído')}</p>`;if(!isTeacher()||r.subject==null)return delegation;const indicated=subjectStatusRequest(state.requests,r.subject);return delegation+`<p class="request-context">${indicated?.id===r.id?'O R desta disciplina mostra o status deste pedido.':'O R desta disciplina mostra '+esc(requestReference(state.requests,r.subject))+'.'}</p>`}
function requestMatchesFilter(request,filter){return filter==='Todas'||request.status===({'Aprovadas':'Aprovada','Ainda não aprovadas':'Pendente','Rejeitadas':'Rejeitada','Reservas desfeitas':'Reserva desfeita','Reservas removidas':'Reserva removida','Reservas canceladas':'Reserva cancelada'}[filter])}
function requestIndicator(status){return {'Sem solicitação':'neutral','Pendente':'pending','Aprovada':'approved','Rejeitada':'rejected','Reserva desfeita':'cancelled','Reserva removida':'cancelled','Reserva cancelada':'cancelled'}[status]||'neutral'}
function teacherSubjects(){const allRows=state.subjects.filter(s=>s.professor===state.user.id),rows=filterSubjectRows(allRows);document.querySelector('#content').innerHTML=`<section class="panel"><h2>Minhas disciplinas</h2>${subjectFilterControl(allRows)}<p>Consulte os detalhes ou use o botão Pedir reserva.</p><small>As referências dos pedidos e as quantidades por status aparecem abaixo do botão.</small><div style="overflow:auto"><table class="table"><thead><tr><th>Disciplina</th><th>Semestre/Ano</th><th>Período</th><th>Curso</th><th>Ações</th></tr></thead><tbody>${rows.map(s=>{return `<tr><td>${incompleteRecordLabel(s)}${s.schedule_status&&s.schedule_status!=='Ativa'?' · '+esc(s.schedule_status):''}</td><td>${esc(s.semester||'Não informado')}</td><td>${esc(s.period||'Não informado')}</td><td>${esc(state.courses.find(c=>c.id===s.course)?.name)}</td><td><div class="row-actions"><button class="icon-button" data-subject-view="${s.id}" title="Ver detalhes" aria-label="Ver detalhes: ${esc(s.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths.view}</svg></button><button class="reservation-r" data-subject-request="${s.id}" ${!s.is_incomplete&&s.schedule_status&&s.schedule_status!=='Ativa'?'disabled':''} title="Pedir reserva — ${esc(requestReference(state.requests,s.id))}" aria-label="Pedir reserva: ${esc(s.name)} — ${esc(requestReference(state.requests,s.id))}"><span>Pedir reserva</span></button></div>${subjectRequestSummary(state.requests,s.id)}</td></tr>`}).join('')}</tbody></table></div>${rows.length?'':`<p>${allRows.length?'Nenhuma disciplina encontrada com esses filtros.':'Nenhuma disciplina vinculada ao seu usuário.'}</p>`}</section>`;document.querySelectorAll('[data-subject-view]').forEach(b=>b.onclick=()=>teacherSubjectDetails(+b.dataset.subjectView));document.querySelectorAll('[data-subject-request]').forEach(b=>b.onclick=()=>openSubjectRequest(+b.dataset.subjectRequest));bindSubjectFilters(teacherSubjects)}
function teacherSubjectDetails(id){const s=state.subjects.find(s=>s.id===id&&s.professor===state.user.id);if(!s)return;document.querySelector('#content').innerHTML=`<section class="panel"><h2>${esc(s.name)}</h2><dl class="record-details">${detailRow('ID',s.display_id??s.id)}${detailRow('Abreviação',s.abbreviation||'Não informada')}${detailRow('Curso',state.courses.find(c=>c.id===s.course)?.name)}${detailRow('Semestre/Ano',s.semester||'Não informado')}${detailRow('Período',s.period||'Não informado')}${detailRow('Professor',state.user.name)}${detailRow('Horários cadastrados',subjectScheduleText(s))}</dl><div class="modal-actions"><button class="secondary" id="back-subjects">Voltar às disciplinas</button><button id="request-subject">R · Solicitar reserva</button></div></section>`;document.querySelector('#back-subjects').onclick=teacherSubjects;document.querySelector('#request-subject').onclick=()=>openSubjectRequest(id)}
let subjectReservationReturn=null;
function rememberSubjectListPosition(){
 if(!['Cursos','Coordenador'].includes(section)||tab!=='Disciplinas'){subjectReservationReturn=null;return}
 const elements=['#content','main','#content .table'].map(selector=>{let element=document.querySelector(selector);if(selector.endsWith('.table'))element=element?.parentElement;return element?{selector,top:element.scrollTop,left:element.scrollLeft}:null}).filter(Boolean);
 subjectReservationReturn={user:state.user.id,section,x:window.scrollX,y:window.scrollY,elements};
}
function restoreSubjectListPosition(){
 const saved=subjectReservationReturn;subjectReservationReturn=null;
 if(!saved||saved.user!==state.user.id||saved.section!==section||tab!=='Disciplinas')return;
 const restore=()=>{
  if(saved.user!==state.user.id||saved.section!==section||tab!=='Disciplinas')return;
  saved.elements.forEach(position=>{let element=document.querySelector(position.selector);if(position.selector.endsWith('.table'))element=element?.parentElement;if(element){element.scrollTop=position.top;element.scrollLeft=position.left}});
  window.scrollTo({left:saved.x,top:saved.y,behavior:'instant'});
 };
 restore();requestAnimationFrame(restore);
}
function openSubjectRequest(id){requestProgramsNotes='';delegatedSubjectId=null;extraClasses=false;multiDaySelections={};const s=state.subjects.find(s=>s.id===id&&s.professor===state.user.id);if(!s)return;if(alertIncompleteRecord(s))return;if(s.schedule_status&&s.schedule_status!=='Ativa'){notify('Esta disciplina está '+s.schedule_status.toLowerCase()+'.');return;}rememberSubjectListPosition();subject=String(s.id);course=String(s.course);selectedScheduleDay=null;kind='semanal';selectedSlots=[];chosen=[];section='Cursos';tab='Solicitar reserva';render()}
function lockTeacherForm(){if(!isTeacher())return;if(section==='Cursos'){for(const id of ['course','subject']){let el=document.querySelector('#'+id);if(el)el.disabled=true}}}
function teacherFilterControl(){if(!isTeacher())return '';return `<label class="request-filter" for="request-filter">Mostrar pedidos<select id="request-filter" aria-label="Mostrar pedidos">${['Todas','Ainda não aprovadas','Aprovadas','Rejeitadas','Reservas desfeitas','Reservas removidas','Reservas canceladas'].map(f=>`<option ${teacherFilter===f?'selected':''}>${f}</option>`).join('')}</select></label>`}
function bindTeacherFilter(){const el=document.querySelector('#request-filter');if(el)el.onchange=()=>{teacherFilter=el.value;preserveFilterPosition(list)}}
function rejectControl(r){return staff()&&r.status==='Pendente'?`<button class="secondary reject-button" data-reject="${r.id}">Rejeitar</button>`:''}
function bindRejections(){document.querySelectorAll('[data-reject]').forEach(b=>b.onclick=()=>{const id=+b.dataset.reject;const r=state.requests.find(r=>r.id===id);let dialog=document.createElement('dialog');dialog.className='admin-dialog';dialog.innerHTML=`<h2>Rejeitar pedido ${esc(requestCode(r))}?</h2><p>${esc(displayRequestTitle(r))}</p><p>O professor verá este pedido como rejeitado. Nenhum laboratório será reservado.</p><div class="reject-error" role="alert"></div><div class="modal-actions"><button class="secondary" data-cancel>Cancelar</button><button class="delete-button" data-confirm>Confirmar rejeição</button></div>`;document.body.append(dialog);dialog.showModal();dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-cancel]').onclick=()=>dialog.close();dialog.querySelector('[data-confirm]').onclick=async()=>{try{await api('reject',{id});dialog.close();state=await api('state');render();notify('Pedido rejeitado.')}catch(e){dialog.querySelector('.reject-error').innerHTML=`<div class="error">${esc(e.message)}</div>`}}})}

function cancellationControl(r){
 if(r.status==='Reserva cancelada')return '<div class="cancellation-completed">Reserva cancelada. Faça um novo pedido com os tempos da grade atual.</div>';
 if(r.status==='Reserva removida')return '<div class="cancellation-completed">Reserva removida pela equipe de TI. O histórico foi mantido e os horários foram liberados.</div>';
 if(r.status==='Reserva desfeita')return '<div class="cancellation-completed">Reserva desfeita. O histórico foi mantido e os horários foram liberados.</div>';
 if(r.status!=='Aprovada')return '';
 if(r.cancellation_status==='Pendente')return `<div class="cancellation-actions"><p>Retirada solicitada — aguarda aceite da equipe de TI. A reserva continua ativa.</p>${staff()?`<button class="secondary" data-cancellation="accept" data-reservation="${r.id}">Aceitar retirada</button>`:''}</div>`;
 return (r.owner===state.user.id||r.requested_by===state.user.id)?`<div class="cancellation-actions"><button class="secondary" data-cancellation="request" data-reservation="${r.id}">Solicitar retirada</button></div>`:'';
}
function bindCancellations(){document.querySelectorAll('[data-cancellation]').forEach(button=>button.onclick=()=>{
 const id=+button.dataset.reservation,accept=button.dataset.cancellation==='accept',r=state.requests.find(row=>row.id===id);
 const dialog=document.createElement('dialog');dialog.className='admin-dialog';
 dialog.innerHTML=`<h2>${accept?'Aceitar retirada':'Solicitar retirada'} da reserva ${esc(requestCode(r))}?</h2><p>${esc(displayRequestTitle(r))}</p><p>${accept?'A reserva ficará como Reserva desfeita e seus horários serão liberados nos laboratórios.':'O técnico ou administrador precisa aceitar a solicitação. Até lá, a reserva continua ativa.'}</p><div class="cancellation-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Voltar</button><button type="button" data-submit>${accept?'Aceitar retirada':'Solicitar retirada'}</button></div>`;
 document.body.append(dialog);dialog.showModal();dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();
 const submit=dialog.querySelector('[data-submit]');submit.onclick=async()=>{submit.disabled=true;try{await api(accept?'accept-cancellation':'request-cancellation',{id});dialog.close();state=await api('state');render();notify(accept?'Retirada aceita. Reserva desfeita e horários liberados.':'Solicitação de retirada enviada à equipe de TI.')}catch(e){dialog.querySelector('.cancellation-error').innerHTML=`<div class="error">${esc(e.message)}</div>`;submit.disabled=false}};
})}

function requestFormSchedules(subject){return kind==='pontual'&&extraClasses?weekdays.map((_,weekday)=>({weekday,slots:state.slots.map((_,index)=>index+1)})):subjectSchedules(subject).map(schedule=>({...schedule,slots:schedule.slots.filter(id=>slotAllowedInPeriod(subject.period,id))}))}
function multiDayPayload(subject){return requestFormSchedules(subject).map(schedule=>({weekday:schedule.weekday,slots:(multiDaySelections[schedule.weekday]?.slots||[]).filter(id=>schedule.slots.includes(id)),dates:multiDaySelections[schedule.weekday]?.dates||[]})).filter(schedule=>schedule.slots.length)}
function multiDayFields(subject){return requestFormSchedules(subject).map(schedule=>{
 const selection=multiDaySelections[schedule.weekday]||{slots:[],dates:[]};
 return `<fieldset class="day-schedule" data-weekday="${schedule.weekday}"><legend>${weekdays[schedule.weekday]}</legend><div class="slots">${schedule.slots.map(slot=>`<label class="slot"><input type="checkbox" data-day-slot="${schedule.weekday}" value="${slot}" ${selection.slots.includes(slot)?'checked':''}>${state.slots[slot-1]}</label>`).join('')}</div>${kind==='semanal'?`<p>Repetir neste dia da semana de ${fmt(state.semester.start)} a ${fmt(state.semester.end)}.</p>`:`<label>Data de ${weekdays[schedule.weekday]}<input type="date" data-day-date="${schedule.weekday}" min="${state.semester.start}" max="${state.semester.end}"></label><button type="button" class="secondary" data-add-day="${schedule.weekday}">+ Adicionar data</button><div class="datechips">${selection.dates.map(date=>`<button type="button" class="secondary" data-remove-day="${schedule.weekday}" data-remove-date="${date}">${fmt(date)} · ${selection.slots.length?selection.slots.map(slot=>esc(state.slots[slot-1])).join(' / '):'Tempos não selecionados'} ×</button>`).join('')}</div>`}</fieldset>`;
}).join('')}
function multiDayForm(sub){
 document.querySelector('#content').innerHTML=`<form id="request"><section class="panel"><h2>${esc(sub.name)}</h2>${delegatedSubjectId===sub.id?`<p>Solicitação ${state.user.role==='coordenador'?'pela coordenação (RC)':'pelo técnico (RT)'}. Professor: ${esc(state.users?.find(user=>user.id===sub.professor)?.name||'Professor indefinido')}</p>`:''}<p>${esc(state.courses.find(row=>row.id===sub.course)?.name)} · ${esc(sub.semester||'')} · ${esc(sub.period||'')}</p><div class="types">${[['semanal','Semanal'],['pontual','Pontual']].map(([value,label])=>`<button type="button" data-multi-kind="${value}" class="type ${kind===value?'active':''}" aria-pressed="${kind===value}"><strong>${label}</strong><small>${value==='semanal'?'Todas as semanas do semestre':'Datas específicas de cada dia'}</small></button>`).join('')}</div></section><section class="panel"><h2>Escolha os tempos e as datas</h2><p>Selecione os tempos em um ou mais dias. Os dias sem tempos selecionados não serão enviados.</p>${kind==='pontual'?`<label class="separate-labs"><input type="checkbox" id="extra-classes" ${extraClasses?'checked':''}>Aulas extras</label><p>${extraClasses?'Aulas extras liberadas: selecione os dias e tempos oficiais de qualquer período.':'O calendário permite somente os dias cadastrados para a disciplina.'}</p>`:''}${multiDayFields(sub)}<small>Os pedidos semanais não descontam feriados e recessos.</small></section><section class="panel">${requestNotesField(requestProgramsNotes)}</section><div id="error"></div><div class="actions"><p>Todos os dias selecionados fazem parte do mesmo pedido, com uma única aprovação. A equipe de TI poderá definir um laboratório para cada dia.</p><button type="submit">Enviar pedido de reserva</button></div></form>`;
 document.querySelectorAll('[data-multi-kind]').forEach(button=>button.onclick=()=>{kind=button.dataset.multiKind;if(kind==='semanal'){extraClasses=false;pruneExtraSelections(sub)}multiDayForm(sub)});
 document.querySelectorAll('[data-day-slot]').forEach(input=>input.onchange=()=>{const day=+input.dataset.daySlot;multiDaySelections[day]??={slots:[],dates:[]};multiDaySelections[day].slots=[...document.querySelectorAll(`[data-day-slot="${day}"]:checked`)].map(el=>+el.value);document.querySelectorAll(`[data-remove-day="${day}"]`).forEach(button=>button.textContent=fmt(button.dataset.removeDate)+' · '+(multiDaySelections[day].slots.length?multiDaySelections[day].slots.map(slot=>state.slots[slot-1]).join(' / '):'Tempos não selecionados')+' ×')});
 const extraToggle=document.querySelector('#extra-classes');if(extraToggle)extraToggle.onchange=()=>{extraClasses=extraToggle.checked;if(!extraClasses)pruneExtraSelections(sub);multiDayForm(sub)};
 document.querySelectorAll('[data-day-date]').forEach(input=>{input.readOnly=true;input.setAttribute('aria-haspopup','dialog');input.onclick=()=>openReservationCalendar(input,[+input.dataset.dayDate]);input.onkeydown=event=>{if(['Enter',' '].includes(event.key)){event.preventDefault();openReservationCalendar(input,[+input.dataset.dayDate])}}});
 document.querySelectorAll('[data-add-day]').forEach(button=>button.onclick=()=>{const day=+button.dataset.addDay,input=document.querySelector(`[data-day-date="${day}"]`);if(!input.value||!input.checkValidity())return error('Escolha uma data dentro do semestre.');if((new Date(input.value+'T12:00:00').getDay()+6)%7!==day)return error('Escolha uma data de '+weekdays[day]+'.');multiDaySelections[day]??={slots:[],dates:[]};multiDaySelections[day].dates=[...new Set([...multiDaySelections[day].dates,input.value])].sort();multiDayForm(sub)});
 document.querySelectorAll('[data-remove-day]').forEach(button=>button.onclick=()=>{const selection=multiDaySelections[+button.dataset.removeDay];selection.dates=selection.dates.filter(date=>date!==button.dataset.removeDate);multiDayForm(sub)});
 bindRequestNotesDraft(document.querySelector('#request'));
 document.querySelector('#request').onsubmit=async event=>{event.preventDefault();const schedules=multiDayPayload(sub);if(!schedules.length)return error('Selecione pelo menos um tempo de um dia da disciplina.');if(kind==='pontual'&&schedules.some(schedule=>!schedule.dates.length))return error('Adicione pelo menos uma data para cada dia com tempos selecionados.');const button=event.submitter;if(button)button.disabled=true;try{const returnSection=tab==='Solicitar reserva'&&['Cursos','Coordenador'].includes(section)?section:null;const result=await api('requests-batch',{kind,subject:sub.id,schedules,programs_notes:event.currentTarget.elements.programs_notes.value,extra_classes:kind==='pontual'&&extraClasses,on_behalf:delegatedSubjectId===sub.id});state=await api('state');requestProgramsNotes='';multiDaySelections={};chosen=[];selectedSlots=[];section=returnSection||'Reservas';tab=returnSection?'Disciplinas':'Pedidos de reserva';teacherFilter='Todas';delegatedSubjectId=null;render();if(returnSection)restoreSubjectListPosition();notify('Pedido '+requestCode(result.requests[0])+' enviado com todos os dias selecionados. Aguarde a aprovação da equipe de TI.')}catch(e){error(e.message);if(button)button.disabled=false}};
}

function requestSlotsLabel(request){
 const timeNames=request.slot_names||state.slots;
 const details=typeof request.schedule_details==='string'?JSON.parse(request.schedule_details):request.schedule_details;
 if(!details?.length){
  const dates=typeof request.dates==='string'?JSON.parse(request.dates):request.dates||[];
  const days=[...new Set(dates.map(day=>(new Date(day+'T12:00:00').getDay()+6)%7))].filter(day=>Number.isInteger(day)).sort((a,b)=>a-b);
  const slots=typeof request.slots==='string'?JSON.parse(request.slots):request.slots||[];
  const times=slots.map(slot=>timeNames[slot-1]).join(' / ');
  return days.length?days.map(day=>`<span class="request-day-times"><b>${weekdays[day]}</b>: ${times}</span>`).join(''):times;
 }
 return details.map(schedule=>`<span class="request-day-times"><b>${weekdays[schedule.weekday]}</b>: ${schedule.slots.map(slot=>timeNames[slot-1]).join(' / ')}</span>`).join('');
}

function requestDayDetails(r){return typeof r.schedule_details==='string'?JSON.parse(r.schedule_details):r.schedule_details||[]}
function knownLabs(){return section==='Semestre'&&tab==='Consultar semestre'?labScheduleSemesterLabs:state.labs}
function sortedLabs(includeInactive=false){return state.labs.filter(lab=>includeInactive||lab.active!==0).sort((a,b)=>a.name.localeCompare(b.name,'pt-BR',{numeric:true,sensitivity:'base'}))}
function labOptions(allowUnreserved=false){return '<option value="">Defina o laboratório</option>'+(allowUnreserved?'<option value="none">Laboratório não reservado para o dia</option>':'')+sortedLabs().map(l=>`<option value="${l.id}" ${l.is_incomplete?'style="color:#d93025"':''}>${esc(l.name)}${l.is_incomplete?' (Falta preencher: tipo)':''} · ${l.capacity==null?'Capacidade não informada':l.capacity+' lugares'}</option>`).join('')}
function approvalLabAvailability(r,day,lab){
 let special=false;
 const names=r.slot_names||state.slots;
 const interval=slot=>names[slot-1].split('–').map(time=>{const [hours,minutes]=time.split(':').map(Number);return hours*60+minutes});
 const overlaps=(left,right)=>left.some(a=>right.some(b=>{const [start,end]=interval(a),[otherStart,otherEnd]=interval(b);return start<otherEnd&&otherStart<end}));
 for(const other of state.requests){
  if(other.id===r.id||other.status!=='Aprovada'||other.active===0||other.semester_id!==r.semester_id)continue;
  const details=requestDayDetails(other);
  for(const date of day.dates){
   if(!other.dates.includes(date)||!requestLabsOnDate(other,date).includes(lab))continue;
   const slots=details.find(detail=>detail.dates.includes(date))?.slots||other.slots;
   if(!overlaps(day.slots,slots))continue;
   if(other.kind==='avulsa'||other.kind==='pontual'||other.extra_classes||requestLabIsException(other,date,lab))special=true;
   else return 'occupied';
  }
 }
 return special?'special':'free';
}
function availableLabsForDay(r,day){return sortedLabs().filter(lab=>approvalLabAvailability(r,day,lab.id)!=='occupied')}
function approvalLabsForMode(r,day,mode){
 if(mode==='shared')return sortedLabs().filter(lab=>reservationTiming(r).every(item=>approvalLabAvailability(r,item,lab.id)!=='occupied'));
 return mode?availableLabsForDay(r,day):sortedLabs();
}
function approvalDayLabOptions(r,day,freeOnly=false){
 const labs=approvalLabsForMode(r,day,freeOnly),emptyMessage=freeOnly==='shared'?'Não tem laboratório livre para todos os dias e tempos do pedido':'Não tem laboratório livre para esse dia';
 return '<option value="">Defina o laboratório</option><option value="none">Laboratório não reservado para o dia</option>'+(!labs.length&&freeOnly?`<option value="" disabled>${emptyMessage}</option>`:'')+labs.map(lab=>{
  const special=(freeOnly==='shared'?reservationTiming(r):[day]).some(item=>approvalLabAvailability(r,item,lab.id)==='special');
  return `<option value="${lab.id}" ${special?'data-special-lab':''} ${lab.is_incomplete?'style="color:#d93025"':special?'style="color:#b45309"':''}>${esc(lab.name)}${lab.is_incomplete?' (Falta preencher: tipo)':''} · ${lab.capacity==null?'Capacidade não informada':lab.capacity+' lugares'}${special?' · Avulsa / pontual / exceção':''}</option>`;
 }).join('');
}
function approvalLabFields(r,requestId=r.id){
 if(r.status==='Pendente')return `<div class="approval-labs"><div class="approval-availability-modes"><label class="separate-labs"><input type="checkbox" data-free-labs="${requestId}" data-field-id="${r.id}">Laboratórios disponíveis</label><label class="separate-labs"><input type="checkbox" data-individual-labs="${requestId}" data-field-id="${r.id}">Laboratórios disponíveis separadamente</label></div><div id="day-labs${r.id}" class="day-labs" data-always-separate>${reservationTiming(r).sort((a,b)=>a.weekday-b.weekday).map(day=>`<label>${weekdays[day.weekday]}<select id="lab${r.id}-day${day.weekday}" aria-label="Laboratório de ${weekdays[day.weekday]} para pedido ${requestId}">${approvalDayLabOptions(r,day)}</select><small data-no-free-day="${day.weekday}" role="status" hidden>Não tem laboratório livre para esse dia</small></label>`).join('')}</div></div>`;
 const details=requestDayDetails(r);return `<div class="approval-labs"><select id="lab${r.id}" aria-label="Laboratório para pedido ${r.id}">${labOptions()}</select>${details.length>1?`<label class="separate-labs"><input type="checkbox" id="separate-labs${r.id}" data-separate-labs="${r.id}">Definir um laboratório para cada dia</label><div id="day-labs${r.id}" class="day-labs" hidden>${details.map(d=>`<label>${weekdays[d.weekday]}<select id="lab${r.id}-day${d.weekday}" aria-label="Laboratório de ${weekdays[d.weekday]} para pedido ${r.id}">${labOptions(true)}</select></label>`).join('')}</div>`:''}</div>`;
}
function bindApprovalLabs(root=document){
 root.querySelectorAll('[data-separate-labs]').forEach(input=>input.onchange=()=>{root.querySelector('#lab'+input.dataset.separateLabs).hidden=input.checked;root.querySelector('#day-labs'+input.dataset.separateLabs).hidden=!input.checked});
 root.querySelectorAll('[data-free-labs]').forEach(input=>{
  const r=state.requests.find(row=>row.id===+input.dataset.freeLabs),fieldId=input.dataset.fieldId;
  const individual=root.querySelector('[data-individual-labs="'+input.dataset.freeLabs+'"][data-field-id="'+fieldId+'"]');
  const tint=select=>{select.style.color=select.selectedOptions[0]?.hasAttribute('data-special-lab')?'#b45309':''};
  const update=()=>{const mode=input.checked?'shared':individual.checked?'individual':false;for(const day of reservationTiming(r)){
   const select=root.querySelector('#lab'+fieldId+'-day'+day.weekday),previous=select.value;
   select.innerHTML=approvalDayLabOptions(r,day,mode);
   select.value=[...select.options].some(option=>option.value===previous)?previous:'';
   const message=select.parentElement.querySelector('[data-no-free-day]');
   message.textContent=mode==='shared'?'Não tem laboratório livre para todos os dias e tempos do pedido':'Não tem laboratório livre para esse dia';
   message.hidden=!mode||approvalLabsForMode(r,day,mode).length>0;
   select.onchange=()=>tint(select);tint(select);
  }};
  input.onchange=()=>{if(input.checked)individual.checked=false;update()};
  individual.onchange=()=>{if(individual.checked)input.checked=false;update()};update();
 });
}
function approvalPayload(id,root=document,fieldId=id){
 const r=state.requests.find(row=>row.id===id),always=root.querySelector('#day-labs'+fieldId+'[data-always-separate]');
 if(always||root.querySelector('#separate-labs'+fieldId)?.checked)return {id,allocations:(always?reservationTiming(r):requestDayDetails(r)).map(day=>{const value=root.querySelector('#lab'+fieldId+'-day'+day.weekday).value;return {weekday:day.weekday,lab:value==='none'?null:+value}})};
 return {id,lab:+root.querySelector('#lab'+fieldId).value};
}
function scheduledLab(detail,r){return detail&&Object.prototype.hasOwnProperty.call(detail,'lab')?detail.lab:r.lab??null}
function requestLabLabel(r){
 const details=requestDayDetails(r),released=['Reserva desfeita','Reserva removida','Reserva cancelada'].includes(r.status)?' (liberado)':'';
 if(details.length&&details.some(d=>Object.prototype.hasOwnProperty.call(d,'lab')))return details.map(d=>{const lab=scheduledLab(d,r);return `<span class="request-day-times"><b>${weekdays[d.weekday]}</b>: ${lab===null?'Laboratório não reservado para o dia':esc(knownLabs().find(l=>l.id===lab)?.name||'Laboratório não encontrado')}${lab===null?'':released}</span>`}).join('');
 return (r.lab?esc(knownLabs().find(l=>l.id===r.lab)?.name)+released:r.status==='Rejeitada'?'Não alocado (pedido rejeitado)':'Aguardando definição');
}

function requestExceptionsDisclosure(r){
 const groups=groupReservationExceptions(reservationExceptions(r));
 if(!groups.length)return '';
 const released=['Reserva desfeita','Reserva removida','Reserva cancelada'].includes(r.status)?' (liberado)':'';
 return `<details class="request-dates request-exceptions"><summary>Ver todas as exceções (${groups.length})</summary><p>${groups.map(group=>`${esc(exceptionLabName(group.lab))}${group.keep_original?' + laboratório original':''}${released}: ${group.dates.map(fmt).join(' · ')}`).join('<br>')}</p></details>`;
}

function bindReservationChanges(){
 document.querySelectorAll('[data-change-reservation]').forEach(button=>button.onclick=()=>openReservationChange(+button.dataset.changeReservation));
 document.querySelectorAll('[data-approve-exceptions]').forEach(button=>button.onclick=()=>{
  const id=+button.dataset.approveExceptions;
  openReservationChange(id,{approval:approvalPayload(id),editExceptions:true});
 });
}
function openPendingRequestEditor(id){
 if(!staff())return;
 const request=state.requests.find(row=>row.id===id&&row.status==='Pendente'&&row.active!==0);if(!request)return;
 document.querySelector('#pending-request-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='pending-request-dialog';dialog.className='admin-dialog';
 const draft={kind:request.kind,subject:request.subject,extra:!!request.extra_classes,dates:[...request.dates],slots:[...request.slots],title:request.title,days:{}};
 const existingDays=requestDayDetails(request);
 if(existingDays.length)existingDays.forEach(day=>{draft.days[day.weekday]={slots:[...day.slots],dates:[...day.dates]}});
 else request.dates.forEach(date=>{const weekday=(new Date(date+'T12:00:00').getDay()+6)%7;draft.days[weekday]??={slots:[...request.slots],dates:[]};draft.days[weekday].dates.push(date)});
 dialog.innerHTML=`<form><div class="modal-heading"><h2>Alterar pedido ${esc(requestCode(request))}</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div><p>O pedido continuará pendente após salvar as alterações.</p><label>Tipo<select name="kind">${[['avulsa','Avulsa'],['pontual','Pontual'],['semanal','Semanal']].map(([value,label])=>`<option value="${value}" ${value===draft.kind?'selected':''}>${label}</option>`).join('')}</select></label><label data-pending-subject-label>Disciplina<select name="subject"><option value="">Selecione</option>${state.subjects.filter(subject=>subject.active!==0).map(subject=>`<option value="${subject.id}" ${subject.id===draft.subject?'selected':''}>${esc(subject.name)} — ${esc(state.courses.find(course=>course.id===subject.course)?.name||'')} · ${esc(subject.semester||'')} · ${esc(subject.period||'')}</option>`).join('')}</select></label><label data-pending-extra-label class="separate-labs"><input type="checkbox" name="extra" ${draft.extra?'checked':''}>Aulas extras</label><div data-pending-fields></div>${requestNotesField(request.programs_notes)}<div data-pending-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Salvar alterações</button></div></form>`;
 const fields=dialog.querySelector('[data-pending-fields]');
 const slots=(selected,name,allowed)=>`<div class="slots">${allowed.map(slot=>`<label class="slot"><input type="checkbox" ${name} value="${slot}" ${selected.includes(slot)?'checked':''}>${esc(state.slots[slot-1])}</label>`).join('')}</div>`;
 const dates=(values,key)=>`<div class="datechips">${values.map(date=>`<button type="button" class="secondary" data-remove-pending-date="${key}" data-date="${date}">${fmt(date)} ×</button>`).join('')}</div><div class="pending-date-add"><input type="date" data-pending-date="${key}" min="${state.semester.start}" max="${state.semester.end}" aria-label="Adicionar data"><button type="button" class="secondary" data-add-pending-date="${key}">Adicionar data</button></div>`;
 function capture(){
  const title=fields.querySelector('[name=title]');if(title){draft.title=title.value;draft.slots=[...fields.querySelectorAll('[data-pending-avulsa-slot]:checked')].map(input=>+input.value)}
  fields.querySelectorAll('[data-pending-day]').forEach(field=>{const day=+field.dataset.pendingDay;draft.days[day]??={dates:[],slots:[]};draft.days[day].slots=[...field.querySelectorAll('input[type=checkbox]:checked')].map(input=>+input.value)});
 }
 function redraw(){
  const subject=state.subjects.find(row=>row.id===draft.subject),allSlots=state.slots.map((_,index)=>index+1);
  dialog.querySelector('[data-pending-subject-label]').hidden=draft.kind==='avulsa';dialog.querySelector('[name=subject]').required=draft.kind!=='avulsa';
  dialog.querySelector('[data-pending-extra-label]').hidden=draft.kind!=='pontual';
  if(draft.kind==='avulsa')fields.innerHTML=`${inputField('Atividade','title',draft.title,'text','maxlength="120"')}${slots(draft.slots,'data-pending-avulsa-slot',allSlots)}${dates(draft.dates,'avulsa')}`;
  else if(!subject)fields.innerHTML='<p>Selecione a disciplina para editar os dias e tempos.</p>';
  else{
   const schedules=draft.kind==='pontual'&&draft.extra?weekdays.map((_,weekday)=>({weekday,slots:allSlots})):subjectSchedules(subject);
   fields.innerHTML=`<p>Professor: ${esc(state.users?.find(user=>user.id===subject.professor)?.name||'Professor indefinido')}</p>${schedules.map(schedule=>{const selected=draft.days[schedule.weekday]||{slots:[],dates:[]};return `<fieldset data-pending-day="${schedule.weekday}"><legend>${weekdays[schedule.weekday]}</legend>${slots(selected.slots,'data-pending-edit-slot',schedule.slots)}${draft.kind==='pontual'?dates(selected.dates,String(schedule.weekday)):'<small>Repetir durante o semestre em exercício.</small>'}</fieldset>`}).join('')}`;
  }
  fields.querySelectorAll('[data-remove-pending-date]').forEach(button=>button.onclick=()=>{capture();const key=button.dataset.removePendingDate;if(key==='avulsa')draft.dates=draft.dates.filter(date=>date!==button.dataset.date);else draft.days[+key].dates=draft.days[+key].dates.filter(date=>date!==button.dataset.date);redraw()});
  fields.querySelectorAll('[data-add-pending-date]').forEach(button=>button.onclick=()=>{
   capture();const key=button.dataset.addPendingDate,input=fields.querySelector(`[data-pending-date="${key}"]`),day=input.value;
   if(!day||!input.checkValidity()){input.reportValidity();return}
   if(key!=='avulsa'&&(new Date(day+'T12:00:00').getDay()+6)%7!==+key){dialog.querySelector('[data-pending-error]').textContent='Escolha uma data de '+weekdays[+key]+'.';return}
   if(key==='avulsa')draft.dates=[...new Set([...draft.dates,day])].sort();else{draft.days[+key]??={slots:[],dates:[]};draft.days[+key].dates=[...new Set([...draft.days[+key].dates,day])].sort()}
   dialog.querySelector('[data-pending-error]').textContent='';redraw();
  });
 }
 dialog.querySelector('[name=kind]').onchange=event=>{capture();draft.kind=event.target.value;redraw()};
 dialog.querySelector('[name=subject]').onchange=event=>{draft.subject=+event.target.value;draft.days={};redraw()};
 dialog.querySelector('[name=extra]').onchange=event=>{capture();draft.extra=event.target.checked;redraw()};
 dialog.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>dialog.close());dialog.onclose=()=>dialog.remove();document.body.append(dialog);redraw();dialog.showModal();
 dialog.querySelector('form').onsubmit=async event=>{
  event.preventDefault();capture();const payload={id,kind:draft.kind,subject:draft.subject,programs_notes:dialog.querySelector('[name=programs_notes]').value,extra_classes:draft.kind==='pontual'&&draft.extra,confirmed:true};
  if(draft.kind==='avulsa'){payload.title=dialog.querySelector('[name=title]').value;payload.dates=draft.dates;payload.slots=[...fields.querySelectorAll('[data-pending-avulsa-slot]:checked')].map(input=>+input.value)}
  else payload.schedules=[...fields.querySelectorAll('[data-pending-day]')].map(field=>({weekday:+field.dataset.pendingDay,slots:[...field.querySelectorAll('input[type=checkbox]:checked')].map(input=>+input.value),dates:draft.days[+field.dataset.pendingDay]?.dates||[]})).filter(day=>day.slots.length);
  if(!window.confirm('Você deseja realmente salvar as alterações deste pedido?'))return;
  const button=dialog.querySelector('[type=submit]');button.disabled=true;
  try{await api('edit-request',payload);state=await api('state');dialog.close();render();notify('Pedido alterado. Ele continua pendente de efetivação.')}catch(error){dialog.querySelector('[data-pending-error]').textContent=error.message;button.disabled=false}
 };
}
function reservationTiming(r){
 const details=requestDayDetails(r);
 if(details.length)return details.map(({weekday,dates,slots})=>({weekday,dates,slots}));
 const groups=new Map();
 for(const date of r.dates){
  const weekday=(new Date(date+'T12:00:00').getDay()+6)%7;
  if(!groups.has(weekday))groups.set(weekday,{weekday,dates:[],slots:r.slots});
  groups.get(weekday).dates.push(date);
 }
 return [...groups.values()];
}
function reservationTimingDates(r,original,draft){
 if(!draft)return r.dates;
 if(r.kind!=='semanal')return [...new Set(draft.flatMap(day=>day.dates))].sort();
 return draft.flatMap((day,index)=>{
  if(day.weekday===original[index].weekday)return original[index].dates;
  const dates=[];
  const current=new Date(state.semester.start+'T12:00:00Z'),end=new Date(state.semester.end+'T12:00:00Z');
  current.setUTCDate(current.getUTCDate()+(day.weekday+7-(current.getUTCDay()+6)%7)%7);
  while(current<=end){dates.push(current.toISOString().slice(0,10));current.setUTCDate(current.getUTCDate()+7)}
  return dates;
 }).sort();
}
function reservationTimingFields(r,original,draft){
 const subject=state.subjects.find(subject=>subject.id===r.subject);
 const unrestricted=!subject||(r.kind==='pontual'&&r.extra_classes);
 return `<details open><summary>Editar dias e horários</summary>${original.map((day,index)=>{
  const selected=draft?.[index]||day;
  const dates=r.kind==='semanal'?`<label>Dia da semana<select data-change-weekday>${weekdays.map((name,weekday)=>`<option value="${weekday}" ${weekday===selected.weekday?'selected':''}>${name}</option>`).join('')}</select></label>`:
   `<div class="grid">${selected.dates.map(date=>`<label>Data<input type="date" data-change-date value="${esc(date)}" min="${state.semester.start}" max="${state.semester.end}" required></label>`).join('')}</div>`;
  const slots=state.slots.map((name,index)=>{
   const slot=index+1,checked=selected.slots.includes(slot);
   return unrestricted||checked||slotAllowedInPeriod(subject.period,slot)?`<label class="slot"><input type="checkbox" data-change-slot value="${slot}" ${checked?'checked':''}>${esc(name)}</label>`:'';
  }).join('');
  return `<fieldset data-change-timing><legend>${weekdays[day.weekday]}</legend>${dates}<div class="slots">${slots}</div></fieldset>`;
 }).join('')}<label class="separate-labs"><input type="checkbox" id="reservation-available-labs">Mostrar laboratórios disponíveis</label></details>`;
}
function openReservationChange(id,options={}){
  if(!staff())return;
  const approving=!!options.approval,r=state.requests.find(row=>row.id===id&&row.status===(approving?'Pendente':'Aprovada'));
  if(!r)return;
  const allocation=options.approval||options.draft;
  const originalTiming=approving?[]:reservationTiming(r);
  document.querySelector('#change-reservation-dialog')?.remove();
  const dialog=document.createElement('dialog'),fieldId='edit-'+id;dialog.id='change-reservation-dialog';dialog.className='admin-dialog';
  dialog.innerHTML=`<form><div class="modal-heading"><h2>${approving?'Definir exceções e aprovar':'Alterar reserva'} R${esc(id)}</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div><p>${esc(r.title)}</p><p>${requestSlotsLabel(r)}</p>${approving?'':reservationTimingFields(r,originalTiming,allocation?.timing)}${requestNotesField(allocation?.programs_notes??r.programs_notes)}${approvalLabFields({...r,id:fieldId},r.id)}<label class="separate-labs"><input type="checkbox" id="reservation-exceptions-toggle">Exceção</label><div id="reservation-exceptions" hidden><label class="separate-labs"><input type="checkbox" id="reservation-exception-available-labs">Mostrar laboratórios disponíveis</label><p>Escolha as datas e o laboratório de cada grupo. Para reservar também o laboratório habitual nessas datas, marque Manter laboratório original. Os demais dias mantêm a alocação habitual.</p><div id="reservation-exception-dates" class="reservation-exception-dates"></div><label class="separate-labs"><input type="checkbox" id="reservation-keep-original">Manter laboratório original</label><label>Laboratório para as datas selecionadas<select id="reservation-exception-lab">${labOptions()}<option value="none">Sem laboratório</option></select></label><button type="button" class="secondary" id="add-reservation-exception">Adicionar grupo de dias</button><div id="reservation-exception-groups" aria-live="polite"></div></div><div class="reservation-change-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">${approving?'Aprovar com exceções':'Salvar alteração'}</button></div></form>`;
  document.body.append(dialog);dialog.onclose=()=>dialog.remove();
  dialog.querySelectorAll('[data-close]').forEach(close=>close.onclick=()=>dialog.close());
  const details=r.status==='Pendente'?reservationTiming(r):requestDayDetails(r),separate=dialog.querySelector('[data-separate-labs]');
  const commonLab=dialog.querySelector('#lab'+fieldId);if(commonLab)commonLab.value=String(allocation?.lab||r.lab||'');
  details.forEach(d=>{const select=dialog.querySelector('#lab'+fieldId+'-day'+d.weekday);const chosen=allocation?.allocations?.find(item=>item.weekday===d.weekday);const lab=chosen?chosen.lab:allocation&&Object.prototype.hasOwnProperty.call(allocation,'lab')?allocation.lab:scheduledLab(d,r);if(select)select.value=lab===null?'none':String(lab??'')});
  bindApprovalLabs(dialog);
  if(separate){separate.checked=!!allocation?.allocations||details.some(d=>Object.prototype.hasOwnProperty.call(d,'lab')&&d.lab===null)||new Set(details.map(d=>scheduledLab(d,r))).size>1;separate.onchange()}
  const exceptionDates=reservationTimingDates(r,originalTiming,allocation?.timing);
  const exceptions=(allocation?.exceptions??reservationExceptions(r)).filter(item=>exceptionDates.includes(item.date));
  bindReservationExceptions(dialog,{...r,dates:exceptionDates,lab_exceptions:exceptions});
  if(options.editExceptions){
   const toggle=dialog.querySelector('#reservation-exceptions-toggle');
   toggle.checked=true;toggle.onchange();
  }
  if(options.conflicts?.length)selectConflictDates(dialog,options.conflicts);
  bindReservationEditorAvailability(dialog,r,originalTiming,fieldId);
  dialog.showModal();
  dialog.querySelector('form').onsubmit=async event=>{
   event.preventDefault();const submit=dialog.querySelector('[type=submit]');submit.disabled=true;
   let payload;
   try{
    payload={...approvalPayload(id,dialog,fieldId),programs_notes:dialog.querySelector('[name=programs_notes]').value,exceptions:reservationExceptionPayload(dialog)};
    if(payload.exceptions.some(item=>item.keep_original)||new Set(payload.exceptions.map(item=>item.date)).size<payload.exceptions.length){
     const status=await api('status');
     if(!status.multiple_exception_labs)throw Error('A atualização de exceções está pronta. Reinicie o computador para ativar o suporte a vários laboratórios na mesma data.');
    }
    if(!approving){
     const timing=reservationChangeTiming(dialog,r,originalTiming);
     if(timing.some(day=>!day.slots.length))throw Error('Selecione pelo menos um horário para cada dia.');
     if(JSON.stringify(timing)!==JSON.stringify(originalTiming))payload.timing=timing;
    }
    await api(approving?'approve':'change-reservation-labs',payload);
    dialog.close();state=await api('state');render();notify(approving?'Reserva aprovada com exceções.':'Alterações da reserva salvas.');
   }
   catch(error){if(error.blocking){dialog.close();showReservationConflicts(error,id,{});return}const box=dialog.querySelector('.reservation-change-error');box.innerHTML=`<div class="error">${esc(error.message)}${reservationConflictDetails(error.conflicts)}</div>`;if(error.canAdjustWeekly||error.canCreateException)showReservationConflicts(error,id,payload,{reassign:!approving});submit.disabled=false}
  };
}
function reservationChangeTiming(dialog,r,original){
 return [...dialog.querySelectorAll('[data-change-timing]')].map((field,index)=>({
  weekday:r.kind==='semanal'?+field.querySelector('[data-change-weekday]').value:original[index].weekday,
  dates:r.kind==='semanal'?original[index].dates:[...field.querySelectorAll('[data-change-date]')].map(input=>input.value).filter(Boolean),
  slots:[...field.querySelectorAll('[data-change-slot]:checked')].map(input=>+input.value)
 }));
}
function reservationAvailabilityDraft(dialog,r,original,fieldId){
 const editing=!!dialog.querySelector('[data-change-timing]');
 const timing=editing?reservationChangeTiming(dialog,r,original):reservationTiming(r);
 const dates=editing?reservationTimingDates(r,original,timing):r.dates;
 const allocation=approvalPayload(r.id,dialog,fieldId);
 const details=timing.map((day,index)=>{
  const oldWeekday=original[index]?.weekday??day.weekday;
  const selected=allocation.allocations?.find(item=>item.weekday===oldWeekday);
  const lab=selected?selected.lab:Object.prototype.hasOwnProperty.call(allocation,'lab')?allocation.lab:requestBaseLabOnDate(r,day.dates[0]);
  return {...day,lab,dates:r.kind==='semanal'?dates.filter(date=>(new Date(date+'T12:00:00').getDay()+6)%7===day.weekday):day.dates};
 });
 return {...r,dates:[...new Set(dates)],schedule_details:details,slots:[...new Set(details.flatMap(day=>day.slots))]};
}
function bindReservationEditorAvailability(dialog,r,original,fieldId){
 const normal=dialog.querySelector('#reservation-available-labs'),exception=dialog.querySelector('#reservation-exception-available-labs');
 const dates=dialog.querySelector('#reservation-exception-dates'),exceptionSelect=dialog.querySelector('#reservation-exception-lab');
 function populate(select,draft,days,enabled,allowNone=true,accept=()=>true){
  const previous=select.value||select.dataset.availabilityPrevious||'',ready=days.length&&days.every(day=>day.dates.length&&day.slots.length);
  if(enabled&&!ready){if(previous)select.dataset.availabilityPrevious=previous}
  else delete select.dataset.availabilityPrevious;
  const labs=sortedLabs().filter(lab=>!enabled||(ready&&days.every(day=>approvalLabAvailability(draft,day,lab.id)!=='occupied')&&accept(lab.id)));
  const message=ready?'Não tem laboratório livre para esse dia':'Selecione datas e tempos para consultar os laboratórios disponíveis';
  select.innerHTML='<option value="">Defina o laboratório</option>'+(allowNone?'<option value="none">Sem laboratório</option>':'')+(!labs.length&&enabled?`<option value="" disabled>${message}</option>`:'')+labs.map(lab=>{
   const special=days.some(day=>approvalLabAvailability(draft,day,lab.id)==='special');
   return `<option value="${lab.id}" ${special?'data-special-lab style="color:#b45309"':''}>${esc(lab.name)} · ${lab.capacity==null?'Capacidade não informada':lab.capacity+' lugares'}${special?' · Avulsa / pontual / exceção':''}</option>`;
  }).join('');
  select.value=[...select.options].some(option=>option.value===previous)?previous:'';
  select.style.color=select.selectedOptions[0]?.hasAttribute('data-special-lab')?'#b45309':'';
 }
 const update=()=>{
  // Read allocations before rebuilding any select, including a temporarily
  // invalid choice which should be cleared by the availability filter.
  let draft=reservationAvailabilityDraft(dialog,r,original,fieldId);
  if(normal){
   const common=dialog.querySelector('#lab'+fieldId);
   if(common)populate(common,draft,draft.schedule_details,normal.checked,false);
   original.forEach((day,index)=>{
    const select=dialog.querySelector('#lab'+fieldId+'-day'+day.weekday);
    if(select)populate(select,draft,[draft.schedule_details[index]],normal.checked);
   });
   draft=reservationAvailabilityDraft(dialog,r,original,fieldId);
  }
  const selected=new Set([...dates.querySelectorAll('input:checked')].map(input=>input.value));
  const existing=[...dates.querySelectorAll('input')].map(input=>input.value);
  const next=[...draft.dates].sort();
  if(JSON.stringify(existing)!==JSON.stringify(next))dates.innerHTML=next.map(day=>`<label><input type="checkbox" data-exception-date value="${esc(day)}" ${selected.has(day)?'checked':''}>${fmt(day)} · ${weekdays[(new Date(day+'T12:00:00').getDay()+6)%7]}</label>`).join('');
  const selectedDates=[...dates.querySelectorAll('input:checked')].map(input=>input.value);
  const days=draft.schedule_details.map(day=>({...day,dates:day.dates.filter(date=>selectedDates.includes(date))})).filter(day=>day.dates.length);
  const groups=dialog.reservationExceptionGroups||[];
  const keep=dialog.querySelector('#reservation-keep-original').checked;
  const accept=lab=>!selectedDates.some(date=>groups.some(group=>group.dates.includes(date)&&(group.lab===lab||group.lab===null))||((keep||groups.some(group=>group.keep_original&&group.dates.includes(date)))&&requestBaseLabOnDate(draft,date)===lab));
  populate(exceptionSelect,draft,days,exception.checked,true,accept);
 };
 dialog.updateReservationLabFilters=update;
 dialog.addEventListener('change',update);
 update();
}
function selectConflictDates(dialog,conflicts){
 const toggle=dialog.querySelector('#reservation-exceptions-toggle');toggle.checked=true;toggle.onchange();
 const dates=new Set(conflicts.map(item=>item.date));
 dialog.querySelectorAll('[data-exception-date]').forEach(input=>input.checked=dates.has(input.value));
}
function weeklyNoLabPayload(error,id,approval){
 const payload={...approval,id};
 if(error.canCreateException){
  const weekly=state.requests.find(row=>row.id===id);
  const draft={...weekly,schedule_details:reservationTiming(weekly).map(day=>{const allocation=approval.allocations?.find(item=>item.weekday===day.weekday);return {...day,lab:allocation?allocation.lab:Object.prototype.hasOwnProperty.call(approval,'lab')?approval.lab:requestBaseLabOnDate(weekly,day.dates[0])}})};
  let exceptions=approval.exceptions??reservationExceptions(weekly||{});
  for(const conflict of error.conflicts){
   if(['avulsa','pontual'].includes(conflict.kind)||conflict.is_exception){
    const remaining=requestLabsOnDate({...draft,lab_exceptions:exceptions},conflict.date).filter(lab=>lab!==conflict.lab);
    exceptions=[...exceptions.filter(item=>item.date!==conflict.date),...reservationExceptionEntriesForLabs(draft,conflict.date,remaining)];
   }
  }
  payload.exceptions=exceptions;
 }
 if(error.canAdjustWeekly){
  const affected=new Map();
  for(const conflict of error.conflicts){
   if(!conflict.can_adjust_weekly)continue;
   if(!affected.has(conflict.reservation))affected.set(conflict.reservation,new Set());
   affected.get(conflict.reservation).add(conflict.date);
  }
  payload.conflict_resolutions=[...affected].map(([id,dates])=>({id,exceptions:[...dates].map(date=>({date,lab:null}))}));
 }
 return payload;
}
function showReservationConflicts(error,id,approval,options={}){
 if(error.blocking){showBlockedReservation(error);return}
 document.querySelector('#reservation-conflict-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='reservation-conflict-dialog';dialog.className='admin-dialog';
 const canSkip=error.canCreateException||error.canAdjustWeekly;
 dialog.innerHTML=`<h2>Conflito de laboratório</h2><p>${esc(error.message)}</p>${reservationConflictDetails(error.conflicts)}${canSkip?'<p>Deseja marcar as datas em conflito como exceções na reserva semanal? O laboratório em conflito será liberado para a semanal nessas datas. Os demais laboratórios dela continuarão reservados.</p>':''}<div data-conflict-save-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Voltar</button>${error.canCreateException?'<button type="button" class="secondary" data-create-exceptions>Editar exceções</button>':''}${error.canAdjustWeekly?'<button type="button" class="secondary" data-adjust-weekly>Escolher outro laboratório</button>':''}${canSkip?'<button type="button" data-skip-weekly-days>Confirmar exceções</button>':''}</div>`;
 document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();
 dialog.querySelector('[data-create-exceptions]')?.addEventListener('click',()=>{dialog.close();openReservationChange(id,{...(options.reassign?{draft:approval}:{approval}),conflicts:error.conflicts})});
 const skip=dialog.querySelector('[data-skip-weekly-days]');
 if(skip)skip.onclick=async()=>{
  skip.disabled=true;
  try{
   await approveReservationKeepingPosition(id,weeklyNoLabPayload(error,id,approval),options.reassign?'change-reservation-labs':'approve');
   dialog.close();document.querySelector('#change-reservation-dialog')?.close();
   notify('Reserva salva. As datas em conflito foram registradas como exceções na semanal.');
  }catch(saveError){
   dialog.querySelector('[data-conflict-save-error]').innerHTML=`<div class="error">${esc(saveError.message)}${reservationConflictDetails(saveError.conflicts)}</div>`;
   skip.disabled=false;
  }
 };
 dialog.querySelector('[data-adjust-weekly]')?.addEventListener('click',()=>{dialog.close();openWeeklyConflictAdjustment(error,id,approval,options)});dialog.showModal();
}
function exceptionLabName(lab){return lab===null?'Sem laboratório':knownLabs().find(item=>item.id===lab)?.name||'Laboratório não encontrado'}

function reservationExceptions(r){return typeof r.lab_exceptions==='string'?JSON.parse(r.lab_exceptions):r.lab_exceptions||[]}
function groupReservationExceptions(exceptions){
 const groups=new Map();
 exceptions.forEach(item=>{const key=JSON.stringify([item.lab,!!item.keep_original]);if(!groups.has(key))groups.set(key,{lab:item.lab,keep_original:!!item.keep_original,dates:[]});groups.get(key).dates.push(item.date)});
 return [...groups.values()].map(group=>({...group,dates:[...new Set(group.dates)].sort()}));
}
function bindReservationExceptions(dialog,r){
 const keepOriginal=dialog.querySelector('#reservation-keep-original');
 const toggle=dialog.querySelector('#reservation-exceptions-toggle'),area=dialog.querySelector('#reservation-exceptions'),dates=dialog.querySelector('#reservation-exception-dates'),groups=dialog.querySelector('#reservation-exception-groups'),lab=dialog.querySelector('#reservation-exception-lab');
 dialog.reservationExceptionGroups=groupReservationExceptions(reservationExceptions(r));
 dates.innerHTML=[...r.dates].sort().map(day=>`<label><input type="checkbox" data-exception-date value="${esc(day)}">${fmt(day)} · ${weekdays[(new Date(day+'T12:00:00').getDay()+6)%7]}</label>`).join('');
 function renderGroups(){
  groups.innerHTML=dialog.reservationExceptionGroups.map((group,index)=>`<fieldset class="reservation-exception-group"><legend>Exceção · ${esc(exceptionLabName(group.lab))}${group.keep_original?' · Mantém laboratório original':''}</legend><p>${group.dates.map(fmt).join(' · ')}</p><button type="button" class="secondary" data-remove-exception-group="${index}">Remover grupo</button></fieldset>`).join('');
  groups.querySelectorAll('[data-remove-exception-group]').forEach(button=>button.onclick=()=>{dialog.reservationExceptionGroups.splice(+button.dataset.removeExceptionGroup,1);renderGroups()});
  dialog.updateReservationLabFilters?.();
 }
 toggle.checked=dialog.reservationExceptionGroups.length>0;
 const update=()=>{area.hidden=!toggle.checked;area.querySelectorAll('select,input,button').forEach(control=>control.disabled=!toggle.checked)};
 toggle.onchange=update;
 dialog.querySelector('#add-reservation-exception').onclick=()=>{
  const selected=[...dates.querySelectorAll('input:checked')].map(input=>input.value),error=dialog.querySelector('.reservation-change-error');
  if(!selected.length||!lab.value){error.textContent='Selecione uma ou mais datas e o laboratório do grupo.';return}
  const value=lab.value==='none'?null:+lab.value,keep=keepOriginal.checked;
  const previous=dialog.reservationExceptionGroups.flatMap(group=>group.dates.map(date=>({date,lab:group.lab,...(group.keep_original?{keep_original:true}:{})})));
  if(selected.some(date=>previous.some(item=>item.date===date&&item.lab===value))){error.textContent='Esta data já está em um grupo com o mesmo laboratório.';return}
  if((value===null&&(keep||selected.some(date=>previous.some(item=>item.date===date))))||selected.some(date=>previous.some(item=>item.date===date&&item.lab===null))){error.textContent='Sem laboratório não pode ser combinado com outros laboratórios na mesma data.';return}
  const allocation=approvalPayload(r.id,dialog,'edit-'+r.id);
  const original=day=>allocation.allocations?allocation.allocations.find(item=>item.weekday===(new Date(day+'T12:00:00').getDay()+6)%7)?.lab:allocation.lab;
  if(selected.some(date=>(keep||previous.some(item=>item.date===date&&item.keep_original))&&(value===original(date)||previous.some(item=>item.date===date&&item.lab===original(date))))){error.textContent='O laboratório original já está reservado para esta data.';return}
  dialog.reservationExceptionGroups=groupReservationExceptions([...previous,...selected.map(date=>({date,lab:value,...(keep?{keep_original:true}:{})}))]);
  dates.querySelectorAll('input').forEach(input=>input.checked=false);lab.value='';keepOriginal.checked=false;error.textContent='';renderGroups();
 };
 renderGroups();update();
}
function reservationExceptionPayload(dialog){
 if(!dialog.querySelector('#reservation-exceptions-toggle').checked)return [];
 if(dialog.querySelector('#reservation-exception-dates input:checked')||dialog.querySelector('#reservation-exception-lab').value||dialog.querySelector('#reservation-keep-original').checked)throw Error('Clique em “Adicionar grupo de dias” para incluir as datas selecionadas.');
 const groups=dialog.reservationExceptionGroups||[];
 if(!groups.length)throw Error('Adicione pelo menos um grupo de dias para a exceção, ou desmarque a opção Exceção.');
 return groups.flatMap(group=>group.dates.map(date=>({date,lab:group.lab,...(group.keep_original?{keep_original:true}:{})})));
}

function bindReservationRemovals(){
 document.querySelectorAll('[data-remove-reservation]').forEach(button=>button.onclick=()=>{
  if(!staff())return;
  const id=+button.dataset.removeReservation,r=state.requests.find(row=>row.id===id&&row.status==='Aprovada');
  if(!r)return;
  document.querySelector('#remove-reservation-dialog')?.remove();
  const dialog=document.createElement('dialog');dialog.id='remove-reservation-dialog';dialog.className='admin-dialog';
  dialog.innerHTML=`<h2>Remover reserva R${esc(id)}?</h2><p>${esc(r.title)}</p><p>A reserva ficará com o status “Reserva removida”. Todos os dias, inclusive as exceções, serão liberados na consulta dos laboratórios. O histórico será preservado.</p><div class="reservation-removal-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Voltar</button><button type="button" class="delete-button" data-confirm-removal>Remover reserva</button></div>`;
  document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  const submit=dialog.querySelector('[data-confirm-removal]');submit.onclick=async()=>{
   submit.disabled=true;
   try{await api('remove-reservation',{id,confirmed:true});dialog.close();state=await api('state');render();notify('Reserva removida. Horários liberados nos laboratórios.');}
   catch(error){dialog.querySelector('.reservation-removal-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false}
  };
 });
}

function openWeeklyConflictAdjustment(error,id,payload,options={}){
 const grouped=new Map();
 error.conflicts.filter(item=>item.can_adjust_weekly).forEach(item=>{if(!grouped.has(item.reservation))grouped.set(item.reservation,new Set());grouped.get(item.reservation).add(item.date)});
 if(!grouped.size||!staff())return;
 document.querySelector('#weekly-conflict-adjustment')?.remove();
 const dialog=document.createElement('dialog');dialog.id='weekly-conflict-adjustment';dialog.className='admin-dialog';
 dialog.innerHTML=`<form><h2>Exceção na aula semanal</h2><p>Escolha o laboratório que substituirá a alocação em conflito nessas datas. Os demais laboratórios da semanal serão preservados. A reserva será salva junto com esse ajuste.</p>${[...grouped].map(([rid,dates])=>`<fieldset data-weekly-resolution="${rid}"><legend>Reserva semanal ${esc(requestCode(state.requests.find(request=>request.id===+rid)||{id:rid}))}</legend><p>${[...dates].sort().map(fmt).join(' · ')}</p><label>Laboratório nessas datas<select required>${labOptions()}<option value="none">Sem laboratório</option></select></label></fieldset>`).join('')}<div class="weekly-conflict-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Salvar reserva e exceções</button></div></form>`;
 document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
 dialog.querySelector('form').onsubmit=async event=>{
  event.preventDefault();const submit=dialog.querySelector('[type=submit]');submit.disabled=true;
  const resolutions=[...dialog.querySelectorAll('[data-weekly-resolution]')].map(field=>{const rid=+field.dataset.weeklyResolution,value=field.querySelector('select').value;return {id:rid,exceptions:[...grouped.get(rid)].map(date=>({date,lab:value==='none'?null:+value}))}});
  try{await api(options.reassign?'change-reservation-labs':'approve',{...payload,id,conflict_resolutions:resolutions});dialog.close();document.querySelector('#change-reservation-dialog')?.close();state=await api('state');render();notify('Reserva salva e exceções da semanal registradas.');}
  catch(error){if(error.blocking){dialog.close();document.querySelector('#change-reservation-dialog')?.close();showBlockedReservation(error);return}dialog.querySelector('.weekly-conflict-error').innerHTML=`<div class="error">${esc(error.message)}${reservationConflictDetails(error.conflicts)}</div>`;submit.disabled=false}
 };
}

function showBlockedReservation(error){
 document.querySelector('#reservation-conflict-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='reservation-conflict-dialog';dialog.className='admin-dialog';
 dialog.innerHTML=`<h2>Horário já reservado</h2><p>${esc(error.message)}</p>${reservationConflictDetails(error.conflicts)}<div class="modal-actions"><button type="button" data-close>Fechar</button></div>`;
 document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
}

function reservationConflictDetails(conflicts){
 if(!conflicts?.length)return '';
 const groups=new Map();
 conflicts.forEach(item=>{const key=JSON.stringify([item.request_id,item.reservation,item.lab,item.times||[]]);if(!groups.has(key))groups.set(key,{...item,dates:[]});groups.get(key).dates.push(item.date)});
 return `<div class="reservation-conflict-details">${[...groups.values()].map(item=>`<p><b>${esc(item.request_origin||'R')}${esc(item.request_display_id??item.request_id)} — ${esc(item.request_title||'Disciplina / atividade')}</b><br>Conflita com <b>${esc(item.reservation_origin||'R')}${esc(item.reservation_display_id??item.reservation)} — ${esc(item.reservation_title||'Disciplina / atividade')}</b><br>${esc(item.lab_name||knownLabs().find(lab=>lab.id===item.lab)?.name||'Laboratório')} · ${[...new Set(item.dates)].sort().map(fmt).join(' · ')}${item.times?.length?'<br>'+item.times.map(esc).join(' / '):''}</p>`).join('')}</div>`;
}

let reservationFilters={},reservationFiltersOpen=false,reservationFiltersUser=null,reservationDayOnly=false;
function ensureReservationFilters(){
 if(reservationFiltersUser!==state.user.id){reservationFilters={};reservationFiltersOpen=false;reservationDayOnly=false;reservationFiltersUser=state.user.id}
}
function reservationRequesterKey(r){return r.requested_by!=null?String(r.requested_by):r.requested_by_name||r.requester_name?'name:'+(r.requested_by_name||r.requester_name):'none'}
function reservationFilterControl(options={}){
 const filterLabs=[...knownLabs()].sort((a,b)=>a.name.localeCompare(b.name,'pt-BR',{numeric:true,sensitivity:'base'}));
 const professors=new Map(),courses=new Map(),requesters=new Map();
 (options.requests||state.requests).forEach(r=>{if(r.owner!=null)professors.set(String(r.owner),r.professor);if(r.course_id!=null)courses.set(String(r.course_id),r.course);requesters.set(reservationRequesterKey(r),r.requested_by_name||r.requester_name||'Solicitante indefinido')});
 const field=(key,label,options)=>`<label>${label}<select data-reservation-filter="${key}"><option value="">Todos</option>${(['weekday','slot'].includes(key)?options:sortOptions(options)).map(([value,text])=>`<option value="${esc(value)}" ${String(reservationFilters[key]??'')===String(value)?'selected':''}>${esc(text)}</option>`).join('')}</select></label>`;
 return `<div class="reservation-filter-bar"><details class="reservation-filters" id="reservation-filters" ${reservationFiltersOpen?'open':''}><summary>Filtros<button type="button" class="secondary filter-clear-button" id="clear-reservation-filters">Limpar filtros</button></summary><div class="reservation-filter-fields">${section==='Semestre'?'':adminSemesterFilterField('reservations')}${options.fixedDay?'':field('weekday','Dia da semana',weekdays.map((day,index)=>[index,day]))}${field('slot','Tempos',(section==='Semestre'&&tab==='Consultar semestre'?labScheduleSemesterSlots:state.slots).map((slot,index)=>[index+1,slot]))}${field('lab','Laboratório',[...filterLabs.map(lab=>[lab.id,lab.name]),['none','Sem laboratório']])}${field('kind','Tipo',[['semanal','Semanal'],['pontual','Pontual'],['avulsa','Avulsa']])}${field('status','Status',['Pendente','Aprovada','Rejeitada','Reserva desfeita','Reserva removida','Reserva cancelada'].map(status=>[status,status]))}${field('professor','Professor',[...professors,['none','Professor indefinido']])}${field('requester','Solicitante',[...requesters])}${field('course','Curso',[...courses,['none','Sem curso vinculado']])}</div></details>${options.fixedDay||!staff()?'':`<label class="reservation-day-only"><input type="checkbox" id="reservation-day-only" ${reservationDayOnly?'checked':''}>Mostrar só reservas do dia</label>`}</div>`;
}
function bindReservationFilters(){
 bindAdminSemesterFilters();
 const panel=document.querySelector('#reservation-filters');if(!panel)return;
 panel.ontoggle=()=>reservationFiltersOpen=panel.open;
 panel.querySelectorAll('select,button').forEach(control=>control.disabled=reservationDayModeActive()&&control.dataset.reservationFilter!=='status'&&!control.hasAttribute('data-admin-semester-filter')&&!control.classList.contains('filter-clear-button'));
 const dayOnly=document.querySelector('#reservation-day-only');if(dayOnly)dayOnly.onchange=event=>{reservationDayOnly=event.target.checked;refreshReservationList()};
 panel.querySelectorAll('[data-reservation-filter]').forEach(select=>select.onchange=()=>{reservationFilters[select.dataset.reservationFilter]=select.value;reservationFiltersOpen=true;refreshReservationList()});
 panel.querySelector('#clear-reservation-filters').onclick=event=>{event.preventDefault();event.stopPropagation();reservationFilters={};reservationFiltersOpen=panel.open;refreshReservationList()};
}
function requestBaseLabOnDate(r,day){return scheduledLab(requestDayDetails(r).find(item=>item.dates.includes(day)),r)}
function requestLabsOnDate(r,day){
 const exceptions=reservationExceptions(r).filter(item=>item.date===day);
 const labs=!exceptions.length||exceptions.some(item=>item.keep_original)?[requestBaseLabOnDate(r,day)]:[];
 return [...new Set([...labs,...exceptions.map(item=>item.lab)].filter(lab=>lab!=null))];
}
function requestLabIsException(r,day,lab){
 const exceptions=reservationExceptions(r).filter(item=>item.date===day);
 if(lab===requestBaseLabOnDate(r,day)&&exceptions.some(item=>item.keep_original))return false;
 return exceptions.some(item=>item.lab===lab);
}
function requestLabOnDate(r,day){return requestLabsOnDate(r,day)[0]??null}
function reservationExceptionEntriesForLabs(r,day,labs){
 const unique=[...new Set(labs)],base=requestBaseLabOnDate(r,day);
 if(unique.includes(base))return unique.filter(lab=>lab!==base).map((lab,index)=>({date:day,lab,...(index===0?{keep_original:true}:{})}));
 return unique.length?unique.map(lab=>({date:day,lab})):[{date:day,lab:null}];
}

function requestMatchesReservationFilters(r){
 if(reservationFilters.status&&r.status!==reservationFilters.status)return false;
 if(reservationDayModeActive()){
  const day=scheduleDate(labScheduleDate);
  if(!r.dates.includes(day))return false;
  if(labSchedulePeriod==='all')return true;
  const detail=requestDayDetails(r).find(item=>item.dates.includes(day));
  return (detail?.slots||r.slots).some(slot=>slotAllowedInPeriod({morning:'Manhã',afternoon:'Tarde',night:'Noite'}[labSchedulePeriod],slot));
 }
 const f=reservationFilters;
 if(f.kind&&r.kind!==f.kind)return false;
 if(f.status&&r.status!==f.status)return false;
 if(f.professor&&(f.professor==='none'?r.owner!=null:String(r.owner)!==f.professor))return false;
 if(f.requester&&reservationRequesterKey(r)!==f.requester)return false;
 if(f.course&&(f.course==='none'?r.course_id!=null:String(r.course_id)!==f.course))return false;
 const hasWeekday=f.weekday!==undefined&&f.weekday!=='';
 if(!hasWeekday&&!f.slot&&!f.lab)return true;
 return r.dates.some(day=>{
  if(hasWeekday&&!((section==='Laboratórios'&&tab==='Consultar')||(section==='Semestre'&&tab==='Consultar semestre'))&&(new Date(day+'T12:00:00').getDay()+6)%7!==+f.weekday)return false;
  const schedule=requestDayDetails(r).find(item=>item.dates.includes(day)),slots=schedule?.slots||r.slots;
  if(f.slot&&!slots.includes(+f.slot))return false;
  const labs=requestLabsOnDate(r,day);
  if(f.lab&&(f.lab==='none'?labs.length>0:!labs.some(lab=>String(lab)===f.lab)))return false;
  return true;
 });
}

function canRequestDelegatedSubject(s){
 return (s.is_incomplete||!s.schedule_status||s.schedule_status==='Ativa')&&(staff()||(state.user.role==='coordenador'&&state.courses.some(c=>c.id===s.course&&c.coordinator_id===state.user.id)));
}
function openDelegatedSubjectRequest(id){
 const s=state.subjects.find(row=>row.id===id);if(!s||alertIncompleteRecord(s)||!canRequestDelegatedSubject(s))return;
 rememberSubjectListPosition();
 requestProgramsNotes='';delegatedSubjectId=id;extraClasses=false;multiDaySelections={};subject=String(id);course=String(s.course);selectedScheduleDay=null;kind='semanal';selectedSlots=[];chosen=[];
 section=state.user.role==='coordenador'?'Coordenador':'Cursos';tab='Solicitar reserva';render();
}
function delegatedRequestButton(row,entity){
 if(row.active===0||entity!=='subjects'||!canRequestDelegatedSubject(row)||(state.user.role==='coordenador'&&section!=='Coordenador'))return '';
 const origin=state.user.role==='coordenador'?'RC':'RT';
 const requests=state.user.role==='coordenador'&&section==='Coordenador'?(state.coordinated_requests||[]):state.requests;
 const reference=requestReference(requests,row.id);
 return `<button type="button" class="reservation-r" data-delegated-subject="${row.id}" title="Pedir reserva ${origin} — ${esc(reference)}" aria-label="Pedir reserva ${origin}: ${esc(row.name)} — ${esc(reference)}"><span>Pedir reserva</span></button>`;
}

const subjectFiltersByView=new Map();
function currentSubjectFilters(){
 const key=[state.user.id,section,state.view_semester_id??state.semester.semester_id].join(':');
 if(!subjectFiltersByView.has(key))subjectFiltersByView.set(key,{open:false,values:{}});
 return subjectFiltersByView.get(key);
}
function canFilterSubjectProfessor(){
 return ['admin','tecnico','coordenador'].includes(state.user.role);
}
function filterSubjectRows(rows){
 const filters=currentSubjectFilters().values;
 return rows.filter(row=>
  ['semester','period','course'].every(key=>!filters[key]||filters[key]===(key==='course'?String(row.course??'none'):String(row[key]||'').trim()||'none'))
  &&(!canFilterSubjectProfessor()||!filters.professor||filters.professor===String(row.professor??'none'))
 );
}
function subjectFilterControl(rows){
 const filters=currentSubjectFilters();
 const sort=entries=>entries.sort((a,b)=>String(a[1]).localeCompare(String(b[1]),'pt-BR',{numeric:true,sensitivity:'base'}));
 const values=key=>sort([...new Set(rows.map(row=>String(row[key]||'').trim()))].map(value=>[value||'none',value||'Não informado']));
 const courses=new Map(rows.map(row=>[String(row.course??'none'),state.courses.find(course=>course.id===row.course)?.name||'Curso indefinido']));
 const field=(key,label,options)=>`<label>${label}<select data-subject-filter="${key}"><option value="">Todos</option>${options.map(([value,text])=>`<option value="${esc(value)}" ${filters.values[key]===String(value)?'selected':''}>${esc(text)}</option>`).join('')}</select></label>`;
 let professorField='';
 if(canFilterSubjectProfessor()){
  const professors=(state.users||[]).filter(user=>['professor','coordenador'].includes(user.role)).map(user=>[user.id,user.name]);
  if(rows.some(row=>row.professor==null))professors.push(['none','Professor indefinido']);
  professorField=field('professor','Professor',sort(professors));
 }
 return `<details class="reservation-filters" id="subject-filters" ${filters.open?'open':''}><summary>Filtros<button type="button" class="secondary filter-clear-button" id="clear-subject-filters">Limpar filtros</button></summary><div class="reservation-filter-fields">${adminSemesterFilterField('subjects')}${field('semester','Semestre/Ano',['1','2','3','4','5','6'].map(n=>[n,n]))}${field('period','Período',values('period'))}${field('course','Curso',sort([...courses]))}${professorField}</div></details>`;
}
function bindSubjectFilters(renderList){
 bindAdminSemesterFilters();
 const panel=document.querySelector('#subject-filters');if(!panel)return;
 const filters=currentSubjectFilters();panel.ontoggle=()=>filters.open=panel.open;
 panel.querySelectorAll('[data-subject-filter]').forEach(select=>select.onchange=()=>{filters.values[select.dataset.subjectFilter]=select.value;filters.open=true;preserveFilterPosition(renderList)});
 panel.querySelector('#clear-subject-filters').onclick=event=>{event.preventDefault();event.stopPropagation();filters.values={};filters.open=panel.open;preserveFilterPosition(renderList)};
}

document.addEventListener('click',event=>{
 for(const id of ['reservation-filters','subject-filters','user-filters','course-filters','lab-filters']){
  const panel=document.getElementById(id);
  if(panel?.open&&!panel.contains(event.target)&&!(event.composedPath?.()||[]).some(node=>node.id===id)){
   panel.open=false;
   if(id==='reservation-filters')reservationFiltersOpen=false;
   else if(id==='subject-filters')currentSubjectFilters().open=false;
   else if(id==='user-filters')currentUserFilters().open=false;
   else if(id==='course-filters')currentCourseFilters().open=false;
  }
 }
});

async function approveReservationKeepingPosition(id,payload=approvalPayload(id),route='approve'){
 return preserveFilterPosition(async()=>{
  await api(route,payload);
  state=await api('state');
  if(section==='Laboratórios'&&tab==='Consultar')await labSchedule();
  else if(section==='Reservas'){
   list();
   await labSchedule({target:'#reservation-schedule',embedded:true});
  }else render();
 });
}
function coordinatorRequestsActive(){return section==='Coordenador'&&tab==='Pedidos de reserva'&&state.user.role==='coordenador'}
function coordinatorRequestListOptions(){return {requests:state.coordinated_requests||[],readOnly:true,description:'Pedidos dos cursos que você coordena, somente para consulta.'}}
function reservationDayModeActive(){return reservationDayOnly&&section==='Reservas'&&staff()}
function refreshReservationList(){
 preserveFilterPosition(()=>{
  if(section==='Semestre'&&tab==='Consultar semestre')list(semesterConsultListOptions());else if(section==='Laboratórios'&&tab==='Consultar')list({target:'#schedule-day-reservations',day:scheduleDate(labScheduleDate)});else if(coordinatorRequestsActive())list(coordinatorRequestListOptions());else list();
 });
}
let viewPositionSequence=0;
function preserveFilterPosition(update){
 const sequence=++viewPositionSequence;
 const view=section+':'+tab,windowPosition={x:window.scrollX,y:window.scrollY};
 const positions=['#content','.schedule-scroll','#schedule-day-reservations'].map(selector=>{const element=document.querySelector(selector);return element?{selector,top:element.scrollTop,left:element.scrollLeft}:null}).filter(Boolean);
 const active=document.activeElement;
 const focus=active?.dataset?.reservationFilter?`[data-reservation-filter="${active.dataset.reservationFilter}"]`:active?.dataset?.subjectFilter?`[data-subject-filter="${active.dataset.subjectFilter}"]`:active?.dataset?.schedulePeriod?`[data-schedule-period="${active.dataset.schedulePeriod}"]`:active?.id&&/^[a-z][a-z0-9_-]*$/i.test(active.id)?'#'+active.id:null;
 const result=update();
 function restore(){
  if(sequence!==viewPositionSequence||view!==section+':'+tab)return;
  if(focus)document.querySelector(focus)?.focus({preventScroll:true});
  positions.forEach(position=>{const element=document.querySelector(position.selector);if(element){element.scrollTop=position.top;element.scrollLeft=position.left}});
  window.scrollTo({left:windowPosition.x,top:windowPosition.y,behavior:'instant'});
 }
 const finish=()=>{restore();requestAnimationFrame(restore)};
 if(result&&typeof result.then==='function')return result.then(value=>{finish();return value},error=>{finish();throw error});
 finish();return result;
}

function pruneExtraSelections(sub){
 const normal=subjectSchedules(sub);
 Object.keys(multiDaySelections).forEach(day=>{const schedule=normal.find(item=>item.weekday===+day);if(!schedule)delete multiDaySelections[day];else multiDaySelections[day].slots=multiDaySelections[day].slots.filter(slot=>schedule.slots.includes(slot))});
}
function calendarMonthDays(year,month,allowed){
 const start=new Date(year,month,1),offset=(start.getDay()+6)%7,count=new Date(year,month+1,0).getDate();
 return Array.from({length:offset},()=>'<span></span>').join('')+Array.from({length:count},(_,i)=>{const day=i+1,date=[year,String(month+1).padStart(2,'0'),String(day).padStart(2,'0')].join('-'),weekday=(new Date(year,month,day).getDay()+6)%7,enabled=date>=state.semester.start&&date<=state.semester.end&&allowed.includes(weekday);return `<button type="button" data-calendar-date="${date}" ${enabled?'':'disabled'}>${day}</button>`}).join('');
}
function openReservationCalendar(input,allowed){
 document.querySelector('#reservation-calendar')?.remove();
 const dialog=document.createElement('dialog');dialog.id='reservation-calendar';dialog.className='admin-dialog';
 const initial=scheduleDate(input.value);let year=+initial.slice(0,4),month=+initial.slice(5,7)-1;
 function draw(){
  const monthKey=year+'-'+String(month+1).padStart(2,'0');
  dialog.innerHTML=`<h2>Escolha a data</h2><p>Dias disponíveis: ${allowed.map(day=>weekdays[day]).join(' · ')}.</p><div class="calendar-navigation"><button type="button" data-month="-1" aria-label="Mês anterior" ${monthKey<=state.semester.start.slice(0,7)?'disabled':''}>‹</button><b>${new Intl.DateTimeFormat('pt-BR',{month:'long',year:'numeric'}).format(new Date(year,month,1))}</b><button type="button" data-month="1" aria-label="Próximo mês" ${monthKey>=state.semester.end.slice(0,7)?'disabled':''}>›</button></div><div class="reservation-calendar-grid">${['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'].map(day=>`<b>${day}</b>`).join('')}${calendarMonthDays(year,month,allowed)}</div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button></div>`;
  dialog.querySelector('[data-close]').onclick=()=>dialog.close();
  dialog.querySelectorAll('[data-month]').forEach(button=>button.onclick=()=>{const next=new Date(year,month+ +button.dataset.month,1);year=next.getFullYear();month=next.getMonth();draw()});
  dialog.querySelectorAll('[data-calendar-date]:not([disabled])').forEach(button=>button.onclick=()=>{input.value=button.dataset.calendarDate;dialog.close()});
 }
 document.body.append(dialog);dialog.onclose=()=>{dialog.remove();input.focus({preventScroll:true})};draw();dialog.showModal();
}
