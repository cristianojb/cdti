async function vaultView(){
 if(!staff()||section!=='Usuários'||tab!=='Cofres de senhas')return;
 const content=document.querySelector('#content');content.innerHTML='<section class="panel"><p role="status">Carregando cofres de senhas…</p></section>';
 try{
  const result=await api('password-vault',{action:'list'});
  if(!content.isConnected||section!=='Usuários'||tab!=='Cofres de senhas')return;
  const rows=[...result.vaults].sort((a,b)=>compareOptionLabels(a.name,b.name));
  content.innerHTML=`<section class="panel"><div class="vault-heading"><h2>Cofres de senhas</h2><button type="button" id="create-vault">Criar novo cofre</button></div><p>Compartilhados entre técnicos e administrador. Cada abertura exige sua senha de acesso ao sistema.</p><div style="overflow:auto"><table class="table"><thead><tr><th>Nome do cofre</th><th>Programa</th><th>Site</th><th>Ações</th></tr></thead><tbody>${rows.map(row=>`<tr><td>${esc(row.name)}</td><td>${esc(row.program||'—')}</td><td>${esc(row.site||'—')}</td><td><div class="row-actions">${['view','edit','delete'].map(action=>`<button type="button" class="icon-button ${action==='delete'?'danger':''}" data-vault-action="${action}" data-vault-id="${row.id}" title="${actionLabels[action]}" aria-label="${actionLabels[action]}: ${esc(row.name)}"><svg viewBox="0 0 24 24" aria-hidden="true">${iconPaths[action]}</svg></button>`).join('')}</div></td></tr>`).join('')}</tbody></table></div>${rows.length?'':'<p>Nenhum cofre cadastrado.</p>'}</section>`;
  content.querySelector('#create-vault').onclick=()=>vaultDialog('create');
  content.querySelectorAll('[data-vault-action]').forEach(button=>button.onclick=()=>vaultDialog(button.dataset.vaultAction,rows.find(row=>row.id===+button.dataset.vaultId)));
 }catch(error){if(content.isConnected)content.innerHTML=`<section class="panel"><p class="error">${esc(error.message)}</p></section>`}
}
function vaultDialog(action,row={}){
 if(!staff())return;
 document.querySelector('#vault-dialog')?.remove();
 const dialog=document.createElement('dialog');dialog.id='vault-dialog';dialog.className='admin-dialog';
 let accessPassword='',opened=null;
 function shell(title,fields,submit){
  dialog.innerHTML=`<form><div class="modal-heading"><h2>${esc(title)}</h2><button type="button" class="icon-button" data-close aria-label="Fechar">×</button></div>${fields}<div data-vault-error role="alert"></div><div class="modal-actions"><button type="button" class="secondary" data-close>${submit?'Cancelar':'Fechar'}</button>${submit?`<button type="submit">${esc(submit)}</button>`:''}</div></form>`;
  dialog.querySelectorAll('[data-close]').forEach(button=>button.onclick=()=>dialog.close());
 }
 function showError(error){const field=dialog.querySelector('[data-vault-error]');if(field)field.textContent=error.message}
 function fields(data,readOnly=false){
  const copy=(field,label)=>`<button type="button" class="secondary" data-copy-vault="${field}" aria-label="Copiar ${label}" ${data[field]?'':'disabled'}>Copiar</button>`;
  return [['Nome do cofre','name',120,true],['Nome do programa (opcional)','program',240,false],['Site (opcional)','site',2048,false],['Usuário (opcional)','username',240,false]].map(([label,key,max,required])=>`<label>${label}<div class="vault-secret-line"><input name="${key}" value="${esc(data[key]||'')}" maxlength="${max}" ${required?'required':''} ${readOnly?'readonly':''} autocomplete="off">${readOnly&&key==='username'?copy('username','usuário'):''}</div></label>`).join('')+`<label>Senha<div class="vault-secret-line"><input type="password" name="password" maxlength="10000" required ${readOnly?'readonly':''} value="${esc(data.password||'')}" autocomplete="new-password"><div class="vault-password-actions"><button type="button" class="secondary" data-reveal-secret>Mostrar</button>${readOnly?copy('password','senha'):''}</div></div></label><label>Observações<textarea name="notes" rows="4" maxlength="10000" ${readOnly?'readonly':''}>${esc(data.notes||'')}</textarea></label>`;
 }
 function bindReveal(){dialog.querySelector('[data-reveal-secret]').onclick=event=>{const input=dialog.querySelector('[name=password]');input.type=input.type==='password'?'text':'password';event.target.textContent=input.type==='password'?'Mostrar':'Ocultar'}}
 function showEntry(data){
  opened=data;
  shell(action==='create'?'Criar novo cofre':action==='edit'?'Editar cofre':'Cofre: '+row.name,fields(data,action==='view'),action==='view'?null:action==='create'?'Criar cofre':'Salvar alterações');
  bindReveal();
  dialog.querySelectorAll('[data-copy-vault]').forEach(button=>button.onclick=async()=>{
   try{
    await copyVaultValue(dialog.querySelector(`[name="${button.dataset.copyVault}"]`).value,dialog);
    if(dialog.isConnected)notify(button.dataset.copyVault==='password'?'Senha copiada.':'Usuário copiado.');
   }catch{if(dialog.isConnected)showError(Error('Não foi possível copiar. Selecione o campo e use Ctrl+C.'))}
  });
  dialog.querySelector('form').onsubmit=async event=>{
   event.preventDefault();if(action==='view')return;
   if(action==='edit'&&!window.confirm('Você deseja realmente salvar as alterações deste cofre?'))return;
   const button=event.submitter;button.disabled=true;
   try{await api('password-vault',{...Object.fromEntries(new FormData(event.target)),action,id:row.id,current_password:accessPassword,confirmed:action==='edit'});dialog.close();await vaultView();notify(action==='create'?'Cofre criado.':'Cofre atualizado.');}
   catch(error){showError(error);button.disabled=false}
  };
 }
 if(action==='create')showEntry({});
 else{
  shell(action==='delete'?'Excluir cofre: '+row.name:'Abrir cofre: '+row.name,`<p>Informe sua senha de acesso ao sistema para ${action==='delete'?'excluir':'abrir'} este cofre.</p><label>Sua senha de acesso<input name="current_password" type="password" required autocomplete="current-password" maxlength="1024"></label>`,action==='delete'?'Confirmar exclusão':'Abrir cofre');
  dialog.querySelector('form').onsubmit=async event=>{
   event.preventDefault();const button=event.submitter;button.disabled=true;
   accessPassword=event.target.elements.current_password.value;
   try{
    if(action==='delete'){
     if(!window.confirm('Você deseja realmente excluir este cofre?')){accessPassword='';button.disabled=false;return}
     await api('password-vault',{action:'delete',id:row.id,current_password:accessPassword,confirmed:true});dialog.close();await vaultView();notify('Cofre excluído.');
    }else{
     const data=await api('password-vault',{action:'view',id:row.id,current_password:accessPassword});
     if(!dialog.open){accessPassword='';return}
     showEntry(data);if(action==='view')accessPassword='';
    }
   }catch(error){accessPassword='';if(dialog.isConnected){event.target.elements.current_password.value='';showError(error);button.disabled=false}}
  };
 }
 dialog.onclose=()=>{accessPassword='';opened=null;dialog.replaceChildren();dialog.remove()};
 document.body.append(dialog);dialog.showModal();
}

async function copyVaultValue(value,dialog){
 if(navigator.clipboard?.writeText){try{await navigator.clipboard.writeText(value);return}catch{}}
 // HTTP na rede local pode não disponibilizar a API moderna de clipboard.
 const previous=document.activeElement,temporary=document.createElement('textarea');
 temporary.value=value;temporary.readOnly=true;temporary.className='vault-copy-buffer';
 dialog.append(temporary);
 try{temporary.focus();temporary.select();if(!document.execCommand('copy'))throw Error('Clipboard indisponível.')}
 finally{temporary.value='';temporary.remove();previous?.focus({preventScroll:true})}
}
