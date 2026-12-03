// CSV de disciplinas e usuários: conferir antes de criar e não aceitar prévias antigas.
function incompleteRecordLabel(row){
 return row.is_incomplete?`<span class="space-incomplete">${esc(row.name)} <small>(Falta preencher: ${esc((row.missing_fields||[]).join(', '))})</small></span>`:esc(row.name);
}
function alertIncompleteRecord(row){
 if(!row?.is_incomplete)return false;
 window.alert('Cadastro incompleto. Complete '+(row.missing_fields||[]).join(', ')+' antes de utilizar este registro. Procure o administrador ou técnico.');return true;
}
function createAcademicBatchDialog(entity,courseId){
 if(!staff()||(entity==='subjects'&&state.user.role!=='admin'))return;
 document.querySelector('#batch-academic-dialog')?.remove();
 const isUser=entity==='users',course=state.courses.find(row=>row.id===courseId);
 if(!isUser&&!course)return;
 const semesterId=state.semester.semester_id;
 const headers=isUser?['Nome','Login','Abreviação']:['Nome','Abreviação','Semestre/Ano','Período'];
 const missing=isUser?'tipo de usuário e senha':'professor e dias/tempos de aula';
 const title=isUser?'Criar usuários em lote':'Criar disciplinas em lote';
 const dialog=document.createElement('dialog');dialog.id='batch-academic-dialog';dialog.className='admin-dialog';
 let checked=null,sequence=0;
 dialog.innerHTML=`<form><div class="modal-heading"><h2>${title}</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div>${isUser?'':`<p>Curso: <b>${esc(course.name)}</b></p>`}<p>Preencha ${headers.map(esc).join(', ')} no modelo CSV. Até 500 registros e 1 MB. O semestre vigente será ${esc(state.semester.name)}.</p><button type="button" class="secondary" data-template>Baixar modelo CSV</button><label>Arquivo CSV<input type="file" accept=".csv,text/csv" data-file required></label><p class="space-incomplete">Os registros ficarão em vermelho e bloqueados para uso até completar ${missing}.${isUser?' Somente professores e funcionários podem ser cadastrados em lote.':''}</p><div data-error role="alert"></div><div class="batch-csv-preview" data-preview hidden></div><div class="modal-actions"><button type="button" class="secondary" data-close>Cancelar</button><button type="submit" data-validate>Conferir arquivo</button><button type="button" data-create hidden>Criar em lote</button></div></form>`;
 const form=dialog.querySelector('form'),input=dialog.querySelector('[data-file]'),preview=dialog.querySelector('[data-preview]'),errorBox=dialog.querySelector('[data-error]'),create=dialog.querySelector('[data-create]'),validate=dialog.querySelector('[data-validate]');
 function reset(){sequence++;checked=null;preview.replaceChildren();preview.hidden=true;create.hidden=true;errorBox.textContent='';validate.disabled=false}
 input.onchange=reset;
 dialog.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>dialog.close());
 dialog.onclose=()=>{sequence++;checked=null;dialog.remove()};
 dialog.querySelector('[data-template]').onclick=()=>{
  const url=URL.createObjectURL(new Blob(['\ufeff'+headers.join(';')+'\r\n'],{type:'text/csv;charset=utf-8'}));
  const anchor=document.createElement('a');anchor.href=url;anchor.download=isUser?'modelo_usuarios.csv':'modelo_disciplinas.csv';dialog.append(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
 };
 form.onsubmit=async event=>{
  event.preventDefault();reset();const version=sequence;validate.disabled=true;
  try{
   const file=input.files[0];if(!file||!file.name.toLowerCase().endsWith('.csv'))throw Error('Selecione um arquivo CSV.');
   if(file.size>1024*1024)throw Error('O arquivo deve ter até 1 MB.');
   const bytes=await file.arrayBuffer();let csv;
   try{csv=new TextDecoder('utf-8',{fatal:true}).decode(bytes)}catch{csv=new TextDecoder('windows-1252').decode(bytes)}
   const payload={entity,action:'preview',csv,semester_id:semesterId,...(!isUser?{course:courseId}:{})};
   const result=await api('academic-csv',payload);
   if(!dialog.isConnected||version!==sequence||input.files[0]!==file)return;
   checked=payload;
   preview.innerHTML=`<p>${result.rows.length} cadastro(s) para criar:</p><table class="table"><thead><tr>${headers.map(label=>`<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${result.rows.map(row=>`<tr><td class="space-incomplete">${esc(row.name)} <small>(Falta preencher: ${missing})</small></td>${(isUser?[row.login,row.abbreviation]:[row.abbreviation,row.semester,row.period]).map(value=>`<td>${esc(value)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
   preview.hidden=false;create.hidden=false;
  }catch(error){if(dialog.isConnected&&version===sequence)errorBox.textContent=error.message}
  finally{if(version===sequence)validate.disabled=false}
 };
 create.onclick=async()=>{
  if(!checked)return;create.disabled=true;validate.disabled=true;input.disabled=true;errorBox.textContent='';
  try{
   const result=await api('academic-csv',{...checked,action:'create'});dialog.close();state=await api('state');
   if(isUser)tab='Usuários';else{section='Cursos';tab='Disciplinas'}
   render();notify(`${result.created} cadastro(s) criado(s). Complete ${missing} pelo lápis antes de utilizar.`);
  }catch(error){if(dialog.isConnected){errorBox.textContent=error.message;create.disabled=false;validate.disabled=false;input.disabled=false}}
 };
 document.body.append(dialog);dialog.showModal();
}
