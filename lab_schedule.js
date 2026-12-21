let consultSpaceKind='all';
let labScheduleSemesterId=null,labScheduleSemesterRequests=[],labScheduleSemesterLabs=[],labScheduleSemesterSlots=[];
let labScheduleDate='',labScheduleSequence=0,labScheduleResizeObserver=null,labScheduleShowReservations=false,labSchedulePeriod='morning';
let labConsultPeriod='all',classroomPeriod='all';
const labConsultPositions=new Map();

function saveLabConsultPosition(root=document){
 const grid=root.querySelector('[data-lab-consult-position]');
 if(!grid)return;
 labConsultPositions.set(grid.dataset.labConsultPosition,{
  top:grid.scrollTop,left:grid.scrollLeft,pageX:window.scrollX,pageY:window.scrollY
 });
}

function restoreLabConsultPosition(content,key){
 const grid=content.querySelector('.schedule-scroll');
 grid.dataset.labConsultPosition=key;
 const saved=labConsultPositions.get(key);
 if(!saved)return;
 window.scrollTo({left:saved.pageX,top:saved.pageY,behavior:'instant'});
 grid.scrollTo({left:saved.left,top:saved.top,behavior:'instant'});
}
const scheduleFilters={key:'',open:false};
const scheduleFilterFields=[['title','Disciplina do dia','Todas'],['professor','Professor do dia','Todos'],['course','Curso','Todos'],['subject_semester','Semestre/Ano','Todos']];
const schedulePeriods=[['morning','Manhã'],['afternoon','Tarde'],['night','Noite']];
function scheduleDateLabel(day){
 const weekday=new Intl.DateTimeFormat('pt-BR',{weekday:'long',timeZone:'UTC'}).format(new Date(day+'T12:00:00Z')).replace(/-feira$/,'');
 return 'Data da consulta: '+weekday;
}
function schedulePeriodButtons(grid,selected){
 const options=[...schedulePeriods.filter(([key])=>scheduleColumns(grid,key).length),['all','Todos']];
 return `<div class="schedule-period-buttons" role="group" aria-label="Período da consulta">${options.map(([value,label])=>`<button type="button" data-schedule-period="${value}" aria-pressed="${selected===value}" class="${selected===value?'active':''}">${label}</button>`).join('')}</div>`;
}

function scheduleColumns(grid,onlyPeriod=null){
 const names=grid.slots||state.slots;
 const assigned=grid.slot_periods||state.slot_periods;
 return schedulePeriods.flatMap(([key,period],groupIndex)=>{
  if(onlyPeriod&&onlyPeriod!==key)return [];
  const entries=names.map((name,index)=>({
   name,id:index+1,period:assigned?.[index]||(Number(name.slice(0,2))<13?'Manhã':Number(name.slice(0,2))<18?'Tarde':'Noite')
  })).filter(slot=>slot.period===period);
  if(!entries.length)return onlyPeriod?[]:[{name:period.toUpperCase(),period,empty:true,start:groupIndex>0}];
  return entries.map((slot,index)=>({...slot,start:!onlyPeriod&&groupIndex>0&&index===0}));
 });
}

function scheduleColumnHeader(slot){
 return `<th scope="col" data-column-period="${slot.period}" ${slot.empty?'data-empty-period':''} class="${slot.start?'schedule-period-start ':''}${slot.empty?'schedule-afternoon':''}">${esc(slot.name)}</th>`;
}

function scheduleColumnCell(slot,html){
 if(slot.empty)return `<td class="schedule-afternoon ${slot.start?'schedule-period-start':''}" aria-label="${esc(slot.period)} sem tempos"></td>`;
 return slot.start?html.replace('<td class="','<td class="schedule-period-start '):html;
}
function clearScheduleReservationSelection(){
 document.querySelectorAll('.lab-schedule-grid .schedule-reservation-selected,.lab-schedule-grid .schedule-selection-time,.lab-schedule-grid .schedule-selection-room,.lab-schedule-grid .schedule-booking-selected').forEach(element=>element.classList.remove('schedule-reservation-selected','schedule-selection-time','schedule-selection-room','schedule-booking-selected'));
}
function selectScheduleReservation(table,id){
 clearScheduleReservationSelection();
 const headings=table.tHead?.rows[table.tHead.rows.length-1]?.cells;
 table.querySelectorAll('[data-schedule-reservation]').forEach(booking=>{
  if(booking.dataset.scheduleReservation!==id)return;
  const cell=booking.closest('td');if(!cell||cell.closest('table')!==table)return;
  booking.classList.add('schedule-booking-selected');
  cell.classList.add('schedule-reservation-selected');
  headings?.[cell.cellIndex]?.classList.add('schedule-selection-time');
  cell.parentElement.querySelector('th[scope="row"]')?.classList.add('schedule-selection-room');
 });
}
document.addEventListener('click',event=>{
 const table=event.target.closest?.('.lab-schedule-grid');
 if(!table){clearScheduleReservationSelection();return}
 const booking=event.target.closest?.('[data-schedule-reservation]')||event.target.closest?.('td.schedule-booked')?.querySelector('[data-schedule-reservation]');
 if(booking&&booking.closest('.lab-schedule-grid')===table)selectScheduleReservation(table,booking.dataset.scheduleReservation);
});
function scheduleDate(value,semester=state.user.role==='admin'&&section!=='Semestre'?adminSelectedSemester():state.semester){
 const today=new Date();const local=[today.getFullYear(),String(today.getMonth()+1).padStart(2,'0'),String(today.getDate()).padStart(2,'0')].join('-');
 const day=/^\d{4}-\d{2}-\d{2}$/.test(value||'')?value:local;
 return day<semester.start?semester.start:day>semester.end?semester.end:day;
}
function scheduleProfessorName(name){const words=String(name||'').trim().split(/\s+/).filter(Boolean);return words.length>1?words[0]+' '+words[words.length-1]:words[0]||''}
function scheduleUserAbbreviation(row){return row.professor_abbreviation||(!row.professor||row.professor==='Professor indefinido'?'Professor indefinido':'Abreviação não informada')}
function scheduleDisciplineAbbreviation(row){return row.abbreviation||(row.kind==='avulsa'?row.title:'Abreviação não informada')}
function coordinatorLabConsultActive(){return state.user.role==='coordenador'&&section==='Coordenador'&&tab==='Consultar laboratórios'}
function scheduleCell(reservations,lab,slot,futureSpecial=[]){
 const rows=reservations.filter(r=>r.lab===lab&&r.slots.includes(slot));
 const owned=rows.find(r=>coordinatorLabConsultActive()?state.courses.some(course=>course.id===r.course_id&&course.coordinator_id===state.user.id):r.owner!=null&&r.owner===state.user.id);
 const ownedClass=owned?' schedule-owned '+(['avulsa','pontual'].includes(owned.kind)||owned.is_exception?'schedule-owned-orange':'schedule-owned-green'):'';
 const future=futureSpecial.find(item=>item.lab===lab&&item.slot===slot);
 const freeLabel=future?'Livre nesta data. Reserva avulsa ou exceção futura em '+fmt(future.date)+'.':'Livre';
 return rows.length?`<td class="schedule-booked${ownedClass}">${rows.map(r=>`<div data-schedule-reservation="${esc(r.id)}" class="schedule-booking ${['avulsa','pontual'].includes(r.kind)||r.is_exception?'schedule-booking-orange':''}" title="${r.is_exception?'Exceção de laboratório':r.kind==='avulsa'?'Reserva avulsa':r.kind==='pontual'?'Reserva pontual / aula extra':'Reserva normal'}"><b class="schedule-subject" title="${esc(r.title)}">${esc(scheduleDisciplineAbbreviation(r))}${r.course_abbreviation||r.course?` (${esc(r.course_abbreviation||'Sigla não informada')}${r.subject_semester?' '+esc(r.subject_semester):''})`:''}</b><span title="${esc(r.professor)}">${esc(scheduleUserAbbreviation(r))}${r.is_classroom_lesson?'':' ('+esc(requestCode(r))+')'}</span></div>`).join('')}</td>` :`<td class="schedule-free"><span class="${future?'schedule-free-future':''}" aria-label="${esc(freeLabel)}" title="${esc(freeLabel)}">—</span></td>`;
}
function scheduleFilterControls(reservations,day,filters=scheduleFilters){
 const key=String(state.user.id);
 if(filters.key!==key){
  filters.key=key;
  filters.open=false;
  for(const [field] of scheduleFilterFields)filters[field]='';
 }
 const selects=scheduleFilterFields.map(([field,label,all])=>{
  const values=[...new Set([...reservations.map(row=>String(row[field]??'')),filters[field]].filter(Boolean))].sort((a,b)=>a.localeCompare(b,'pt-BR',{numeric:true}));
  return `<label>${label}<select data-schedule-filter="${field}"><option value="">${all}</option>${values.map(value=>`<option value="${esc(value)}" ${value===filters[field]?'selected':''}>${esc(value)}</option>`).join('')}</select></label>`;
 });
 return `<details class="reservation-filters" data-schedule-filters ${filters.open?'open':''}><summary>Filtros<button type="button" class="secondary filter-clear-button" data-clear-schedule-filters>Limpar filtros</button></summary><div class="reservation-filter-fields">${selects.join('')}</div></details>`;
}
function scheduleFilterMatcher(filters){
 const fields=scheduleFilterFields.map(([field])=>field).filter(field=>filters[field]);
 if(!fields.length)return undefined;
 return row=>fields.every(field=>String(row[field]??'')===filters[field]);
}
function bindScheduleFilters(content,reservations,filters=scheduleFilters){
 const panel=content.querySelector('[data-schedule-filters]');
 if(!panel)return;
 const fields=[...panel.querySelectorAll('[data-schedule-filter]')];
 const cells=content.querySelectorAll('.schedule-booked');
 const highlight=()=>{
  for(const field of fields)filters[field.dataset.scheduleFilter]=field.value;
  const matches=scheduleFilterMatcher(filters);
  const ids=new Set(matches?reservations.filter(matches).map(row=>String(row.id)):[]);
  for(const cell of cells)cell.classList.toggle('schedule-filter-match',[...cell.children].some(booking=>ids.has(booking.dataset.scheduleReservation)));
 };
 for(const field of fields)field.addEventListener('change',highlight);
 panel.ontoggle=()=>{if(panel.isConnected)filters.open=panel.open};
 panel.querySelector('[data-clear-schedule-filters]').onclick=event=>{
  event.preventDefault();event.stopPropagation();
  for(const field of fields)field.value='';
  highlight();
 };
 highlight();
}
function scheduleReservationList(reservations){
 if(!reservations.length)return '<p class="schedule-empty">Nenhuma reserva aprovada para este dia.</p>';
 return `<table class="table"><thead><tr><th>Reserva</th><th>Disciplina / atividade</th><th>Curso</th><th>Professor</th><th>Laboratório</th><th>Horários</th></tr></thead><tbody>${reservations.map(r=>`<tr><td>${esc(requestCode(r))}</td><td>${esc(scheduleDisciplineAbbreviation(r))}</td><td>${esc(r.course_abbreviation||(r.course?'Sigla não informada':'—'))}</td><td>${esc(scheduleUserAbbreviation(r))}</td><td>${esc(knownLabs().find(l=>l.id===r.lab)?.name||'Não definido')}</td><td>${r.slots.map(id=>esc(state.slots[id-1]||'')).join(' / ')}</td></tr>`).join('')}</tbody></table>`;
}
function fitScheduleViewport(firstNight,slotCount,root=document){
 const region=root.querySelector('.schedule-scroll'),table=region?.querySelector('.lab-schedule-grid');
 if(!region||!table)return;
 function fit(){
  if(!region.isConnected)return;
  const viewportWidth=document.documentElement.clientWidth;
  const left=Math.max(0,region.getBoundingClientRect().left);
  const width=Math.floor(Math.min(region.clientWidth,Math.max(1,viewportWidth-left-8)));
  if(!width)return;
  const headings=[...table.querySelectorAll('thead tr:last-child th')].slice(1);
  const firstPeriod=headings.find(heading=>!heading.hasAttribute('data-empty-period'))?.dataset.columnPeriod;
  const firstCount=Math.max(1,headings.filter(heading=>heading.dataset.columnPeriod===firstPeriod&&!heading.hasAttribute('data-empty-period')).length);
  const labWidth=Math.min(125,Math.max(94,Math.floor(width*.18)));
  const slotWidth=Math.max(1,Math.floor((width-labWidth-(headings.some(heading=>heading.hasAttribute('data-empty-period'))?38:0)-6)/firstCount));
  const widths=[labWidth,...headings.map(heading=>heading.hasAttribute('data-empty-period')?38:slotWidth)];
  let columns=table.querySelector('colgroup');
  if(!columns){columns=document.createElement('colgroup');table.insertBefore(columns,table.querySelector('thead'))}
  columns.replaceChildren(...widths.map(value=>{const column=document.createElement('col');column.style.width=value+'px';return column}));
  table.style.width=widths.reduce((sum,value)=>sum+value,0)+'px';
  table.style.setProperty('--schedule-lab-width',labWidth+'px');
  table.querySelectorAll('.schedule-subject,.schedule-booking>span').forEach(element=>{
   element.style.fontSize='';
   const available=element.clientWidth;
   if(element.scrollWidth>available&&available>0){const font=parseFloat(getComputedStyle(element).fontSize);element.style.fontSize=(Math.floor(font*(available-1)/element.scrollWidth*100)/100)+'px'}
  });
 }
 fit();
 labScheduleResizeObserver?.disconnect();
 if(typeof ResizeObserver!=='undefined'){labScheduleResizeObserver=new ResizeObserver(fit);labScheduleResizeObserver.observe(region)}
}
function semesterConsultListOptions(){
 const semester=state.semesters.find(row=>row.id===labScheduleSemesterId)||state.semester;
 return {target:'#schedule-day-reservations',day:scheduleDate(labScheduleDate,semester),semesterId:labScheduleSemesterId,readOnly:true,requests:labScheduleSemesterRequests};
}
function consultSpaceButtons(){
 return `<span class="schedule-space-divider" aria-hidden="true"></span>${[['labs','Laboratórios'],['classrooms','Salas de aula'],['all','Laboratórios e Salas de Aula']].map(([value,label])=>`<button type="button" data-consult-space="${value}" class="${consultSpaceKind===value?'active':''}" aria-pressed="${consultSpaceKind===value}">${label}</button>`).join('')}`;
}
function combinedConsultData(labData,classroomData,spaces,types,kind){
 const classroomTypes=new Set(types.filter(type=>type.is_classroom).map(type=>type.name));
 const eligible=space=>kind==='labs'?!space.is_classroom:kind==='classrooms'?space.is_classroom||classroomTypes.has(space.category):true;
 const labs=spaces.filter(space=>!space.is_incomplete&&eligible(space)).map(space=>({...space,category:space.is_classroom?'Sala de aula':space.category,display_color:types.find(type=>type.name===space.category)?.color||null}));
 const merged=mergeClassroomReservations(classroomData,labData);
 const classes=merged.classes.filter(lesson=>!String(lesson.id).startsWith('reservation-')).flatMap(lesson=>{
  const space=labs.find(row=>[row.abbreviation,row.name].some(value=>String(value||'').replace(/^(?:Sala|Laborat[oó]rio)\s+(?=\d+$)/i,'').toLowerCase()===lesson.room.toLowerCase()));
  return space?[{...lesson,id:'subject-'+lesson.id,lab:space.id,kind:'semanal',is_classroom_lesson:true}]:[];
 });
 return {...labData,labs,reservations:[...labData.reservations.filter(row=>labs.some(lab=>lab.id===row.lab)),...classes]};
}
async function labSchedule(options={}){
 const embedded=options.embedded===true,semesterConsult=options.semesterConsult===true;
 const unified=!embedded&&!semesterConsult&&section==='Laboratórios'&&tab==='Consultar geral';
 if(semesterConsult&&!state.semesters?.some(row=>row.id===labScheduleSemesterId))labScheduleSemesterId=state.semester.semester_id;
 const semester=semesterConsult?state.semesters.find(row=>row.id===labScheduleSemesterId):state.user.role==='admin'?adminSelectedSemester():state.semester;
 if(!semester)return;
 const consultKey=!embedded&&!semesterConsult&&section==='Laboratórios'&&['Consultar','Consultar geral'].includes(tab)
  ? (unified?'combined:':'')+state.user.id+':'+(semester.id??semester.semester_id) : null;
 const active=()=>embedded?section==='Reservas':semesterConsult?section==='Semestre'&&tab==='Consultar semestre':(section==='Laboratórios'&&['Consultar','Consultar geral'].includes(tab))||coordinatorLabConsultActive();
 const reload=()=>preserveFilterPosition(async()=>{if(embedded&&reservationDayOnly&&tab==='Pedidos de reserva')list();await labSchedule(options)});
 labScheduleDate=scheduleDate(labScheduleDate,semester);const day=labScheduleDate,sequence=++labScheduleSequence;
 const content=document.querySelector(options.target||'#content');
 if(!content)return;
 labScheduleResizeObserver?.disconnect();
 if(!content.querySelector('.schedule-panel'))content.innerHTML='<section class="panel"><p role="status">Carregando reservas do dia…</p></section>';
 try{
  let data=await api('lab-schedule?date='+encodeURIComponent(day)+(semesterConsult?'&semester_id='+labScheduleSemesterId:state.user.role==='admin'?'&semester_id='+semester.id:''));
  if(unified){
   const classroomData=await api('classroom-schedule?date='+encodeURIComponent(day)+(state.user.role==='admin'?'&semester_id='+semester.id:''));
   data=combinedConsultData(data,classroomData,state.spaces||state.labs,state.lab_types||[],consultSpaceKind);
  }
  const listState=!embedded&&labScheduleShowReservations&&['admin','tecnico'].includes(state.user.role)?await api('state'):null;
  if(sequence!==labScheduleSequence||!active()||!content.isConnected)return;
  if(listState)state=listState;
  if(semesterConsult){labScheduleSemesterRequests=data.requests||[];labScheduleSemesterLabs=data.labs||[];labScheduleSemesterSlots=data.slots||state.slots;}
  const labs=data.labs||state.labs;
  if(labs[0]&&!Object.hasOwn(labs[0],'display_order'))labs.sort((a,b)=>compareOptionLabels(a.name,b.name));
  const available=schedulePeriods.filter(([key])=>scheduleColumns(data,key).length);
  let selectedPeriod=embedded?labSchedulePeriod:labConsultPeriod;
  if(selectedPeriod!=='all'&&!available.some(([key])=>key===selectedPeriod))selectedPeriod=embedded?available[0]?.[0]||'all':'all';
  if(embedded)labSchedulePeriod=selectedPeriod;else labConsultPeriod=selectedPeriod;
  const slots=scheduleColumns(data,selectedPeriod==='all'?null:selectedPeriod);
  const visibleReservations=data.reservations.filter(r=>r.slots.some(id=>slots.some(slot=>slot.id===id)));
  const visibleRequestCount=new Set(visibleReservations.filter(reservation=>!reservation.is_classroom_lesson).map(reservation=>reservation.id)).size;
  const firstNight=slots.findIndex(slot=>slot.period==='Noite');
  const weekday=new Intl.DateTimeFormat('pt-BR',{weekday:'long'}).format(new Date(day+'T12:00:00'));
  const showFilters=coordinatorLabConsultActive()||
   (section==='Laboratórios'&&['Consultar','Consultar geral'].includes(tab)&&['professor','coordenador','tecnico','funcionario'].includes(state.user.role));
  if(consultKey)saveLabConsultPosition(content);
  content.innerHTML=`<section class="panel schedule-panel${unified?' unified-consult-panel':''}">${!semesterConsult&&!embedded&&state.user.role==='admin'?adminSemesterFilterField('schedule'):''}${semesterConsult?`<label class="schedule-semester-selector">Semestre<select id="schedule-semester">${[...state.semesters].sort((a,b)=>compareOptionLabels(a.name,b.name)).map(row=>`<option value="${row.id}" ${row.id===labScheduleSemesterId?'selected':''}>${esc(row.name)}${row.id===state.semester.semester_id?' · Em exercício':''}</option>`).join('')}</select></label>`:''}<div class="schedule-toolbar schedule-toolbar-inline"><h2>${unified?'Consulta de laboratórios e salas de aula':'Consulta de laboratórios'}</h2><p class="schedule-day-summary"><b>${esc(weekday)}, ${fmt(day)}</b>${unified?'':' · '+visibleRequestCount+' '+(visibleRequestCount===1?'reserva aprovada':'reservas aprovadas')}</p>${unified?'':`<p class="schedule-help" title="Escolha a data na primeira célula. As células mostram a atividade, o curso e o professor. — indica horário livre.">Escolha a data na primeira célula. As células mostram a atividade, o curso e o professor. — indica horário livre.</p>`}<button type="button" class="secondary" id="schedule-refresh">Atualizar</button>${!embedded?'<button type="button" class="secondary" id="schedule-fullscreen-toggle" aria-pressed="false">Tela cheia</button>':''}${['admin','tecnico'].includes(state.user.role)?'<button type="button" class="secondary" id="schedule-export-excel">Transformar em Excel</button>':''}</div>${unified?schedulePeriodButtons(data,selectedPeriod).replace('</div>',consultSpaceButtons()+'</div>'):schedulePeriodButtons(data,selectedPeriod)}${showFilters?scheduleFilterControls(visibleReservations,day):''}<div class="schedule-scroll" role="region" aria-label="Grade de reservas dos laboratórios" tabindex="0"><table class="lab-schedule-grid schedule-compact"><caption>Reservas aprovadas em ${fmt(day)}</caption><thead><tr><th scope="col" class="schedule-corner"><label for="schedule-date">${esc(scheduleDateLabel(day))}</label><input id="schedule-date" type="date" min="${semester.start}" max="${semester.end}" value="${day}" required><div class="schedule-date-nav"><button type="button" id="schedule-previous" aria-label="Dia anterior" ${day<=semester.start?'disabled':''}>‹</button><button type="button" id="schedule-next" aria-label="Próximo dia" ${day>=semester.end?'disabled':''}>›</button></div></th>${slots.map(scheduleColumnHeader).join('')}</tr></thead><tbody>${labs.map(lab=>`<tr><th scope="row" class="schedule-lab"><div class="schedule-lab-heading"><b${lab.display_color?` style="color:${esc(lab.display_color)}"`:''}>${esc(lab.abbreviation)}</b><small>${esc(lab.is_incomplete?'(Falta preencher: tipo)':lab.category||'Classificação não informada')}</small></div></th>${slots.map(slot=>scheduleColumnCell(slot,slot.empty?'':scheduleCell(data.reservations,lab.id,slot.id,data.future_special_slots||[]))).join('')}</tr>`).join('')}</tbody></table></div>${!embedded&&['tecnico','admin'].includes(state.user.role)?`<label class="schedule-list-toggle"><input id="schedule-show-reservations" type="checkbox" aria-controls="schedule-day-reservations" ${labScheduleShowReservations?'checked':''}>Mostrar todas as reservas deste dia</label><div id="schedule-day-reservations" class="schedule-day-reservations" role="region" aria-label="Lista de reservas do dia" ${labScheduleShowReservations?'':'hidden'}></div>`:''}${embedded||visibleReservations.length?'':'<p class="schedule-empty" role="status">Nenhuma reserva aprovada para este dia. Todos os laboratórios estão livres.</p>'}</section>`;
  if(unified){
   const dailyList=content.querySelector('#schedule-day-reservations');
   if(dailyList)content.querySelector('.schedule-scroll').append(dailyList);
   const controls=content.querySelector('.schedule-period-buttons');
   const divider=document.createElement('span');divider.className='schedule-space-divider';divider.setAttribute('aria-hidden','true');controls.append(divider);
   for(const id of ['schedule-refresh','schedule-fullscreen-toggle','schedule-export-excel']){
    const button=content.querySelector('#'+id);if(button)controls.append(button);
   }
  }
  bindAdminSemesterFilters();
  if(showFilters)bindScheduleFilters(content,visibleReservations);
  const semesterSelect=content.querySelector('#schedule-semester');
  if(semesterSelect)semesterSelect.onchange=()=>{labScheduleSemesterId=+semesterSelect.value;labScheduleDate='';void reload()};
  fitScheduleViewport(firstNight,slots.length,content);
  content.querySelectorAll('[data-schedule-period]').forEach(button=>button.onclick=()=>{if(selectedPeriod===button.dataset.schedulePeriod)return;if(embedded)labSchedulePeriod=button.dataset.schedulePeriod;else labConsultPeriod=button.dataset.schedulePeriod;void reload()});
  content.querySelectorAll('[data-consult-space]').forEach(button=>button.onclick=()=>{consultSpaceKind=button.dataset.consultSpace;void reload()});
  const showReservations=content.querySelector('#schedule-show-reservations');
  if(showReservations){
   if(labScheduleShowReservations)list(semesterConsult?semesterConsultListOptions():{target:'#schedule-day-reservations',day});
   showReservations.onchange=()=>{labScheduleShowReservations=showReservations.checked;void reload()};
  }
  if(consultKey)restoreLabConsultPosition(content,consultKey);
  const input=document.querySelector('#schedule-date');input.onchange=()=>{if(!input.checkValidity()){input.reportValidity();return}labScheduleDate=input.value;void reload()};
  document.querySelector('#schedule-refresh').onclick=()=>void reload();
  if(!embedded)bindScheduleFullscreen(content);
  const excelButton=content.querySelector('#schedule-export-excel');
  if(excelButton)excelButton.onclick=async()=>{
   excelButton.disabled=true;excelButton.textContent='Gerando Excel…';
   try{
    const id=semesterConsult?labScheduleSemesterId:state.user.role==='admin'?semester.id:state.semester.semester_id;
    const response=await CDTITabAuth.fetch('/api/export-lab-schedule?semester_id='+id+'&date='+encodeURIComponent(day)+'&context='+(semesterConsult?'semester-consult':'current'),{cache:'no-store'});
    if(!response.ok){const result=await response.json();throw Error(result.error||'Não foi possível gerar o Excel.')}
    const blob=await response.blob(),url=URL.createObjectURL(blob),anchor=document.createElement('a');
    anchor.href=url;anchor.download=response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/)?.[1]||'Reservas.xlsx';
    document.body.appendChild(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);notify('Excel gerado com as reservas do semestre consultado.');
   }catch(error){notify(error.message)}finally{excelButton.disabled=false;excelButton.textContent='Transformar em Excel'}
  };

  for(const [id,delta] of [['schedule-previous',-1],['schedule-next',1]])document.querySelector('#'+id).onclick=()=>{const date=new Date(day+'T12:00:00');date.setDate(date.getDate()+delta);labScheduleDate=scheduleDate([date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-'),semester);void reload()};
 }catch(e){if(sequence!==labScheduleSequence||!active()||!content.isConnected)return;content.innerHTML=`<section class="panel"><p class="error" role="alert">${esc(e.message)}</p><button id="schedule-retry">Tentar novamente</button></section>`;document.querySelector('#schedule-retry').onclick=()=>void reload()}
}

function syncScheduleFullscreen(){
 const content=document.querySelector('#content'),button=document.querySelector('#schedule-fullscreen-toggle');
 if(!content||!button)return;
 const active=document.fullscreenElement===content||content.classList.contains('schedule-fullscreen');
 button.textContent=active?'Sair da tela cheia':'Tela cheia';button.setAttribute('aria-pressed',String(active));
 const toolbar=content.querySelector('.schedule-toolbar'),periods=content.querySelector('.schedule-period-buttons');
 if(toolbar&&periods){
  if(active&&periods.parentElement!==toolbar){
   const placeholder=document.createComment('period buttons position');
   periods.before(placeholder);periods.fullscreenPlaceholder=placeholder;
   toolbar.prepend(periods);
  }else if(!active&&periods.fullscreenPlaceholder?.isConnected){
   periods.fullscreenPlaceholder.replaceWith(periods);delete periods.fullscreenPlaceholder;
  }
 }
 const list=content.querySelector('#schedule-day-reservations'),region=content.querySelector('.schedule-panel > .schedule-scroll');
 if(list&&region){
  if(active&&list.parentElement!==region){
   const placeholder=document.createComment('reservation list position');
   list.before(placeholder);list.fullscreenPlaceholder=placeholder;
   region.append(list);
  }else if(!active&&list.fullscreenPlaceholder?.isConnected){
   list.fullscreenPlaceholder.replaceWith(list);delete list.fullscreenPlaceholder;
  }
 }
}
function bindScheduleFullscreen(content){
 const button=content.querySelector('#schedule-fullscreen-toggle');if(!button)return;
 syncScheduleFullscreen();
 button.onclick=async()=>{
  if(document.fullscreenElement===content)await document.exitFullscreen();
  else if(content.classList.contains('schedule-fullscreen'))content.classList.remove('schedule-fullscreen');
  else if(content.requestFullscreen){try{await content.requestFullscreen()}catch{content.classList.add('schedule-fullscreen')}}
  else content.classList.add('schedule-fullscreen');
  syncScheduleFullscreen();
 };
}
document.addEventListener('click',event=>{
 const panel=document.querySelector('[data-schedule-filters][open]');
 if(!panel)return;
 const control=event.target.closest?.('summary,label,select,button');
 if(control&&panel.contains(control))return;
 panel.open=false;
 panel.ontoggle?.();
},true);
document.addEventListener('fullscreenchange',syncScheduleFullscreen);
document.addEventListener('keydown',event=>{if(event.key==='Escape'){document.querySelector('#content')?.classList.remove('schedule-fullscreen');syncScheduleFullscreen()}});

const classroomFilters={key:'',open:false};
let classroomDay='',classroomSequence=0;

function classroomConsultActive(){
 return section==='Laboratórios'&&tab==='Consultar sala de aula';
}

function classroomCell(classes){
 if(!classes?.length)return '<td class="schedule-free"><span aria-label="Livre">—</span></td>';
 return `<td class="schedule-booked">${classes.map(lesson=>{
  const stage=lesson.subject_semester?lesson.subject_semester+(lesson.unit==='ano'?'º ano':''):'';
  const context=[lesson.course_abbreviation||(lesson.course?'Sigla não informada':''),stage].filter(Boolean).join(' ');
  const label=scheduleDisciplineAbbreviation(lesson)+(context?' ('+context+')':'');
  return `<div class="schedule-booking" data-schedule-reservation="${esc(lesson.id)}">
   <b class="schedule-subject" title="${esc(lesson.title+(context?' ('+context+')':''))}">${esc(label)}</b>
   <span title="${esc(lesson.professor)}">${esc(scheduleUserAbbreviation(lesson))}</span>
  </div>`;
 }).join('')}</td>`;
}

function mergeClassroomReservations(data,labData){
 const roomName=value=>String(value||'').trim().replace(/^(?:Sala|Laborat[oó]rio)\s+(?=\d+$)/i,'');
 const labs=new Map(labData.labs.map(lab=>[lab.id,roomName(lab.abbreviation||lab.name)]));
 const classes=data.classes.map(lesson=>({...lesson,slots:[...lesson.slots]}));
 const reservedClasses=[];
 for(const reservation of labData.reservations){
  const room=labs.get(reservation.lab);
  if(!room)continue;
  if(!data.rooms.includes(room))data.rooms.push(room);
  for(const lesson of classes){
   if(lesson.room===room){
    lesson.slots=lesson.slots.filter(slot=>!reservation.slots.includes(slot));
   }
  }
  reservedClasses.push({
   ...reservation,id:'reservation-'+reservation.id,room,
   unit:reservation.course==='Engenharia de Produção'?'ano':'semestre'
  });
 }
 return {...data,classes:[...classes.filter(lesson=>lesson.slots.length),...reservedClasses]};
}

async function classroomConsult(){
 const content=document.querySelector('#content');
 const admin=state.user.role==='admin';
 const semester=admin?adminSelectedSemester():state.semester;
 const semesterId=semester.id??semester.semester_id;
 const positionKey='classroom:'+state.user.id+':'+semesterId;
 const day=classroomDay=scheduleDate(classroomDay,semester);
 const sequence=++classroomSequence;
 const current=()=>sequence===classroomSequence&&classroomConsultActive()&&content.isConnected;
 if(!content.querySelector('.schedule-panel'))content.innerHTML='<section class="panel"><p role="status">Carregando salas de aula…</p></section>';
 try{
  const query='?date='+encodeURIComponent(day)+(admin?'&semester_id='+semesterId:'');
  const [classroomData,labData]=await Promise.all([api('classroom-schedule'+query),api('lab-schedule'+query)]);
  if(!current())return;
  const data=mergeClassroomReservations(classroomData,labData);
  const rooms=[...data.rooms].sort(compareOptionLabels);
  if(classroomPeriod!=='all'&&!scheduleColumns(labData,classroomPeriod).length)classroomPeriod='all';
  const slots=scheduleColumns(labData,classroomPeriod==='all'?null:classroomPeriod);
  const visibleClasses=data.classes.filter(lesson=>lesson.slots.some(id=>slots.some(slot=>slot.id===id)));
  const firstNight=slots.findIndex(slot=>slot.period==='Noite');
  const cells=new Map();
  for(const lesson of visibleClasses){
   for(const slot of lesson.slots){
    const key=JSON.stringify([lesson.room,slot]);
    if(!cells.has(key))cells.set(key,[]);
    cells.get(key).push(lesson);
   }
  }
  const weekday=weekdays[(new Date(day+'T12:00:00').getDay()+6)%7];
  saveLabConsultPosition(content);
  content.innerHTML=`<section class="panel schedule-panel classroom-schedule">
   ${admin?adminSemesterFilterField('classroom-schedule'):''}
   <div class="schedule-toolbar schedule-toolbar-inline"><h2>Consulta de salas de aula</h2><p class="schedule-day-summary"><b>${weekday}, ${fmt(day)}</b></p><div class="classroom-toolbar-actions">${schedulePeriodButtons(labData,classroomPeriod)}<button type="button" class="secondary" id="classroom-refresh">Atualizar</button></div></div>
   ${scheduleFilterControls(visibleClasses,day,classroomFilters)}
   <div class="schedule-scroll" role="region" aria-label="Grade de horários das salas de aula" tabindex="0">
    <table class="lab-schedule-grid schedule-compact">
     <caption>Aulas em ${fmt(day)}</caption>
     <thead><tr><th scope="col" class="schedule-corner"><label for="classroom-date">${esc(scheduleDateLabel(day))}</label>
      <input id="classroom-date" type="date" min="${semester.start}" max="${semester.end}" value="${day}" required>
      <div class="schedule-date-nav">
       <button type="button" data-classroom-step="-1" aria-label="Dia anterior" ${day<=semester.start?'disabled':''}>‹</button>
       <button type="button" data-classroom-step="1" aria-label="Próximo dia" ${day>=semester.end?'disabled':''}>›</button>
      </div></th>${slots.map(scheduleColumnHeader).join('')}</tr></thead>
     <tbody>${rooms.map(room=>`<tr><th scope="row" class="schedule-lab"><b>${esc(courseRoomLabel(room))}</b></th>${slots.map(slot=>scheduleColumnCell(slot,slot.empty?'':classroomCell(cells.get(JSON.stringify([room,slot.id]))))).join('')}</tr>`).join('')}</tbody>
    </table>
   </div>${rooms.length?'':'<p class="schedule-empty">Nenhuma sala cadastrada para este semestre.</p>'}
  </section>`;
  bindAdminSemesterFilters();
  bindScheduleFilters(content,visibleClasses,classroomFilters);
  fitScheduleViewport(firstNight,slots.length,content);
  restoreLabConsultPosition(content,positionKey);
  const refresh=()=>preserveFilterPosition(classroomConsult);
  content.querySelectorAll('[data-schedule-period]').forEach(button=>button.onclick=()=>{if(classroomPeriod===button.dataset.schedulePeriod)return;classroomPeriod=button.dataset.schedulePeriod;void refresh()});
  content.querySelector('#classroom-refresh').onclick=refresh;
  content.querySelector('#classroom-date').onchange=event=>{
   if(!event.target.reportValidity())return;
   classroomDay=event.target.value;
   void refresh();
  };
  content.querySelectorAll('[data-classroom-step]').forEach(button=>button.onclick=()=>{
   const date=new Date(day+'T12:00:00Z');
   date.setUTCDate(date.getUTCDate()+Number(button.dataset.classroomStep));
   classroomDay=date.toISOString().slice(0,10);
   void refresh();
  });
 }catch(error){
  if(!current())return;
  saveLabConsultPosition(content);
  content.innerHTML=`<section class="panel"><p class="error" role="alert">${esc(error.message)}</p><button type="button" id="classroom-retry">Tentar novamente</button></section>`;
  content.querySelector('#classroom-retry').onclick=classroomConsult;
 }
}
