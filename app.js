let adminSemesterId=null;
let reservationEntryMode=null;
let state,section,tab,kind='semanal',chosen=[],selectedSlots=[],course='',subject='',toastTimer;
const app=document.querySelector('#app');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=d=>d.split('-').reverse().join('/');
const weekdays=['Segunda-feira','Terça-feira','Quarta-feira','Quinta-feira','Sexta-feira','Sábado','Domingo'];
const roleName={admin:'Administrador principal',tecnico:'Técnico',professor:'Professor',coordenador:'Coordenador',funcionario:'Funcionário'};
const optionCollator=new Intl.Collator('pt-BR',{sensitivity:'base',numeric:true});
function compareOptionLabels(a,b){
 return optionCollator.compare(String(a??'').trim(),String(b??'').trim());
}
function sortOptions(options){
 return [...options].sort(([valueA,labelA],[valueB,labelB])=>{
  if(valueA===''||valueB==='')return Number(valueA!=='')-Number(valueB!=='');
  return compareOptionLabels(labelA,labelB);
 });
}
function compareUsers(a,b){
 const order={admin:0,tecnico:1,coordenador:2,professor:3,funcionario:4};
 return (order[a.role]??4)-(order[b.role]??4)||String(a.name||'').trim().localeCompare(String(b.name||'').trim(),'pt-BR',{sensitivity:'base',numeric:true})||Number(a.id)-Number(b.id);
}
function adminSelectedSemester(){return state.semesters?.find(semester=>semester.id===(adminSemesterId??state.view_semester_id??state.semester.semester_id))||{...state.semester,id:state.semester.semester_id}}
function adminSemesterFilterField(context='main'){
 if(state.user.role!=='admin')return '';
 const selected=adminSelectedSemester().id;
 return `<label>Semestres<select id="admin-semester-${context}" data-admin-semester-filter required>${[...(state.semesters||[])].sort((a,b)=>compareOptionLabels(a.name,b.name)).map(semester=>`<option value="${semester.id}" ${semester.id===selected?'selected':''}>${esc(semester.name)}${semester.id===state.semester.semester_id?' · Semestre vigente':''}</option>`).join('')}</select></label>`;
}
function bindAdminSemesterFilters(){
 document.querySelectorAll('[data-admin-semester-filter]').forEach(select=>select.onchange=()=>preserveFilterPosition(async()=>{
  const id=+select.value;if(!state.semesters.some(semester=>semester.id===id))return;
  adminSemesterId=id;labScheduleDate='';await refreshView();
 }));
}
function sortAcademicCatalog(data){
 for(const entity of ['courses','subjects'])if(Array.isArray(data[entity]))data[entity]=[...data[entity]].sort((a,b)=>compareOptionLabels(a.name,b.name)||Number(a.id)-Number(b.id));
 if(Array.isArray(data.users))data.users=[...data.users].sort(compareUsers);
 return data;
}
async function api(path,data){if(data?.programs_notes&&!(await api('status')).request_programs_notes)throw Error('O campo Programas pedidos e observações está aguardando a atualização do serviço. Tente novamente após a ativação.');if(path==='state'&&adminSemesterId!==null&&state?.user.role==='admin')path+='?semester_id='+adminSemesterId;let r=await CDTITabAuth.fetch('/api/'+path,{method:data?'POST':'GET',cache:'no-store',headers:data?{'Content-Type':'application/json'}:{},body:data?JSON.stringify(data):undefined});let j=await r.json();CDTITabAuth.assertCurrent(r);if(!r.ok){const error=Error(j.error);error.status=r.status;error.conflicts=j.conflicts;error.canCreateException=j.can_create_exception;error.canAdjustWeekly=j.can_adjust_weekly;error.blocking=j.blocking;error.affectedRequests=j.affected_requests;throw error;}if(path==='login'){CDTITabAuth.accept(j.session_token);delete j.session_token}if(['logout','restore'].includes(path))CDTITabAuth.clear();if(j.user?.role==='admin'&&j.view_semester_id!=null)adminSemesterId=j.view_semester_id;if(['semesters','activate-semester'].includes(path))adminSemesterId=null;return sortAcademicCatalog(j)}
function notify(s){const el=document.querySelector('#toast');el.textContent=s;el.style.display='block';clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.style.display='none',5000)}
function error(s){document.querySelector('#error').innerHTML=`<div class="error" role="alert">${esc(s)}</div>`}
const navigationStorageKey='cdti-navigation-v1';
function saveNavigation(){
 if(!state?.user||!state.semester||!section||!tab)return;
 try{
  sessionStorage.setItem(navigationStorageKey,JSON.stringify({user:state.user.id,role:state.user.role,currentSemester:state.semester.semester_id,section,tab:tab==='Solicitar reserva'?'Disciplinas':tab,adminSemesterId,labScheduleDate,labSchedulePeriod,labConsultPeriod,consultSpaceKind,labScheduleSemesterId}));
 }catch{}
}
async function restoreNavigation(){
 section='Laboratórios';tab='Consultar geral';
 let saved;
 try{saved=JSON.parse(sessionStorage.getItem(navigationStorageKey)||'null')}catch{return}
 if(saved){if(saved.section==='Matérias')saved.section='Disciplinas';if(saved.tab==='Matérias')saved.tab='Disciplinas'}
 if(!saved||saved.user!==state.user.id||saved.role!==state.user.role||saved.currentSemester!==state.semester?.semester_id||!sidebarMenus().includes(saved.section))return;
 section=saved.section;
 const tabs=sectionTabs();
 tab=tabs.includes(saved.tab)?saved.tab:section==='Usuários'&&staff()&&saved.tab==='Criar usuário'?saved.tab:tabs[0];
 if(state.user.role==='admin'&&Number.isInteger(saved.adminSemesterId)&&state.semesters?.some(row=>row.id===saved.adminSemesterId)){
  adminSemesterId=saved.adminSemesterId;
  if(state.view_semester_id!==adminSemesterId)state=await api('state');
 }
 if(/^\d{4}-\d{2}-\d{2}$/.test(saved.labScheduleDate||''))labScheduleDate=saved.labScheduleDate;
 const periods=['morning','afternoon','night','all'];
 if(periods.includes(saved.labSchedulePeriod))labSchedulePeriod=saved.labSchedulePeriod;
 if(periods.includes(saved.labConsultPeriod))labConsultPeriod=saved.labConsultPeriod;
 if(['all','labs','classrooms'].includes(saved.consultSpaceKind))consultSpaceKind=saved.consultSpaceKind;
 if(staff()&&state.semesters?.some(row=>row.id===saved.labScheduleSemesterId))labScheduleSemesterId=saved.labScheduleSemesterId;
}
window.addEventListener('pagehide',saveNavigation);
window.addEventListener('cdti-tab-reset',()=>{state=null;auth(false)});
async function init(){try{await CDTITabAuth.ready();let status=await api('status');if(!status.tab_scoped_auth){app.textContent='O serviço está sendo atualizado. Atualize a página em instantes.';return}if(!status.installed)return auth(true);try{state=await api('state');await restoreNavigation();render()}catch{auth(false)}}catch(e){app.textContent=e.message}}
function auth(setup){
 CDTITabAuth.clear();
 requestProgramsNotes='';try{sessionStorage.removeItem(navigationStorageKey)}catch{}adminSemesterId=null;
 const today=new Date();
 const firstSemester=setup?`<h3>Primeiro semestre</h3><div class="grid"><label>Ano<input name="year" type="number" min="1900" max="9999" value="${today.getFullYear()}" required></label><label>Semestre<select name="term" required><option value="1" ${today.getMonth()<6?'selected':''}>1</option><option value="2" ${today.getMonth()>=6?'selected':''}>2</option></select></label><label>Data de início<input name="start" type="date" required></label><label>Data de término<input name="end" type="date" required></label></div>`:'';
 app.innerHTML=`<div class="panel login"><div class="brand"><span>▦</span>CDTI</div><p>Controle de TI · Faculdade</p><h2>${setup?'Configurar CDTI':'Acesse seu espaço'}</h2><p>${setup?'Defina a senha do administrador, o primeiro semestre e os horários de aula.':'Entre com seu usuário e senha.'}</p><form id="auth">${setup?'<label>Usuário administrador<input value="admin" readonly></label>':'<label for="login">Usuário</label><input id="login" name="login" required autocomplete="username" placeholder="Seu usuário">'}<label for="password">${setup?'Senha inicial do administrador':'Senha'}</label><input id="password" name="password" type="password" required minlength="6" autocomplete="${setup?'new-password':'current-password'}"><small>Mínimo 6 caracteres, uma letra e um número.</small>${firstSemester}${setup?timetableEditor({timetable:{'Manhã':[],'Tarde':[],'Noite':[]}}):''}<div id="error"></div><button>${setup?'Criar administrador e configurar':'Entrar no sistema →'}</button></form></div>`;
 if(setup)bindTimetableEditor(app);
 document.querySelector('#auth').onsubmit=async event=>{
  event.preventDefault();
  try{
   const data=Object.fromEntries(new FormData(event.target));
   await api(setup?'setup':'login',{...data,...(setup?{semester:{year:+data.year,semester:+data.term,start:data.start,end:data.end},timetable:readTimetable(event.target)}:{})});
   if(setup){auth(false);notify('Instalação concluída. Entre como admin com a senha definida.')}else await init();
  }catch(errorValue){error(errorValue.message)}
 };
}

const staff=()=>['admin','tecnico'].includes(state.user.role);
let refreshSequence=0;
async function refreshView(){const sequence=++refreshSequence;const userId=state?.user.id;try{const fresh=await api('state');if(sequence!==refreshSequence||state?.user.id!==userId)return;state=fresh;render()}catch(e){if(sequence!==refreshSequence)return;if(e.status===401){state=null;auth(false);notify(e.message)}else notify('Não foi possível atualizar os dados. Tente abrir a seção novamente.')}}
async function changeSection(s){requestProgramsNotes='';reservationEntryMode=null;subjectReservationReturn=null;if(s==='Semestre')labScheduleSemesterId=null;delegatedSubjectId=null;section=s==='Disciplinas'?'Cursos':s;tab=s==='Disciplinas'?'Disciplinas':['Cursos','Coordenador'].includes(s)?(s==='Cursos'&&['professor','coordenador'].includes(state.user.role)?'Disciplinas':'Cursos'):s==='Reservas'?(staff()?'Pedidos de reserva':'Pedir reserva'):s==='Laboratórios'?'Consultar geral':s==='Semestre'?(state.user.role==='admin'?'Gerenciar semestres':'Consultar semestre'):'Visão geral';await refreshView()}
async function changeTab(t){requestProgramsNotes='';reservationEntryMode=null;subjectReservationReturn=null;delegatedSubjectId=null;tab=t;await refreshView()}
function refreshVisibleData(){if(!state)return;const reading=classroomConsultActive()||coordinatorLabConsultActive()||(section==='Laboratórios'&&['Consultar','Consultar geral'].includes(tab))||(section==='Cursos'&&['professor','coordenador','funcionario'].includes(state.user.role)&&tab==='Disciplinas')||(section==='Coordenador'&&tab==='Disciplinas')||coordinatorRequestsActive()||(section==='Reservas'&&['Pedidos de reserva','Solicitações de retirada'].includes(tab));if(reading)void refreshView()}

function sectionLabel(value){return value==='Usuários'?'Administrativo':value==='Laboratórios'?'Laboratórios e Salas de Aula':value}
function tabLabel(value){return section==='Laboratórios'&&value==='Consultar geral'?'Consultar':section==='Laboratórios'&&value==='Consultar'?'Consultar laboratório':section==='Laboratórios'&&value==='Laboratórios'?'Laboratórios e Salas de Aula':value}
function sidebarMenus(){
 if(state.user.role==='funcionario')return ['Laboratórios','Cursos','Perfil'];
 const menus=state.user.role==='admin'?['Usuários','Reservas','Semestre','Backup']
  :staff()?['Reservas','Usuários','Semestre']
  :state.user.role==='coordenador'?['Reservas','Coordenador']
  :['Reservas'];
 return ['Laboratórios','Cursos',...menus,'Perfil'];
}
function sectionTabs(){if(section==='Coordenador'&&state.user.role==='coordenador')return ['Cursos','Disciplinas','Pedidos de reserva','Consultar laboratórios'];if(section==='Semestre'&&staff())return state.user.role==='admin'?['Gerenciar semestres','Consultar semestre']:['Consultar semestre'];return section==='Reservas'?(staff()?['Pedidos de reserva','Solicitações de retirada',...(state.user.role==='tecnico'?['Pedir reserva']:[])]:isTeacher()?['Pedir reserva','Pedidos de reserva']:['Pedir reserva','Pedidos de reserva']):section==='Cursos'?['Cursos','Disciplinas']:section==='Coordenador'?['Cursos','Disciplinas']:section==='Laboratórios'?state.user.role==='funcionario'?['Consultar geral']:[ 'Consultar geral','Laboratórios',...(state.user.role==='admin'?['Tipos de laboratório']:[])]:section==='Usuários'&&staff()?['Usuários','Cofres de senhas']:['Visão geral']}
function render(){
 if(section==='Usuários'&&tab==='Visão geral')tab='Usuários';
 if(section==='Laboratórios'&&['Consultar','Consultar sala de aula'].includes(tab))tab='Consultar geral';
 saveLabConsultPosition(app);
 if(state.user.must_change_password)return requiredPasswordChange();
 if(section==='Reservas'&&tab==='Reservas aprovadas')tab='Pedidos de reserva';
 if(section==='Disciplinas'){section='Cursos';tab='Disciplinas'}
 if(!sidebarMenus().includes(section)){section='Laboratórios';tab='Consultar geral'}
 if(section==='Reservas'&&tab==='Pedir reserva avulsa')tab='Pedir reserva';
 if(isTeacher()&&section==='Reservas'&&!['Pedir reserva','Pedidos de reserva'].includes(tab)){tab='Pedir reserva';kind='avulsa';chosen=[];selectedSlots=[]}
 if(state.user.role==='admin'&&tab==='Pedir reserva')tab='Pedidos de reserva';
 const tabs=sectionTabs(),menus=sidebarMenus(),activeTab=tab==='Solicitar reserva'?'Disciplinas':tab;
 const icons={'Reservas':'▤','Usuários':'♙','Cursos':'▱','Coordenador':'♙','Laboratórios':'▦','Perfil':'♙','Backup':'▣','Semestre':'▦'};
 app.innerHTML=`<aside><div class="brand"><span>▦</span>CDTI<small>CONTROLE DE TECNOLOGIA</small></div><div class="profile"><b>${esc(state.user.name)}</b><small>${roleName[state.user.role]}</small></div><nav>${menus.map(s=>`<button data-menu="${s}" class="${section===s?'active':''}">${icons[s]} &nbsp; ${esc(sectionLabel(s))}</button>`).join('')}</nav><footer>CDTI · Controle de TI<br><button class="secondary" id="logout" style="margin-top:16px">Sair da conta ↗</button></footer></aside><main class="${section==='Reservas'&&staff()?'reservations-split':section==='Laboratórios'&&tab==='Consultar geral'?'unified-consult':''}"><div class="page-heading-area"><header class="topline page-header"><span class="page-breadcrumb">Área ${staff()?'da equipe de TI':state.user.role==='funcionario'?'do funcionário':'do professor'} / ${esc(sectionLabel(section))}${['Cursos','Coordenador'].includes(section)?' / '+activeTab:''}</span><h1 class="page-title">${esc(sectionLabel(section))}</h1><div class="page-semester"><span><i class="dot"></i>${esc(state.semester.name||"Semestre oficial")}</span><span class="tag">${fmt(state.semester.start)} — ${fmt(state.semester.end)}</span></div></header></div>${section==='Reservas'&&staff()?'<div id="reservation-schedule" class="reservation-schedule"></div>':''}<div class="tabs">${tabs.map(t=>`<button data-tab="${t}" class="${activeTab===t?'active':''}">${esc(tabLabel(t))}</button>`).join('')}</div><div id="content"></div></main>`;
 document.querySelectorAll('[data-menu]').forEach(b=>b.onclick=()=>changeSection(b.dataset.menu));
 document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>changeTab(b.dataset.tab));
 document.querySelector('#logout').onclick=async()=>{await api('logout',{});state=null;auth(false)};
 if(section==='Reservas'){if(staff())void labSchedule({target:'#reservation-schedule',embedded:true});if(['Pedir reserva','Pedir reserva avulsa'].includes(tab)){if(isTeacher())kind='avulsa';form()}else list()}
 else if(coordinatorRequestsActive())list(coordinatorRequestListOptions());else if(['Cursos','Coordenador'].includes(section)&&tab==='Solicitar reserva')form();else catalog();
}
function avulsaRequestOwnerField(){
 if(!['tecnico','coordenador'].includes(state.user.role))return '';
 return selectField('Determinar usuário','owner_id',state.user.id,(state.avulsa_request_users||[]).map(user=>[user.id,user.name]));
}
function reservationEntryChoices(){
 return `<section class="panel reservation-entry"><h2>Pedir reserva</h2><div class="types"><button type="button" data-reservation-entry="avulsa" class="type ${reservationEntryMode==='avulsa'?'active':''}" aria-pressed="${reservationEntryMode==='avulsa'}"><strong>Pedir reserva de atividade avulsa</strong></button><button type="button" data-reservation-entry="subject" class="type"><strong>Pedir reserva de uma disciplina</strong></button></div></section>`;
}
function form(){
 if(section!=='Reservas')return reservationForm();
 const content=document.querySelector('#content');
 if(reservationEntryMode==='avulsa'){
  kind='avulsa';reservationForm();content.insertAdjacentHTML('afterbegin',reservationEntryChoices());
 }else content.innerHTML=reservationEntryChoices();
 content.querySelectorAll('[data-reservation-entry]').forEach(button=>button.onclick=async()=>{
  if(button.dataset.reservationEntry==='subject'){
   chosen=[];selectedSlots=[];await changeSection('Disciplinas');
  }else if(reservationEntryMode!=='avulsa'){
   reservationEntryMode='avulsa';kind='avulsa';chosen=[];selectedSlots=[];form();
  }
 });
}
function reservationForm(){if(section==='Reservas')kind='avulsa';let subs=state.subjects.filter(s=>(s.professor===state.user.id||(delegatedSubjectId===s.id&&canRequestDelegatedSubject(s)))&&String(s.course)===course);let sub=subjectForForm(kind,subs,subject);if(sub)return multiDayForm(sub);let courses=state.courses.filter(c=>state.subjects.some(s=>s.professor===state.user.id&&s.course===c.id));document.querySelector('#content').innerHTML=`<form id="request">${section==='Reservas'?'<section class="panel"><h2>Reserva de atividade avulsa</h2></section>':`<section class="panel"><div class="panel-head"><span class="step">1</span><h2>Qual reserva você precisa?</h2></div><div class="types">${[['semanal','Semanal','Para a mesma disciplina, toda semana durante o semestre.'],['pontual','Pontual','Para uma disciplina, em datas específicas do seu horário.'],['avulsa','Atividade avulsa','Para uma atividade sem vínculo com uma disciplina.']].filter(([v])=>!isTeacher()||(section==='Cursos'?v!=='avulsa':v==='avulsa')).map(([v,t,d])=>`<button type="button" data-kind="${v}" class="type ${kind===v?'active':''}" aria-pressed="${kind===v}"><strong>${t}</strong><small>${d}</small></button>`).join('')}</div></section>`}<section class="panel"><div class="panel-head"><span class="step">${section==='Reservas'?1:2}</span><h2>${kind==='avulsa'?'Descreva a atividade':'Selecione a disciplina'}</h2></div>${kind==='avulsa'?`<label for="title">Nome da atividade</label><input id="title" maxlength="120" required placeholder="Ex.: Oficina de ferramentas digitais">${section==='Reservas'?avulsaRequestOwnerField():''}`:`<div class="grid"><div><label for="course">Curso</label><select id="course" required><option value="">Selecione seu curso</option>${courses.map(c=>`<option value="${c.id}" ${String(c.id)===course?'selected':''}>${esc(c.name)}</option>`).join('')}</select></div><div><label for="subject">Disciplina</label><select id="subject" required ${!course?'disabled':''}><option value="">Selecione a disciplina</option>${subs.map(s=>`<option value="${s.id}" ${String(s.id)===subject?'selected':''}>${esc(s.name)}</option>`).join('')}</select></div></div>${sub?`<div class="info"><b>Horário cadastrado:</b> ${weekdays[sub.weekday]} · ${JSON.parse(sub.slots).map(s=>state.slots[s-1]).join(' / ')}<br>Você pode solicitar todos os tempos ou apenas os necessários.</div>`:'<div class="info">As disciplinas exibidas são as vinculadas ao seu usuário.</div>'}`}</section><section class="panel"><div class="panel-head"><span class="step">${section==='Reservas'?2:3}</span><h2>Escolha os tempos e as datas</h2></div>${kind!=='avulsa'&&!sub?'<p>Selecione uma disciplina para visualizar os horários disponíveis.</p>':`<label>Tempos desejados</label><div class="slots">${(sub?JSON.parse(sub.slots):state.slots.map((_,i)=>i+1)).map(s=>`<label class="slot"><input type="checkbox" value="${s}" ${selectedSlots.includes(s)?'checked':''}>${state.slots[s-1]}</label>`).join('')}</div>${kind==='semanal'?`<div class="info"><b>Recorrência semanal no semestre oficial</b><br>${weekdays[sub.weekday]}, de ${fmt(state.semester.start)} a ${fmt(state.semester.end)}. Não considera feriados e recessos.</div>`:`<label for="date">Datas da solicitação</label><div class="grid"><input type="date" id="date" min="${state.semester.start}" max="${state.semester.end}"><button type="button" id="addDate" class="secondary">+ Adicionar data</button></div><small>${sub?'Escolha datas que caiam em '+weekdays[sub.weekday]+'.':'Use datas dentro do semestre oficial.'}</small><div id="dates" class="datechips"></div>`}`}</section><section class="panel">${requestNotesField(requestProgramsNotes)}</section><div id="error"></div><div class="actions"><p>Ao enviar, seu pedido fica <b>pendente</b>. A equipe de TI definirá o laboratório e confirmará a reserva no sistema.</p><button type="submit">Enviar pedido de reserva →</button></div></form>`;document.querySelectorAll('[data-kind]').forEach(b=>b.onclick=()=>{kind=b.dataset.kind;chosen=[];selectedSlots=[];form()});let c=document.querySelector('#course');if(c)c.onchange=()=>{course=c.value;subject='';chosen=[];selectedSlots=[];form()};let s=document.querySelector('#subject');if(s)s.onchange=()=>{subject=s.value;selectedScheduleDay=null;multiDaySelections={};chosen=[];selectedSlots=[];form()};document.querySelectorAll('.slot input').forEach(i=>i.onchange=()=>{selectedSlots=[...document.querySelectorAll('.slot input:checked')].map(i=>+i.value);if(kind==='avulsa')drawDates()});if(document.querySelector('#addDate')){document.querySelector('#addDate').onclick=()=>{let d=document.querySelector('#date');if(!d.value)return error('Escolha uma data para adicionar.');if(!d.checkValidity())return error('A data precisa estar dentro do semestre.');if(sub&&(new Date(d.value+'T12:00:00').getDay()+6)%7!==sub.weekday)return error('Escolha uma data em '+weekdays[sub.weekday]+'.');chosen=[...new Set([...chosen,d.value])].sort();drawDates()};drawDates()}addScheduleSelector(sub);lockTeacherForm();bindRequestNotesDraft(document.querySelector('#request'));document.querySelector('#request').onsubmit=async e=>{e.preventDefault();const owner=e.currentTarget.elements.namedItem('owner_id');try{let r=await api('requests',{...(owner?{owner_id:+owner.value}:{}),kind,subject:+subject,weekday:sub?.weekday,title:document.querySelector('#title')?.value,slots:selectedSlots,dates:chosen,programs_notes:e.currentTarget.elements.programs_notes.value});requestProgramsNotes='';chosen=[];selectedSlots=[];tab='Pedidos de reserva';section='Reservas';teacherFilter='Todas';state=await api('state');render();notify('Pedido '+requestCode(r)+' enviado. Aguarde a aprovação da equipe de TI.')}catch(e){error(e.message)}}}
function drawDates(){document.querySelector('#dates').innerHTML=chosen.map(d=>`<button type="button" data-date="${d}" aria-label="Remover ${fmt(d)}">${fmt(d)}${kind==='avulsa'?' · '+(selectedSlots.length?selectedSlots.map(slot=>esc(state.slots[slot-1])).join(' / '):'Tempos não selecionados'):''} ×</button>`).join('');document.querySelectorAll('[data-date]').forEach(b=>b.onclick=()=>{chosen=chosen.filter(d=>d!==b.dataset.date);drawDates()})}
function list(options={}){const canManage=staff()&&!options.readOnly,approved=false,withdrawals=!options.day&&tab==='Solicitações de retirada';if(!withdrawals)ensureReservationFilters();const rows=(options.requests||state.requests).filter(r=>!options.semesterId||r.semester_id===options.semesterId).filter(r=>withdrawals?r.status==='Aprovada'&&r.cancellation_status==='Pendente':options.day?r.dates.includes(options.day)&&requestMatchesReservationFilters({...r,dates:[options.day]}):requestMatchesReservationFilters(r));document.querySelector(options.target||'#content').innerHTML=`${withdrawals?'':reservationFilterControl({fixedDay:!!options.day,requests:options.requests})}<p style="margin-top:0">${options.description?esc(options.description):options.readOnly?'Reservas do dia selecionado, somente para consulta.':withdrawals?'Pedidos de retirada que aguardam aceite. As reservas continuam ativas até a confirmação.':approved?'Reservas efetivadas pela equipe de TI, com laboratório definido.':'Todos os pedidos enviados e o andamento de cada solicitação.'} <b>${rows.length} ${rows.length===1?'registro':'registros'}</b></p><div id="error"></div>${!rows.length?`<section class="panel empty"><b>${withdrawals?'Nenhuma solicitação de retirada pendente':approved?'Nenhuma reserva aprovada por enquanto':Object.values(reservationFilters).some(value=>value!=='')?'Nenhum pedido encontrado com esses filtros':'Nenhum pedido enviado ainda'}</b><p>${withdrawals?'Novas solicitações para desfazer reservas aparecerão aqui.':approved?'Quando a equipe de TI aprovar um pedido, o laboratório aparecerá aqui.':(isTeacher()?'Escolha outro filtro, solicite uma atividade avulsa ou use o R em Disciplinas.':'Use a aba Pedir reserva para começar.')}</p></section>`:rows.map(r=>`<section class="panel request-card"><div class="request-head"><div><small>PEDIDO ${esc(requestCode(r))} · ${{semanal:'SEMANAL',pontual:'PONTUAL',avulsa:'ATIVIDADE AVULSA'}[r.kind]} · ${esc(creationLabel(r.created_at??r.created))}</small><h2>${esc(displayRequestTitle(r))}${esc(requestAcademicLabel(r))}</h2></div><span class="badge ${r.status==='Aprovada'?'approved':r.status==='Rejeitada'?'rejected':['Reserva desfeita','Reserva removida','Reserva cancelada'].includes(r.status)?'cancelled':''}">${r.status==='Aprovada'?'✓ Aprovada':r.status==='Rejeitada'?'× Rejeitada':['Reserva desfeita','Reserva removida','Reserva cancelada'].includes(r.status)?esc(r.status):'◷ Pendente'}</span></div>${requestRecordContext(r)}<div class="details"><div><small>${r.kind==='avulsa'?'USUÁRIO':'PROFESSOR'}</small>${esc(r.professor)}</div><div><small>DATAS</small>${r.kind==='semanal'?`${r.dates.length} encontros · ${fmt(r.dates[0])} a ${fmt(r.dates.at(-1))}`:r.dates.map(fmt).join(', ')}</div><div><small>TEMPOS</small>${requestSlotsLabel(r)}</div><div><small>LABORATÓRIO</small>${requestLabLabel(r)}</div><div><small>SEMESTRE</small>${esc(r.semester_name||'Não informado')}${r.active===0?' · Inativo':''}</div></div><div class="request-disclosures"><details class="request-dates"><summary>Ver todas as datas (${r.dates.length})</summary><p>${r.dates.map(fmt).join(' · ')}</p></details>${requestExceptionsDisclosure(r)}${requestNotesDisclosure(r)}</div>${options.readOnly||r.active===0?'':cancellationControl(r)}${canManage&&r.active!==0&&r.status==='Aprovada'?`<div class="actions request-approval"><button type="button" class="secondary" data-change-reservation="${r.id}">Alterar reserva</button><button type="button" class="secondary" data-remove-reservation="${r.id}">Remover reserva</button></div>`:''}${canManage&&r.active!==0&&r.status==='Pendente'?`<div class="actions request-approval">${approvalLabFields(r)}${rejectControl(r)}<button type="button" class="secondary" data-edit-pending="${r.id}">Alterar</button>${r.kind==='semanal'?`<button type="button" class="secondary" data-approve-exceptions="${r.id}">Exceções</button>`:''}<button data-approve="${r.id}" style="white-space:nowrap">Efetivar</button></div>`:''}</section>`).join('')}`;bindReservationFilters();if(options.readOnly)return;bindRejections();bindCancellations();bindApprovalLabs();bindReservationChanges();bindReservationRemovals();document.querySelectorAll('[data-edit-pending]').forEach(button=>button.onclick=()=>openPendingRequestEditor(+button.dataset.editPending));document.querySelectorAll('[data-approve]').forEach(b=>b.onclick=async()=>{try{await approveReservationKeepingPosition(+b.dataset.approve);notify('Reserva aprovada e disponível para o professor.')}catch(e){if(e.conflicts)showReservationConflicts(e,+b.dataset.approve,approvalPayload(+b.dataset.approve));else error(e.message)}})}
function catalog(){if(section==='Usuários'&&tab==='Cofres de senhas'&&staff())return vaultView();if(classroomConsultActive())return classroomConsult();if(coordinatorLabConsultActive())return labSchedule();if(section==='Cursos'&&state.user.role==='funcionario')return adminCatalog();if(section==='Cursos'&&tab==='Cursos'&&isTeacher())return readOnlyCourses();if(section==='Semestre'&&staff())return state.user.role==='tecnico'||tab==='Consultar semestre'?labSchedule({semesterConsult:true}):semestersView();if(section==='Backup'&&state.user.role==='admin')return backupView();if(section==='Perfil')return profileView();if(section==='Usuários'&&tab==='Criar usuário'&&staff())return createUserForm();if(section==='Cursos'&&tab==='Disciplinas'&&state.user.role==='coordenador')return teacherSubjects();if(section==='Laboratórios'&&['Consultar','Consultar geral'].includes(tab))return labSchedule();if(section==='Laboratórios'&&tab==='Tipos de laboratório')return labTypesView();if(section==='Laboratórios')return adminCatalog();let content=document.querySelector('#content');if(tab==='Semestre e tempos'){content.innerHTML=`<section class="panel"><h2>Configuração do semestre</h2><p>Defina os limites oficiais antes do primeiro pedido. A grade abaixo reúne os tempos cadastrados no sistema.</p><form id="semester"><div class="grid"><div><label>Início oficial<input name="start" type="date" required value="${state.semester.start}"></label></div><div><label>Encerramento oficial<input name="end" type="date" required value="${state.semester.end}"></label></div></div><div id="error"></div><button>Salvar semestre</button></form><div class="slots">${state.slots.map((s,i)=>`<span class="slot">${i+1} · ${s}</span>`).join('')}</div></section>`;document.querySelector('#semester').onsubmit=async e=>{e.preventDefault();try{await api('semester',Object.fromEntries(new FormData(e.target)));state=await api('state');render();notify('Semestre atualizado.')}catch(e){error(e.message)}};return}if((section==='Coordenador'&&state.user.role==='coordenador')||(section==='Cursos'&&['tecnico','coordenador'].includes(state.user.role)))return adminCatalog();if(section==='Cursos'&&tab==='Disciplinas'&&state.user.role!=='admin')return isTeacher()?teacherSubjects():readOnlySubjects();if(state.user.role==='admin'||(section==='Usuários'&&state.user.role==='tecnico'))return adminCatalog();let headers,rows;if(section==='Cursos'){headers=['Curso','Sigla','Coordenador'];rows=state.courses.map(c=>[c.name,c.abbreviation||'Não informada',c.coordinator])}else if(section==='Disciplinas'){headers=['ID','Disciplina','Curso','Dia / tempos'];rows=state.subjects.filter(s=>staff()||s.professor===state.user.id).map(s=>[s.display_id??s.id,s.name,state.courses.find(c=>c.id===s.course)?.name,weekdays[s.weekday]+' · '+JSON.parse(s.slots).map(t=>state.slots[t-1]).join(' / ')])}else if(section==='Usuários'){headers=['ID','Nome','Usuário','Tipo'];rows=state.users.map(u=>[u.display_id??u.id,u.name,u.login,roleName[u.role]])}else{headers=['Laboratório','Classificação','Capacidade'];rows=sortedLabs().map(l=>[l.name,l.category||'Não informada',l.capacity==null?'Não informada':l.capacity+' lugares'])}content.innerHTML=`<div class="info" style="margin:0 0 24px">Consulte os cadastros disponíveis para o seu perfil.</div><section class="panel"><h2>${section}</h2><div style="overflow:auto"><table class="table"><thead><tr>${headers.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r=>`<tr>${r.map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></section>`}
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')refreshVisibleData()});
window.addEventListener('focus',refreshVisibleData);
init();

function timetableValue(row=state){
 const raw=row.timetable;
 if(raw)return typeof raw==='string'?JSON.parse(raw):raw;
 const result={'Manhã':[],'Tarde':[],'Noite':[]};
 (state.slots||[]).forEach((name,index)=>{
  const [start,end]=name.split(/[–—-]/);
  const period=state.slot_periods?.[index]||(Number(start.slice(0,2))<13?'Manhã':Number(start.slice(0,2))<18?'Tarde':'Noite');
  result[period].push({start,end});
 });
 return result;
}

function timetableEditor(row){
 const grid=timetableValue(row);
 return `<div data-timetable-editor><h3>Grade horária</h3>${['Manhã','Tarde','Noite'].map(period=>`<fieldset data-timetable-period="${period}"><legend>${period}</legend><div data-timetable-rows>${grid[period].map(slot=>timetableEditorRow(slot)).join('')}</div><button type="button" class="secondary" data-add-time>Adicionar tempo</button></fieldset>`).join('')}</div>`;
}

function timetableEditorRow(slot={start:'',end:''}){
 return `<div class="grid timetable-time" data-timetable-time><label>Início<input type="time" data-time-start value="${esc(slot.start)}" required></label><label>Fim<input type="time" data-time-end value="${esc(slot.end)}" required></label><button type="button" class="secondary" data-remove-time>Remover tempo</button></div>`;
}

function bindTimetableEditor(root){
 root.querySelectorAll('[data-add-time]').forEach(button=>button.onclick=()=>{
  button.parentElement.querySelector('[data-timetable-rows]').insertAdjacentHTML('beforeend',timetableEditorRow());
 });
 root.addEventListener('click',event=>{if(event.target.closest('[data-remove-time]'))event.target.closest('[data-timetable-time]').remove();});
}

function readTimetable(form){
 return Object.fromEntries([...form.querySelectorAll('[data-timetable-period]')].map(group=>[
  group.dataset.timetablePeriod,[...group.querySelectorAll('[data-timetable-time]')].map(row=>({start:row.querySelector('[data-time-start]').value,end:row.querySelector('[data-time-end]').value}))
 ]));
}

function timetableDetails(row){
 const grid=timetableValue(row);
 return ['Manhã','Tarde','Noite'].map(period=>detailRow(period,grid[period].map(slot=>slot.start+'–'+slot.end).join(' / ')||'Sem tempos cadastrados')).join('');
}

function offerPendingSubjectSchedules(result){
 const ids=result.pending_subjects||[];
 if(!ids.length)return;
 const choice=document.createElement('dialog');choice.className='admin-dialog';
 choice.innerHTML=`<h2>Horários pendentes</h2><p>${ids.length} disciplinas ficaram sem tempos. Deseja remarcar as pendências agora?</p><div class="modal-actions"><button type="button" class="secondary" data-remap-later>Remarcar depois</button><button type="button" data-remap-now>Remarcar agora</button></div>`;
 choice.onclose=()=>choice.remove();
 choice.querySelector('[data-remap-later]').onclick=()=>choice.close();
 let nextIndex=0;
 const next=()=>{
  const id=ids[nextIndex++];
  const subject=state.subjects.find(row=>row.id===id);
  if(!subject){notify('Remarcação das disciplinas concluída.');return;}
  const dialog=document.createElement('dialog');dialog.className='admin-dialog';
  dialog.innerHTML=`<h2>Remarcar horários</h2><p>${nextIndex} de ${ids.length} · ${esc(subject.name)}</p><div data-queue-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-later>Remarcar depois</button><button type="button" class="secondary" data-cancel-subject>Cancelar disciplina</button><button type="button" data-edit-subject>Marcar tempos</button></div>`;
  dialog.onclose=()=>dialog.remove();
  dialog.querySelector('[data-later]').onclick=()=>dialog.close();
  dialog.querySelector('[data-edit-subject]').onclick=()=>{dialog.close();void adminDialog('subjects',subject.id,'edit',next);};
  dialog.querySelector('[data-cancel-subject]').onclick=async()=>{
   if(!window.confirm('Deseja cancelar a disciplina '+subject.name+'?'))return;
   try{await api('admin',{entity:'subjects',action:'cancel',id:subject.id,confirmed:true});state=await api('state');dialog.close();render();next();}
   catch(error){dialog.querySelector('[data-queue-error]').textContent=error.message;}
  };
  document.body.append(dialog);dialog.showModal();
 };
 choice.querySelector('[data-remap-now]').onclick=()=>{choice.close();next();};
 document.body.append(choice);choice.showModal();
}

function semestersView(){
 const rows=state.semesters||[];
 document.querySelector('#content').innerHTML=`<section class="panel"><h2>Semestres cadastrados</h2><div style="overflow:auto"><table class="table"><thead><tr><th>Nome</th><th>Ano</th><th>Semestre</th><th>Início</th><th>Término</th><th>Reservas</th><th>Ações</th></tr></thead><tbody>${rows.map(row=>`<tr><td>${esc(row.name)}</td><td>${esc(row.year)}</td><td>${esc(row.semester)}º</td><td>${fmt(row.start)}</td><td>${fmt(row.end)}</td><td>${row.id===state.semester.semester_id?'Em uso':''}</td><td><div class="row-actions"><button type="button" class="icon-button" data-view-semester="${row.id}" title="Ver detalhes" aria-label="Ver detalhes: ${esc(row.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths.view}</svg></button><button type="button" class="icon-button" data-edit-semester="${row.id}" title="Editar semestre" aria-label="Editar semestre: ${esc(row.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths.edit}</svg></button><button type="button" class="icon-button danger" data-delete-semester="${row.id}" title="Excluir semestre" aria-label="Excluir semestre: ${esc(row.name)}" ${row.id===state.semester.semester_id?'disabled':''}><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths.delete}</svg></button><button type="button" class="icon-button" data-activate-semester="${row.id}" title="Colocar em exercício" aria-label="Colocar em exercício: ${esc(row.name)}" ${row.id===state.semester.semester_id?'disabled':''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 12V4a2 2 0 0 1 4 0v6l2-1 2 1 2 1 1 2-1 6-3 3h-5l-4-4-3-5a2 2 0 0 1 3-2l2 3"/></svg></button></div></td></tr>`).join('')}</tbody></table></div><div class="modal-actions"><button type="button" id="add-semester">Adicionar semestre</button></div></section><div id="error"></div>`;
 document.querySelector('#add-semester').onclick=addSemesterDialog;
 document.querySelectorAll('[data-delete-semester]').forEach(button=>button.onclick=async()=>{
  const row=rows.find(row=>row.id===Number(button.dataset.deleteSemester));
  if(!window.confirm('Excluir definitivamente '+row.name+' e todos os seus cursos, disciplinas, laboratórios, reservas e usuários exclusivos? Os dados compartilhados com outros semestres serão preservados.'))return;
  button.disabled=true;
  try{await api('delete-semester',{id:row.id,confirmed:true});if(adminSemesterId===row.id)adminSemesterId=null;state=await api('state');render();notify('Semestre e dados exclusivos excluídos.');}catch(e){error(e.message);button.disabled=false;}
 });
 document.querySelectorAll('[data-activate-semester]').forEach(button=>button.onclick=async()=>{
  const row=rows.find(row=>row.id===+button.dataset.activateSemester);
  if(!row||!window.confirm('Você realmente quer mudar o semestre em exercício para '+row.name+'?'))return;
  try{await api('activate-semester',{id:+button.dataset.activateSemester,confirmed:true});state=await api('state');render();notify('Semestre das reservas atualizado.')}catch(e){error(e.message)}
 });
 document.querySelectorAll('[data-view-semester]').forEach(button=>button.onclick=()=>semesterDialog(+button.dataset.viewSemester,false));
 document.querySelectorAll('[data-edit-semester]').forEach(button=>button.onclick=()=>semesterDialog(+button.dataset.editSemester,true));
}

function addSemesterDialog(){
 if(state.user.role!=='admin')return;
 document.querySelector('#add-semester-dialog')?.remove();
 const source={...state.semester},dialog=document.createElement('dialog');dialog.id='add-semester-dialog';dialog.className='admin-dialog';
 dialog.innerHTML=`<form><h2>Adicionar semestre</h2><div class="grid">${inputField('Ano','year',new Date().getFullYear(),'number','min="1900" max="9999"')}${selectField('Semestre','semester',1,[[1,'1º semestre'],[2,'2º semestre']])}${inputField('Data de início','start','','date')}${inputField('Data de término','end','','date')}</div>${timetableEditor(source)}<p>Nome automático: <strong data-new-semester-name>${new Date().getFullYear()}S1</strong></p><p>Origem da cópia: <b>${esc(source.name)}</b>. Serão copiados cursos, laboratórios, disciplinas, professores, coordenadores e somente as reservas semanais. As contas e senhas serão mantidas.</p><p>As semanais usarão os mesmos dias da semana dentro das novas datas. Se a grade mudar, reservas nos tempos alterados serão canceladas e as disciplinas afetadas ficarão sem tempos. Reservas avulsas, pontuais, aulas extras e exceções de datas específicas ficam apenas na origem.</p><div data-new-semester-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Criar semestre</button></div></form>`;
 document.body.appendChild(dialog);dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.onclose=()=>dialog.remove();
 const form=dialog.querySelector('form'),errorBox=dialog.querySelector('[data-new-semester-error]');bindTimetableEditor(dialog);
 const updateName=()=>{dialog.querySelector('[data-new-semester-name]').textContent=form.elements.year.value+'S'+form.elements.semester.value};
 form.elements.year.oninput=updateName;form.elements.semester.onchange=updateName;
 form.elements.start.onchange=()=>{form.elements.end.min=form.elements.start.value};
 form.onsubmit=async event=>{
  event.preventDefault();const name=form.elements.year.value+'S'+form.elements.semester.value;
  if(!window.confirm('Ao criar '+name+', todos os cursos, laboratórios, disciplinas, professores e coordenadores do semestre em exercício ('+source.name+') serão copiados para o novo semestre, junto com somente as reservas semanais. Avulsas, pontuais e extras não serão copiadas. O novo semestre ficará em exercício e os dados da origem serão preservados. Deseja continuar?'))return;
  const button=form.querySelector('[type=submit]');button.disabled=true;
  try{const result=await api('semesters',{...Object.fromEntries(new FormData(form)),timetable:readTimetable(form),confirm_timetable_changes:true,confirmed:true,source_semester_id:source.semester_id});state=await api('state');dialog.close();tab='Gerenciar semestres';render();notify('Semestre criado com a cópia dos cadastros e reservas semanais.');offerPendingSubjectSchedules(result)}catch(e){errorBox.textContent=e.message;button.disabled=false}
 };
 dialog.showModal();
}

function semesterDialog(id,editing){
 const row=state.semesters.find(row=>row.id===id);if(!row)return;
 document.querySelector('#semester-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='semester-dialog';dialog.className='admin-dialog';
 dialog.innerHTML=editing?`<form><h2>Editar semestre</h2><p>Nome automático: <strong data-semester-name>${esc(row.name)}</strong></p><div class="grid">${inputField('Ano','year',row.year,'number','readonly')}<label>Semestre<select name="semester" disabled><option value="1" ${row.semester===1?'selected':''}>1º semestre</option><option value="2" ${row.semester===2?'selected':''}>2º semestre</option></select></label>${inputField('Data de início','start',row.start,'date')}${inputField('Data de término','end',row.end,'date')}</div>${timetableEditor(row)}${id===state.semester.semester_id?'<p>Este semestre está em exercício. Suas datas determinam os limites das novas reservas.</p>':''}<div data-semester-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Salvar alterações</button></div></form>`:`<h2>Detalhes do semestre</h2><dl class="record-details">${detailRow('Nome',row.name)}${detailRow('Ano',row.year)}${detailRow('Semestre',row.semester+'º')}${detailRow('Data de início',fmt(row.start))}${detailRow('Data de término',fmt(row.end))}${detailRow('Situação',id===state.semester.semester_id?'Em exercício':'Fora de exercício')}${timetableDetails(row)}</dl><div class="modal-actions"><button type="button" class="secondary" data-close>Fechar</button></div>`;
 document.body.appendChild(dialog);dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.onclose=()=>dialog.remove();
 if(editing){
  bindTimetableEditor(dialog);
  const form=dialog.querySelector('form');
  form.elements.end.min=row.start;form.elements.start.onchange=()=>{form.elements.end.min=form.elements.start.value};
  form.onsubmit=async event=>{
   event.preventDefault();
   const timetable=readTimetable(form);
   const changed=JSON.stringify(timetable)!==JSON.stringify(timetableValue(row));
   const warning=changed?'Os pedidos e reservas que usarem os horários alterados serão automaticamente cancelados e precisarão ser refeitos. As disciplinas afetadas ficarão sem tempos até serem remarcadas ou canceladas. Deseja continuar?':'Você deseja realmente salvar as alterações?';
   if(!window.confirm(warning))return;
   const button=form.querySelector('button[type="submit"]');button.disabled=true;
   try{const result=await api('edit-semester',{...Object.fromEntries(new FormData(form)),timetable,confirm_timetable_changes:true,id,confirmed:true});adminSemesterId=id;state=await api('state');dialog.close();render();notify('Semestre atualizado.');offerPendingSubjectSchedules(result)}catch(e){dialog.querySelector('[data-semester-error]').textContent=e.message;button.disabled=false}
  };
 }
 dialog.showModal();
}

function profileView(){
 const user=state.user;
 document.querySelector('#content').innerHTML=`<section class="panel"><h2>Meu perfil</h2><dl class="record-details">${detailRow('ID',user.display_id??user.id)}${detailRow('Nome',user.name)}${detailRow('Abreviação',user.abbreviation||'Não informada')}${detailRow('Usuário / login',user.login)}${detailRow('Tipo',roleName[user.role])}</dl><div class="modal-actions">${user.role==='admin'?'':`<button type="button" class="secondary" data-profile-field="abbreviation">Alterar abreviação</button><button type="button" class="secondary" data-profile-field="login">Alterar nome de usuário</button>`}<button type="button" id="profile-change-password">Alterar senha</button></div></section>`;
 document.querySelectorAll('[data-profile-field]').forEach(button=>button.onclick=()=>editProfileField(button.dataset.profileField));
 document.querySelector('#profile-change-password').onclick=()=>{
  document.querySelector('#profile-password-dialog')?.remove();
  const dialog=document.createElement('dialog');dialog.id='profile-password-dialog';dialog.className='admin-dialog';
  dialog.innerHTML=`<form><h2>Você quer realmente alterar a senha?</h2>${inputField('Senha atual','current_password','','password','autocomplete="current-password"')}${inputField('Nova senha','new_password','','password','minlength="6" autocomplete="new-password"')}${inputField('Confirmação da nova senha','confirmation','','password','minlength="6" autocomplete="new-password"')}<small>Mínimo de 6 caracteres, uma letra e um número.</small><div class="profile-password-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Sim, alterar senha</button></div></form>`;
  document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
  dialog.querySelector('form').onsubmit=async event=>{
   event.preventDefault();const submit=dialog.querySelector('[type=submit]');submit.disabled=true;
   try{const data=Object.fromEntries(new FormData(event.target));if(data.new_password!==data.confirmation)throw Error('As novas senhas não coincidem.');await api('change-password',{...data,confirmed:true});dialog.close();notify('Senha alterada com sucesso.');}
   catch(error){dialog.querySelector('.profile-password-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false}
  };
 };
}

function editProfileField(field){
 if(state.user.role==='admin')return;
 const label=field==='login'?'nome de usuário':'abreviação',limit=field==='login'?60:120;
 document.querySelector('#profile-edit-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='profile-edit-dialog';dialog.className='admin-dialog';
 dialog.innerHTML=`<form><h2>Alterar ${label}</h2>${inputField(field==='login'?'Novo nome de usuário / login':'Nova abreviação','value',state.user[field]||'','text',`maxlength="${limit}" autocomplete="off"`)}<div class="profile-edit-error" role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit">Salvar</button></div></form>`;
 document.body.append(dialog);if(field==='login')dialog.querySelector('[name=value]').dataset.lowercaseLogin='true';dialog.onclose=()=>dialog.remove();dialog.querySelector('[data-close]').onclick=()=>dialog.close();dialog.showModal();
 dialog.querySelector('form').onsubmit=async event=>{
  event.preventDefault();if(!window.confirm(`Você quer realmente alterar ${field==='login'?'o nome de usuário':'a abreviação'}?`))return;
  const submit=dialog.querySelector('[type=submit]');submit.disabled=true;
  try{state.user=await api('change-profile',{field,value:new FormData(event.target).get('value'),confirmed:true});dialog.close();render();notify('Perfil atualizado.');}
  catch(error){dialog.querySelector('.profile-edit-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false}
 };
}

document.addEventListener('input',event=>{
 const input=event.target;
 if(!input.matches('input[name="login"],input[data-lowercase-login]'))return;
 const start=input.selectionStart,end=input.selectionEnd;
 input.value=input.value.toLowerCase();input.setSelectionRange(start,end);
});

function requiredPasswordChange(){
 app.innerHTML=`<section class="panel login"><h2>Defina sua nova senha</h2><p>${esc(state.user.name)}, sua senha é temporária. Escolha uma nova senha para acessar o sistema.</p><form id="required-password-form">${inputField('Senha temporária','current_password','','password','autocomplete="current-password"')}${inputField('Nova senha','new_password','','password','minlength="6" autocomplete="new-password"')}${inputField('Confirme a nova senha','confirmation','','password','minlength="6" autocomplete="new-password"')}<small>Mínimo de 6 caracteres, uma letra e um número. Use uma senha diferente da temporária.</small><div id="required-password-error" role="alert"></div><button type="submit">Salvar nova senha</button><button type="button" class="secondary" id="required-password-logout">Sair</button></form></section>`;
 document.querySelector('#required-password-logout').onclick=async()=>{await api('logout',{});state=null;auth(false)};
 document.querySelector('#required-password-form').onsubmit=async event=>{
  event.preventDefault();const submit=event.target.querySelector('[type=submit]');submit.disabled=true;
  try{const data=Object.fromEntries(new FormData(event.target));if(data.new_password!==data.confirmation)throw Error('As novas senhas não coincidem.');await api('change-password',{...data,confirmed:true});state=await api('state');render();notify('Nova senha salva.');}
  catch(error){document.querySelector('#required-password-error').innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false}
 };
}

async function downloadSystemBackup(prefix='backup-completo'){
 const response=await CDTITabAuth.fetch('/api/backup',{cache:'no-store'});
 if(!response.ok){const error=await response.json();throw Error(error.error||'Não foi possível gerar o backup.')}
 const blob=await response.blob(),url=URL.createObjectURL(blob),link=document.createElement('a');
 link.href=url;link.download=prefix+'-'+new Date().toISOString().replace(/[:.]/g,'-')+'.cdti-backup';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function backupView(){
 if(state.user.role!=='admin')return;
 document.querySelector('#content').innerHTML=`<section class="panel"><h2>Backup completo do sistema</h2><p>Salva usuários, senhas protegidas, cursos, disciplinas, laboratórios, reservas, exceções, configurações e históricos em um arquivo próprio de backup.</p><button type="button" id="download-system-backup">Gerar e baixar backup</button></section><section class="panel"><h2>Restaurar todos os dados</h2><p>A restauração substitui todos os dados do sistema pelos dados do arquivo. Os dados atuais serão totalmente perdidos se você não guardar um backup antes.</p><form id="restore-system-form"><label>Arquivo de backup<input type="file" name="backup" accept=".cdti-backup,.db" required></label><label class="schedule-list-toggle"><input type="checkbox" name="backup_current" checked>Fazer backup dos dados atuais antes de restaurar</label><p>Com essa opção marcada, o backup atual será baixado e uma cópia também será guardada na pasta backups do sistema.</p><button type="submit" class="delete-button">Restaurar dados</button></form></section><div id="backup-error" role="alert"></div>`;
 const download=document.querySelector('#download-system-backup'),form=document.querySelector('#restore-system-form');
 const errorBox=document.querySelector('#backup-error');
 download.onclick=async()=>{download.disabled=true;try{await downloadSystemBackup();notify('Arquivo de backup gerado.');}catch(error){errorBox.innerHTML=`<div class="error">${esc(error.message)}</div>`}finally{download.disabled=false}};
 form.onsubmit=async event=>{
  event.preventDefault();const file=form.elements.namedItem('backup').files[0],backupCurrent=form.elements.namedItem('backup_current').checked;
  if(!file)return;
  if(file.size>20*1024*1024){errorBox.textContent='O backup deve ter até 20 MB.';return}
  if(!window.confirm('Você quer realmente restaurar todos os dados? Os dados atuais serão totalmente substituídos pelos dados do backup.'+(backupCurrent?' Será feito um backup dos dados atuais antes.':' Você optou por NÃO guardar um backup dos dados atuais.')))return;
  const submit=form.querySelector('[type=submit]');submit.disabled=true;download.disabled=true;errorBox.textContent='';
  try{
   const encoded=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]);reader.onerror=()=>reject(Error('Não foi possível ler o arquivo.'));reader.readAsDataURL(file)});
   if(backupCurrent)await downloadSystemBackup('antes-restauracao');
   await api('restore',{file:encoded,backup_current:backupCurrent,confirmed:true});
   // A restored database can reuse IDs from a different semester. Start a new
   // document so dates, filters, pending reads and cached selections all expire.
   state=null;window.location.reload();
  }catch(error){errorBox.innerHTML=`<div class="error">${esc(error.message)}</div>`;submit.disabled=false;download.disabled=false}
 };
}
