"""Cofres compartilhados da equipe, com reautenticação em cada acesso."""
from pathlib import Path
import os,time
from cryptography.fernet import Fernet,InvalidToken

_failures={}

def ensure_vault(c):
 c.execute('CREATE TABLE IF NOT EXISTS password_vault(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,program TEXT NOT NULL DEFAULT \'\',site TEXT NOT NULL DEFAULT \'\',username TEXT NOT NULL DEFAULT \'\',secret TEXT NOT NULL,created_by INTEGER,updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
 if 'notes' not in {row[1] for row in c.execute('PRAGMA table_info(password_vault)')}:c.execute("ALTER TABLE password_vault ADD COLUMN notes TEXT NOT NULL DEFAULT ''")

def key_path(store):return Path(str(store.path)+'.vault-key')

def write_key(store,key):
 Fernet(key)
 target=key_path(store);temporary=target.with_name(target.name+'.tmp')
 with open(temporary,'wb') as f:f.write(key)
 os.chmod(temporary,0o600);os.replace(temporary,target)

def vault_key(store,create=False):
 path=key_path(store)
 if path.exists():return path.read_bytes()
 if not create:raise ValueError('A chave dos cofres não está disponível. Restaure um backup completo.')
 key=Fernet.generate_key();write_key(store,key);return key

def export_vault_key(store,c):
 if c.execute('SELECT count(*) FROM password_vault').fetchone()[0]:
  key=vault_key(store)
  for secret,notes in c.execute('SELECT secret,notes FROM password_vault'):
   Fernet(key).decrypt(secret.encode())
   if notes:Fernet(key).decrypt(notes.encode())
  c.execute('CREATE TABLE password_vault_backup_key(key TEXT NOT NULL)')
  c.execute('INSERT INTO password_vault_backup_key VALUES(?)',(key.decode(),));c.commit()

def read_backup_key(c):
 ensure_vault(c)
 has_key=c.execute("SELECT 1 FROM sqlite_master WHERE name='password_vault_backup_key' AND type='table'").fetchone()
 rows=c.execute('SELECT key FROM password_vault_backup_key').fetchall() if has_key else []
 key=None
 if c.execute('SELECT count(*) FROM password_vault').fetchone()[0]:
  if len(rows)!=1:raise ValueError('Backup sem a chave de recuperação dos cofres.')
  try:
   key=rows[0][0].encode();cipher=Fernet(key)
   for secret,notes in c.execute('SELECT secret,notes FROM password_vault'):
    cipher.decrypt(secret.encode())
    if notes:cipher.decrypt(notes.encode())
  except (ValueError,TypeError,InvalidToken,AttributeError):raise ValueError('Não foi possível validar as senhas dos cofres no backup.') from None
 if has_key:
  c.execute('PRAGMA secure_delete=ON')
  c.execute('DROP TABLE password_vault_backup_key')
 c.commit();return key

def authenticate(store,c,uid,password):
 from app import matches
 now=time.monotonic();identity=(str(store.path),uid)
 attempts=[moment for moment in _failures.get(identity,[]) if now-moment<300]
 if len(attempts)>=5:raise ValueError('Muitas tentativas incorretas. Aguarde cinco minutos e tente novamente.')
 hashed=c.execute('SELECT hash FROM users WHERE id=?',(uid,)).fetchone()[0]
 if not isinstance(password,str) or not password or len(password)>1024 or not matches(password,hashed):
  _failures[identity]=attempts+[now];raise ValueError('Senha do usuário incorreta.')
 _failures.pop(identity,None)

def manage_vault(store,uid,p):
 if store.user(uid)['role'] not in ('admin','tecnico'):raise PermissionError('Somente técnicos e administrador podem acessar os cofres de senhas.')
 action=p.get('action')
 if action not in ('list','create','view','edit','delete'):raise ValueError('Ação inválida.')
 with store.db() as c:
  if action=='list':return {'vaults':[dict(row) for row in c.execute('SELECT id,name,program,site,username,updated_at FROM password_vault ORDER BY name COLLATE NOCASE,id')]}
  if action!='create':
   authenticate(store,c,uid,p.get('current_password'))
   row=c.execute('SELECT * FROM password_vault WHERE id=?',(p.get('id'),)).fetchone()
   if not row:raise ValueError('Cofre não encontrado.')
   if action=='view':
    try:
     cipher=Fernet(vault_key(store));secret=cipher.decrypt(row['secret'].encode()).decode()
     notes=cipher.decrypt(row['notes'].encode()).decode() if row['notes'] else ''
    except InvalidToken:raise ValueError('Não foi possível abrir o cofre. Verifique o backup e a chave.') from None
    return {**{k:row[k] for k in ('id','name','program','site','username')},'password':secret,'notes':notes}
   if p.get('confirmed') is not True:raise ValueError('Confirme a alteração do cofre.')
   if action=='delete':c.execute('DELETE FROM password_vault WHERE id=?',(row['id'],));return {'ok':True}
  values={}
  for field,limit in [('name',120),('program',240),('site',2048),('username',240)]:
   value=p.get(field,'')
   if not isinstance(value,str) or len(value)>limit:raise ValueError('Verifique o tamanho dos campos do cofre.')
   values[field]=value.strip()
  notes=p.get('notes','')
  if not isinstance(notes,str) or len(notes)>10000:raise ValueError('As observações devem ter até 10000 caracteres.')
  secret=p.get('password')
  if not values['name'] or not isinstance(secret,str) or not secret or len(secret)>10000:raise ValueError('Preencha o nome do cofre e a senha.')
  if action=='create':
   if not key_path(store).exists() and c.execute('SELECT count(*) FROM password_vault').fetchone()[0]:raise ValueError('A chave dos cofres não está disponível. Restaure um backup completo.')
  token=Fernet(vault_key(store,create=action=='create')).encrypt(secret.encode()).decode()
  encrypted_notes=Fernet(vault_key(store)).encrypt(notes.encode()).decode() if notes else ''
  args=(*values.values(),token,encrypted_notes)
  if action=='create':rid=c.execute('INSERT INTO password_vault(name,program,site,username,secret,notes,created_by) VALUES(?,?,?,?,?,?,?)',(*args,uid)).lastrowid
  else:rid=row['id'];c.execute('UPDATE password_vault SET name=?,program=?,site=?,username=?,secret=?,notes=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(*args,rid))
  return {'ok':True,'id':rid}
