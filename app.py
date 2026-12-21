import json, sqlite3, hashlib, secrets, re, os, threading, base64
from contextlib import contextmanager
from pathlib import Path
from datetime import date, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs

ROOT=Path(__file__).parent
from slot_normalization import OFFICIAL_SLOTS,normalize_slots
from semester_identifiers import ensure_identifiers,decorate,display_id
from subject_reservation_ops import SubjectReservationConflict
from lab_types import apply_lab_colors,ensure_lab_types
from lab_order import ensure_lab_order,ordered_labs
from request_notes import ensure_request_notes,request_notes
from tab_sessions import issue_session,authenticated_session,revoke_user_sessions,valid_tab_id
from course_rooms import ensure_course_rooms
from space_registry import ensure_space_registry
from semester_timetable import ensure_timetables,timetable_catalog
from reservation_locations import request_base_lab_on_date,request_labs_on_date,request_lab_is_exception,request_lab_on_date,exception_entries_for_labs
SLOTS=OFFICIAL_SLOTS

class ReservationConflict(ValueError):
    def __init__(self,conflicts,can_create_exception,can_adjust_weekly=False,*,blocking=False):
        super().__init__('Já existe reserva nesse horário. A tentativa foi cancelada e as reservas permaneceram inalteradas.' if blocking else 'Há dias em que este laboratório entra em conflito com outra reserva.')
        self.conflicts=conflicts
        self.can_create_exception=can_create_exception
        self.can_adjust_weekly=can_adjust_weekly
        self.blocking=blocking
def password(p):
    if len(p)<6 or not re.search('[a-zA-Z]',p) or not re.search('[0-9]',p): raise ValueError('Senha: mínimo de 6 caracteres, uma letra e um número.')
    salt=secrets.token_hex(16)
    return salt+':'+hashlib.scrypt(p.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
def matches(p,h):
    salt,expected=h.split(':')
    return secrets.compare_digest(hashlib.scrypt(p.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex(),expected)

def request_slots_on_date(row,day):
    details=row['schedule_details'] if 'schedule_details' in row.keys() else None
    details=json.loads(details) if isinstance(details,str) else details
    if details:return sorted({slot for schedule in details if day in schedule['dates'] for slot in schedule['slots']})
    return json.loads(row['slots']) if isinstance(row['slots'],str) else row['slots']


def reschedule_approved_request(row, details, changes, start, end, slot_count):
    original_dates = json.loads(row['dates'])
    if not details:
        by_weekday = {}
        for day in original_dates:
            by_weekday.setdefault(date.fromisoformat(day).weekday(), []).append(day)
        details = [{'weekday': weekday, 'dates': dates, 'lab': row['lab']} for weekday, dates in by_weekday.items()]
    if not isinstance(changes, list) or len(changes) != len(details):
        raise ValueError('Informe os dias e horários da reserva.')
    result = {}
    seen_dates = set()
    for previous, change in zip(details, changes):
        if not isinstance(change, dict):
            raise ValueError('Horários da reserva inválidos.')
        slots = change.get('slots')
        if not isinstance(slots, list) or not slots or any(type(slot) is not int or not 1 <= slot <= slot_count for slot in slots):
            raise ValueError('Selecione pelo menos um horário válido para cada dia.')
        slots = sorted(set(slots))
        if row['kind'] == 'semanal':
            weekday = change.get('weekday')
            if type(weekday) is not int or not 0 <= weekday <= 6 or weekday in result:
                raise ValueError('Selecione dias da semana distintos.')
            dates = previous['dates'] if weekday == previous['weekday'] else [
                day.isoformat() for i in range((end-start).days+1)
                if (day := start+timedelta(days=i)).weekday() == weekday
            ]
        else:
            dates = change.get('dates')
            if not isinstance(dates, list) or len(dates) != len(previous['dates']):
                raise ValueError('Informe uma data para cada ocorrência.')
        if not dates:
            raise ValueError('O dia escolhido não tem ocorrências no semestre.')
        for value in dates:
            day = date.fromisoformat(value)
            if value != day.isoformat() or not start <= day <= end or value in seen_dates:
                raise ValueError('Use datas distintas e dentro do semestre.')
            seen_dates.add(value)
            group = result.setdefault(day.weekday(), {'weekday': day.weekday(), 'slots': slots, 'dates': [], 'lab': previous.get('lab', row['lab'])})
            if group['slots'] != slots or group['lab'] != previous.get('lab', row['lab']):
                raise ValueError('Datas no mesmo dia da semana precisam usar os mesmos horários e laboratório.')
            group['dates'].append(value)
    for group in result.values():
        group['dates'].sort()
    return sorted(result.values(), key=lambda group: group['weekday'])

class Store:
    def __init__(self,path):
        self.path=path
        self._lock=threading.RLock()
        with self.db() as c:
            c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT,login TEXT UNIQUE,role TEXT,hash TEXT);
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY,start TEXT,end TEXT);
            CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY AUTOINCREMENT,owner INTEGER,kind TEXT,title TEXT,subject INTEGER,dates TEXT,slots TEXT,status TEXT DEFAULT 'Pendente',lab INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY,name TEXT,coordinator TEXT);
            CREATE TABLE IF NOT EXISTS subjects(id INTEGER PRIMARY KEY,name TEXT,course INTEGER,professor INTEGER,weekday INTEGER,slots TEXT);
            CREATE TABLE IF NOT EXISTS labs(id INTEGER PRIMARY KEY,name TEXT,capacity INTEGER);
            CREATE TABLE IF NOT EXISTS official_slots(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT UNIQUE);''')
            if 'schedules' not in [r['name'] for r in c.execute('PRAGMA table_info(subjects)')]:c.execute('ALTER TABLE subjects ADD COLUMN schedules TEXT')
            from subject_metadata import ensure_subject_metadata
            ensure_subject_metadata(c)
            from course_metadata import ensure_course_metadata
            ensure_course_metadata(c)
            from user_metadata import ensure_user_metadata
            ensure_user_metadata(c)
            from batch_completion import ensure_batch_metadata
            ensure_batch_metadata(c)
            if 'must_change_password' not in {r['name'] for r in c.execute('PRAGMA table_info(users)')}:c.execute('ALTER TABLE users ADD COLUMN must_change_password INTEGER NOT NULL DEFAULT 0')
            if 'timetable' not in {row['name'] for row in c.execute('PRAGMA table_info(semesters)')}:
                normalize_slots(c)
            if 'category' not in [r['name'] for r in c.execute('PRAGMA table_info(labs)')]:c.execute('ALTER TABLE labs ADD COLUMN category TEXT')
            ensure_lab_types(c)
            request_columns={r['name'] for r in c.execute('PRAGMA table_info(requests)')}
            for field,kind in [('cancellation_status','TEXT'),('cancellation_requested_at','TEXT'),('cancellation_decided_at','TEXT'),('cancellation_decided_by','INTEGER'),('schedule_details','TEXT'),('lab_exceptions','TEXT'),('requested_by','INTEGER'),('request_origin',"TEXT DEFAULT 'R'"),('requester_name','TEXT'),('extra_classes','INTEGER NOT NULL DEFAULT 0')]:
                if field not in request_columns:c.execute('ALTER TABLE requests ADD COLUMN '+field+' '+kind)
            c.execute("UPDATE requests SET requested_by=owner,requester_name=(SELECT name FROM users WHERE users.id=requests.owner) WHERE requested_by IS NULL AND request_origin='R' AND owner IS NOT NULL")
            from semester_ops import ensure_semesters
            ensure_semesters(c)
            from semester_membership import ensure_memberships
            ensure_memberships(c)
            ensure_course_rooms(c)
            from semester_clone import ensure_profiles
            ensure_profiles(c)
            from semester_activity import ensure_activity
            ensure_activity(c)
            ensure_lab_order(c)
            ensure_identifiers(c)
            ensure_timetables(c)
            ensure_space_registry(c)
            from password_vault import ensure_vault
            ensure_vault(c)
            from coordinator_roles import ensure_coordination
            ensure_coordination(c)
            ensure_request_notes(c)
    @contextmanager
    def db(self):
        with self._lock:
            c=sqlite3.connect(self.path); c.row_factory=sqlite3.Row
            try:
                with c: yield c
            finally: c.close()
    def setup(self,p,timetable=None,semester=None):
        h=password(p)
        from semester_timetable import validate_timetable
        timetable=validate_timetable(timetable)
        try:
            year=int(str(semester['year']));term=int(str(semester['semester']))
            start=date.fromisoformat(semester['start']);end=date.fromisoformat(semester['end'])
        except (KeyError,TypeError,ValueError):raise ValueError('Informe o ano, o semestre e as datas do primeiro semestre.')
        if not 1900<=year<=9999 or term not in (1,2) or start>end or (end-start).days>366:raise ValueError('Informe um semestre válido e datas em um intervalo máximo de um ano.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT count(*) FROM users').fetchone()[0]: raise ValueError('Instalação já concluída.')
            admin_id=c.execute("INSERT INTO users(name,login,role,hash,base_role,abbreviation) VALUES('Administrador','admin','admin',?,'admin','ADM')",(h,)).lastrowid
            c.execute('INSERT INTO settings(id,start,end) VALUES(1,?,?)',(start.isoformat(),end.isoformat()))
            semester_id=c.execute('INSERT INTO semesters(name,year,semester,start,end) VALUES(?,?,?,?,?)',(f'{year}S{term}',year,term,start.isoformat(),end.isoformat())).lastrowid
            c.execute('INSERT INTO semester_selection(id,semester_id) VALUES(1,?)',(semester_id,))
            from user_metadata import ensure_user_metadata
            ensure_user_metadata(c)
            ensure_course_rooms(c)
            from semester_ops import ensure_semesters
            ensure_semesters(c)
            from semester_membership import ensure_memberships
            ensure_memberships(c)
            ensure_timetables(c)
            ensure_space_registry(c)
            from coordinator_roles import ensure_coordination
            ensure_coordination(c)
            from semester_timetable import change_timetable
            change_timetable(c,semester_id,timetable,True,admin_id)
    def user(self,uid):
        with self.db() as c:
            u=c.execute('SELECT id,name,login,role,base_role,abbreviation,must_change_password,active,semester_id,batch_pending FROM users WHERE id=?',(uid,)).fetchone()
            if not u: raise PermissionError('Sessão inválida.')
            from batch_completion import require_complete
            require_complete('users',u,PermissionError)
            active=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
            if u['role'] not in ['admin','tecnico'] and (not active or not u['active'] or u['semester_id']!=active['semester_id']):raise PermissionError('Usuário inativo no semestre em exercício. Entre com uma conta vinculada ao semestre atual.')
            result=decorate(c,'users',u)
            if u['role'] not in ['admin','tecnico']:result.pop('semester_id',None)
            return result
    def login(self,login,p):
        if not isinstance(login,str):raise ValueError('Usuário inválido.')
        login=login.strip().lower()
        with self.db() as c: u=c.execute('SELECT * FROM users WHERE login=?',(login,)).fetchone()
        if u:
            from batch_completion import require_complete
            require_complete('users',u)
        if not u or not matches(p,u['hash']): raise ValueError('Usuário ou senha inválidos.')
        return self.user(u['id'])
    def change_password(self,uid,p):
        if p.get('confirmed') is not True:raise ValueError('Confirme que deseja alterar a senha.')
        current=p.get('current_password');new=p.get('new_password')
        if not isinstance(current,str) or not isinstance(new,str):raise ValueError('Preencha a senha atual e a nova senha.')
        if new!=p.get('confirmation'):raise ValueError('As novas senhas não coincidem.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT hash,must_change_password FROM users WHERE id=?',(uid,)).fetchone()
            if not row:raise PermissionError('Sessão inválida.')
            if not matches(current,row['hash']):raise ValueError('Senha atual incorreta.')
            if row['must_change_password'] and new==current:raise ValueError('Escolha uma senha diferente da temporária.')
            c.execute('UPDATE users SET hash=?,must_change_password=0 WHERE id=?',(password(new),uid))
    def change_profile(self,uid,p):
        if self.user(uid)['role']=='admin':raise PermissionError('O administrador não pode alterar a abreviação ou o nome de usuário.')
        if p.get('confirmed') is not True:raise ValueError('Confirme a alteração do perfil.')
        field=p.get('field');value=p.get('value')
        if field not in ['login','abbreviation']:raise ValueError('Campo de perfil inválido.')
        limit=60 if field=='login' else 120
        if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:raise ValueError('Preencha o campo com até '+str(limit)+' caracteres.')
        value=value.strip().lower() if field=='login' else value.strip()
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT id FROM users WHERE id=?',(uid,)).fetchone():raise PermissionError('Sessão inválida.')
            if field=='login' and c.execute('SELECT id FROM users WHERE login=? AND id<>?',(value,uid)).fetchone():raise ValueError('Este usuário/login já está em uso.')
            c.execute('UPDATE users SET '+field+'=? WHERE id=?',(value,uid))
        return self.user(uid)
    def catalog(self,uid=None,include_inactive=False,semester_id=None):
        if include_inactive:raise ValueError('Selecione um único semestre; a visualização de todos os semestres não é permitida.')
        if semester_id is not None and (uid is None or self.user(uid)['role']!='admin'):raise PermissionError('Apenas o administrador pode selecionar outro semestre nas listas.')
        with self.db() as c:
            from semester_ops import ensure_semesters
            ensure_semesters(c)
            from semester_membership import ensure_memberships
            ensure_memberships(c)
            selected=semester_id if semester_id is not None else c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
            if not c.execute('SELECT id FROM semesters WHERE id=?',(selected,)).fetchone():raise ValueError('Semestre não encontrado.')
            data={**{k:[decorate(c,k,r) for r in c.execute('SELECT * FROM '+k+' WHERE semester_id=?',(selected,))] for k in ['courses','subjects','labs']},'view_semester_id':selected,'semester':dict(c.execute('SELECT * FROM settings').fetchone()),'slots':[r['name'] for r in c.execute('SELECT name FROM official_slots ORDER BY id')]}
            active=c.execute('SELECT semesters.* FROM semesters JOIN semester_selection ON semesters.id=semester_selection.semester_id WHERE semester_selection.id=1').fetchone()
            data['labs']=apply_lab_colors(c,ordered_labs(data['labs']))
            data['lab_types']=[dict(row) for row in c.execute('SELECT id,name,color,is_classroom FROM lab_types')]
            data['spaces']=data['labs']
            from batch_completion import completion_metadata
            data['subjects']=[completion_metadata('subjects',row) for row in data['subjects']]
            data['labs']=[space for space in data['spaces'] if not space['is_classroom']]
            data.update(timetable_catalog(c,selected))
            if active:data['semester'].update({'semester_id':active['id'],'name':active['name'],'year':active['year'],'semester':active['semester']})
            if uid is not None:
                user=self.user(uid)
                if user['role'] in ['admin','tecnico']:
                    data['semesters']=[dict(r) for r in c.execute('SELECT * FROM semesters ORDER BY year DESC,semester DESC,id DESC')]
                for entity in ['courses','subjects']:
                    for record in data[entity]:
                        record.pop('semesters',None)
                        if user['role'] not in ['admin','tecnico']:record.pop('semester_id',None)
                if user['role'] in ['professor','coordenador']:
                    coordinated={course['id'] for course in data['courses'] if user['role']=='coordenador' and course['coordinator_id']==user['id']}
                    data['subjects']=[subject for subject in data['subjects'] if subject['professor']==uid or subject['course'] in coordinated]
                    course_ids={subject['course'] for subject in data['subjects']} | coordinated
                    data['courses']=[course for course in data['courses'] if course['id'] in course_ids]
            return data
    def lab_schedule(self,day,semester_id=None):
        try: selected=date.fromisoformat(day)
        except (ValueError,TypeError):raise ValueError('Selecione uma data válida.')
        with self.db() as c:
            semester=c.execute('SELECT * FROM semesters WHERE id=?',(semester_id,)).fetchone() if semester_id is not None else c.execute('SELECT semesters.* FROM semesters JOIN semester_selection ON semester_selection.semester_id=semesters.id WHERE semester_selection.id=1').fetchone()
            if not semester or not semester['start']<=selected.isoformat()<=semester['end']:raise ValueError('Escolha uma data dentro do semestre.')
            rows=c.execute("SELECT requests.id,requests.owner,requests.request_origin,requests.kind,requests.title,requests.lab,requests.slots,requests.dates,requests.schedule_details,requests.lab_exceptions,COALESCE(CASE WHEN requests.semester_id<>(SELECT semester_id FROM semester_selection WHERE id=1) THEN profile.name END,users.name,'Professor indefinido') AS professor,COALESCE(CASE WHEN requests.semester_id<>(SELECT semester_id FROM semester_selection WHERE id=1) THEN profile.abbreviation END,users.abbreviation) AS professor_abbreviation,courses.id AS course_id,courses.name AS course,subjects.abbreviation AS abbreviation,courses.abbreviation AS course_abbreviation,subjects.semester AS subject_semester FROM requests LEFT JOIN semester_user_profiles profile ON profile.semester_id=requests.semester_id AND profile.user_id=requests.owner LEFT JOIN users ON users.id=requests.owner LEFT JOIN subjects ON subjects.id=requests.subject LEFT JOIN courses ON courses.id=subjects.course WHERE requests.status='Aprovada' AND requests.semester_id=? ORDER BY requests.id",(semester['id'],)).fetchall()
            reservations=[{key:row[key] for key in ['id','owner','request_origin','kind','title','lab','professor','professor_abbreviation','course_id','course','abbreviation','course_abbreviation','subject_semester']}|{'slots':request_slots_on_date(row,selected.isoformat()),'lab':lab,'is_exception':request_lab_is_exception(row,selected.isoformat(),lab)} for row in rows if selected.isoformat() in json.loads(row['dates']) for lab in request_labs_on_date(row,selected.isoformat())]
            future_special={}
            for row in rows:
                exception_dates={item['date'] for item in json.loads(row['lab_exceptions'] or '[]')}
                for future_day in json.loads(row['dates']):
                    if not selected.isoformat()<future_day<=semester['end'] or (row['kind'] not in ['avulsa','pontual'] and future_day not in exception_dates):continue
                    for lab in request_labs_on_date(row,future_day):
                        if row['kind'] not in ['avulsa','pontual'] and not request_lab_is_exception(row,future_day,lab):continue
                        for slot in request_slots_on_date(row,future_day):
                            key=(lab,slot)
                            if key not in future_special or future_day<future_special[key]['date']:
                                future_special[key]={'lab':lab,'slot':slot,'date':future_day}
            for reservation in reservations:reservation['display_id']=display_id(c,'requests',reservation['id'],semester['id'])
            labs=apply_lab_colors(c,ordered_labs(decorate(c,'labs',row) for row in c.execute('SELECT * FROM labs WHERE semester_id=? AND is_classroom=0',(semester['id'],))))
            labs=[lab for lab in labs if not lab['is_incomplete']]
            visible_labs={lab['id'] for lab in labs}
            reservations=[reservation for reservation in reservations if reservation['lab'] in visible_labs]
            future_special={key:item for key,item in future_special.items() if item['lab'] in visible_labs}
            timetable=timetable_catalog(c,semester['id'])
        return {'date':selected.isoformat(),'reservations':reservations,'future_special_slots':list(future_special.values()),'labs':labs,**timetable}
    def requests(self,uid,semester_id=None,include_inactive=False,*,coordinated=False):
        u=self.user(uid)
        if include_inactive:raise ValueError('Selecione um único semestre; a visualização de todos os semestres não é permitida.')
        if coordinated and u['role']!='coordenador':raise PermissionError('Somente coordenadores podem consultar os pedidos dos cursos que coordenam.')
        if u['role']=='funcionario':return []
        with self.db() as c:
            current=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
            if semester_id is None:semester_id=current
            if coordinated and semester_id!=current:raise PermissionError('A coordenação consulta somente o semestre em exercício.')
            scope=' AND courses.coordinator_id=?' if coordinated else ' AND (owner=? OR (requests.kind=\'avulsa\' AND requested_by=?))' if u['role']=='coordenador' else ' AND (owner=? OR requested_by=?)' if u['role']=='professor' else ''
            parameters=(semester_id,uid) if coordinated else (semester_id,uid,uid) if u['role'] in ('professor','coordenador') else (semester_id,)
            rows=c.execute("SELECT requests.*,COALESCE(CASE WHEN requests.semester_id<>(SELECT semester_id FROM semester_selection WHERE id=1) THEN profile.name END,users.name,'Professor indefinido') AS professor,COALESCE(CASE WHEN requests.semester_id<>(SELECT semester_id FROM semester_selection WHERE id=1) THEN profile.abbreviation END,users.abbreviation) AS professor_abbreviation,COALESCE(requester.name,requests.requester_name) AS requested_by_name,courses.id AS course_id,courses.name AS course,courses.abbreviation AS course_abbreviation,subjects.semester AS subject_semester,semesters.name AS semester_name FROM requests LEFT JOIN semester_user_profiles profile ON profile.semester_id=requests.semester_id AND profile.user_id=requests.owner LEFT JOIN semesters ON semesters.id=requests.semester_id LEFT JOIN users ON users.id=owner LEFT JOIN users requester ON requester.id=requests.requested_by LEFT JOIN subjects ON subjects.id=requests.subject LEFT JOIN courses ON courses.id=subjects.course"+' WHERE requests.semester_id=?'+scope+' ORDER BY requests.id DESC', parameters).fetchall()
            slot_names=timetable_catalog(c,semester_id)['slots']
            return [{**decorate(c,'requests',r),'slot_names':json.loads(r['slot_snapshot']) if r['slot_snapshot'] else slot_names,'dates':json.loads(r['dates']),'slots':json.loads(r['slots']),'schedule_details':json.loads(r['schedule_details']) if r['schedule_details'] else [],'lab_exceptions':json.loads(r['lab_exceptions']) if r['lab_exceptions'] else []} for r in rows]
    def prepare_request(self,uid,p,*,staff_edit=False):
        user=self.user(uid)
        if user['role']=='funcionario':raise PermissionError('Funcionários não podem solicitar reservas.')
        cat=self.catalog(); kind=p.get('kind'); subject=None
        if kind not in ['semanal','pontual','avulsa']: raise ValueError('Selecione um tipo de pedido.')
        slots=sorted(set(p.get('slots',[])))
        if not slots or any(type(s)!=int or s<1 or s>len(cat['slots']) for s in slots): raise ValueError('Selecione tempos oficiais válidos.')
        title=str(p.get('title','')).strip()
        if kind!='avulsa':
            subject=next((s for s in cat['subjects'] if s['id']==p.get('subject')),None)
            if subject:
                from batch_completion import require_complete
                require_complete('subjects',subject)
                if subject.get('professor'):
                    with self.db() as c:
                        from batch_completion import require_complete_user
                        require_complete_user(c,subject['professor'])
            if subject and subject['schedule_status']!='Ativa':raise ValueError('A disciplina está cancelada ou com horários pendentes. Corrija seus tempos antes de reservar.')
            if subject and not (kind=='pontual' and p.get('extra_classes') is True):
                from slot_periods import validate_period_slots
                validate_period_slots(subject['period'],slots,cat['slots'],cat['slot_periods'])
            delegated=(staff_edit and user['role'] in ['admin','tecnico']) or user['role']=='tecnico' or (user['role'] in ['admin','coordenador'] and p.get('on_behalf') is True)
            coordinated=subject and any(course['id']==subject['course'] and course['coordinator_id']==user['id'] for course in cat['courses'])
            if not subject or (delegated and user['role']=='coordenador' and not coordinated) or (not delegated and subject['professor']!=uid):raise PermissionError('Escolha uma disciplina em que você leciona ou que tenha permissão para solicitar.')
            schedules=json.loads(subject['schedules']) if subject.get('schedules') else [{'weekday':subject['weekday'],'slots':json.loads(subject['slots'])}]
            chosen_day=p.get('weekday',schedules[0]['weekday'])
            extra=kind=='pontual' and p.get('extra_classes') is True
            if type(chosen_day)!=int or not 0<=chosen_day<=6:raise ValueError('Dia da semana inválido.')
            schedule={'weekday':chosen_day,'slots':list(range(1,len(cat['slots'])+1))} if extra else next((s for s in schedules if s['weekday']==chosen_day),None)
            if not schedule:raise ValueError('Dia não cadastrado para a disciplina.')
            subject={**subject,'weekday':schedule['weekday'],'slots':json.dumps(schedule['slots'])}
            if not set(slots)<=set(json.loads(subject['slots'])): raise ValueError('Tempos incompatíveis com a disciplina.')
            title=subject['name']
        elif not title or len(title)>120: raise ValueError('Informe o nome da atividade (até 120 caracteres).')
        start=date.fromisoformat(cat['semester']['start']); end=date.fromisoformat(cat['semester']['end'])
        if kind=='semanal': dates=[(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1) if (start+timedelta(days=i)).weekday()==subject['weekday']]
        else: dates=sorted(set(p.get('dates',[])))
        if not dates: raise ValueError('Adicione ao menos uma data.')
        for d in dates:
            try: day=date.fromisoformat(d)
            except (ValueError,TypeError): raise ValueError('Data inválida.')
            if not start<=day<=end: raise ValueError('As datas precisam estar dentro do semestre oficial.')
            if subject and day.weekday()!=subject['weekday']: raise ValueError('A data não coincide com o dia cadastrado da disciplina.')
        return (subject['professor'] if subject and delegated else uid,kind,title,subject['id'] if subject else None,json.dumps(dates),json.dumps(slots))
    def request_origin(self,uid,p):
        user=self.user(uid)
        if p.get('kind')!='avulsa':
            if user['role'] in ['admin','tecnico']:return 'RT'
            if user['role']=='coordenador' and p.get('on_behalf') is True:return 'RC'
        return 'R'
    def avulsa_request_users(self,c,user,semester_id):
        if user['role'] not in ('tecnico','coordenador'):
            return []
        query="SELECT id,name FROM users WHERE active=1 AND batch_pending=0 AND semester_id=? AND role IN ('professor','coordenador') AND id<>?"
        params=(semester_id,user['id'])
        if user['role']=='coordenador':
            query+=""" AND EXISTS (
                SELECT 1 FROM subjects s JOIN courses co ON co.id=s.course
                WHERE s.professor=users.id AND s.active=1 AND co.active=1
                  AND s.semester_id=? AND co.semester_id=? AND co.coordinator_id=?
            )"""
            params+=(semester_id,semester_id,user['id'])
        return [{'id':user['id'],'name':user['name']},*[dict(row) for row in c.execute(query,params)]]

    def request(self,uid,p):
        values=self.prepare_request(uid,p)
        notes=request_notes(p)
        requester=self.user(uid)
        with self.db() as c:
            semester_id=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
            if 'owner_id' in p:
                owner=p['owner_id']
                from batch_completion import require_complete_user
                if type(owner) is int:require_complete_user(c,owner)
                if p.get('kind')!='avulsa' or type(owner) is not int or not any(user['id']==owner for user in self.avulsa_request_users(c,requester,semester_id)):
                    raise PermissionError('Você não pode solicitar esta reserva em nome desse usuário.')
                values=(owner,*values[1:])
            extra=int(p.get('kind')=='pontual' and p.get('extra_classes') is True)
            rid=c.execute('INSERT INTO requests(owner,kind,title,subject,dates,slots,requested_by,request_origin,requester_name,semester_id,extra_classes,programs_notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(*values,uid,self.request_origin(uid,p),requester['name'],semester_id,extra,notes)).lastrowid
        return next(r for r in self.requests(uid,coordinated=self.request_origin(uid,p)=='RC') if r['id']==rid)
    def request_batch(self,uid,p):
        notes=request_notes(p)
        schedules=p.get('schedules')
        if p.get('kind') not in ['semanal','pontual'] or not isinstance(schedules,list) or not 1<=len(schedules)<=7:raise ValueError('Selecione os horários de pelo menos um dia da disciplina.')
        days=set();prepared=[]
        for schedule in schedules:
            if not isinstance(schedule,dict) or type(schedule.get('weekday'))!=int or schedule['weekday'] in days:raise ValueError('Cada dia deve aparecer uma única vez.')
            days.add(schedule['weekday'])
            prepared.append(self.prepare_request(uid,{'kind':p['kind'],'subject':p.get('subject'),'on_behalf':p.get('on_behalf'),'extra_classes':p.get('extra_classes'),'weekday':schedule['weekday'],'slots':schedule.get('slots',[]),'dates':schedule.get('dates',[])}))
        details=[{'weekday':schedule['weekday'],'dates':json.loads(values[4]),'slots':json.loads(values[5])} for schedule,values in zip(schedules,prepared)]
        dates=sorted({day for schedule in details for day in schedule['dates']})
        slots=sorted({slot for schedule in details for slot in schedule['slots']})
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            semester_id=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
            extra=int(p.get('kind')=='pontual' and p.get('extra_classes') is True)
            rid=c.execute('INSERT INTO requests(owner,kind,title,subject,dates,slots,schedule_details,requested_by,request_origin,requester_name,semester_id,extra_classes,programs_notes) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(*prepared[0][:4],json.dumps(dates),json.dumps(slots),json.dumps(details),uid,self.request_origin(uid,p),self.user(uid)['name'],semester_id,extra,notes)).lastrowid
        return {'requests':[r for r in self.requests(uid,coordinated=self.request_origin(uid,p)=='RC') if r['id']==rid]}
    def approve(self,uid,rid,lab=None,allocations=None,*,reassign=False,exceptions=None,resolutions=None,timing=None,programs_notes=None):
        if self.user(uid)['role'] not in ['admin','tecnico']: raise PermissionError('Apenas a equipe de TI pode efetivar reservas.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT * FROM requests WHERE id=?',(rid,)).fetchone()
            from semester_activity import require_current_record
            require_current_record(c,'requests',rid)
            expected='Aprovada' if reassign else 'Pendente'
            if not row or row['status']!=expected: raise ValueError('Somente reservas aprovadas podem ser alteradas.' if reassign else 'Pedido indisponível para aprovação.')
            notes=row['programs_notes'] if programs_notes is None else request_notes({'programs_notes':programs_notes})
            r=dict(row);details=json.loads(r['schedule_details']) if r['schedule_details'] else []
            grid=timetable_catalog(c,r['semester_id'])
            if r['subject'] is not None and not (r['kind']=='pontual' and r['extra_classes']):
                from slot_periods import validate_period_slots
                subject_period=c.execute('SELECT period FROM subjects WHERE id=?',(r['subject'],)).fetchone()
                if subject_period:
                    validate_period_slots(subject_period['period'],json.loads(r['slots']),grid['slots'],grid['slot_periods'])
                    for detail in details:validate_period_slots(subject_period['period'],detail['slots'],grid['slots'],grid['slot_periods'])
            if allocations is not None:
                if not details:
                    groups={}
                    for day in json.loads(r['dates']):
                        weekday=date.fromisoformat(day).weekday()
                        groups.setdefault(weekday,{'weekday':weekday,'dates':[],'slots':json.loads(r['slots'])})['dates'].append(day)
                    details=list(groups.values())
                if not details or not isinstance(allocations,list) or len(allocations)!=len(details):raise ValueError('Defina um laboratório para cada dia do pedido.')
                mapping={}
                for item in allocations:
                    if not isinstance(item,dict) or type(item.get('weekday'))!=int or 'lab' not in item or (item['lab'] is not None and type(item['lab'])!=int) or item['weekday'] in mapping:raise ValueError('Alocação por dia inválida.')
                    mapping[item['weekday']]=item['lab']
                if set(mapping)!={d['weekday'] for d in details}:raise ValueError('Os dias precisam corresponder ao pedido.')
                for detail in details:detail['lab']=mapping[detail['weekday']]
                lab=next((detail['lab'] for detail in details if detail['lab'] is not None),None)
            elif details:
                for detail in details:detail['lab']=lab
            labs={d['lab'] for d in details} if details else {lab}
            if any((value is None and allocations is None) or (value is not None and (type(value)!=int or not c.execute('SELECT id FROM labs WHERE id=? AND active=1 AND semester_id=? AND is_classroom=0',(value,r['semester_id'])).fetchone())) for value in labs):raise ValueError('Escolha um laboratório válido para cada dia.')
            if timing is not None:
                if not reassign:raise ValueError('Ajuste os horários pela opção Alterar reserva.')
                semester=c.execute('SELECT start,end FROM semesters WHERE id=?',(r['semester_id'],)).fetchone()
                details=reschedule_approved_request({**r,'lab':lab},details,timing,date.fromisoformat(semester['start']),date.fromisoformat(semester['end']),len(grid['slots']))
                new_dates={day for detail in details for day in detail['dates']}
                new_slots=sorted({slot for detail in details for slot in detail['slots']})
                if r['subject'] is not None and not (r['kind']=='pontual' and r['extra_classes']) and subject_period:
                    validate_period_slots(subject_period['period'],new_slots,grid['slots'],grid['slot_periods'])
                r['dates']=json.dumps(sorted(new_dates));r['slots']=json.dumps(new_slots)
                if exceptions is None:exceptions=json.loads(r['lab_exceptions'] or '[]')
            if exceptions is not None:
                if not isinstance(exceptions,list):raise ValueError('Lista de exceções inválida.')
                dates=set(json.loads(r['dates']));seen=set();per_date={}
                for exception in exceptions:
                    if timing is not None and isinstance(exception,dict) and isinstance(exception.get('date'),str) and exception['date'] not in dates:continue
                    if not isinstance(exception,dict) or not isinstance(exception.get('date'),str) or exception['date'] not in dates:raise ValueError('Selecione datas que pertençam à reserva para as exceções.')
                    if 'lab' not in exception or (exception['lab'] is not None and (type(exception['lab'])!=int or not c.execute('SELECT id FROM labs WHERE id=? AND active=1 AND semester_id=? AND is_classroom=0',(exception['lab'],r['semester_id'])).fetchone())):raise ValueError('Escolha um laboratório válido ou Sem laboratório para cada exceção.')
                    if type(exception.get('keep_original',False)) is not bool:raise ValueError('Opção de manter laboratório original inválida.')
                    key=(exception['date'],exception['lab'])
                    if key in seen:raise ValueError('Esta data já está em um grupo com o mesmo laboratório.')
                    seen.add(key);per_date.setdefault(exception['date'],[]).append(exception)
                proposed={**r,'lab':lab,'schedule_details':details}
                for day,entries in per_date.items():
                    keep=any(item.get('keep_original') for item in entries)
                    base=request_base_lab_on_date(proposed,day)
                    if any(item['lab'] is None for item in entries) and (len(entries)>1 or keep):raise ValueError('Sem laboratório não pode ser combinado com outro laboratório ou com Manter laboratório original.')
                    if keep and base is not None and any(item['lab']==base for item in entries):raise ValueError('O laboratório original já está reservado para esta data.')
                r['lab_exceptions']=json.dumps([{'date':item['date'],'lab':item['lab'],**({'keep_original':True} if item.get('keep_original') else {})} for item in exceptions if item['date'] in dates])
            r['lab']=lab;r['schedule_details']=details
            times=grid['slots']
            def collision_days(left,right):
                return [day for day in sorted(set(json.loads(left['dates']))&set(json.loads(right['dates']))) if set(request_labs_on_date(left,day))&set(request_labs_on_date(right,day)) and self.overlapping_slots(request_slots_on_date(left,day),request_slots_on_date(right,day),times)]
            def collision_occurrences(left,right):return [(day,lab) for day in collision_days(left,right) for lab in sorted(set(request_labs_on_date(left,day))&set(request_labs_on_date(right,day)))]
            def occurrence_type(record,day,lab):return 'excecao' if request_lab_is_exception(record,day,lab) else record['kind']
            def can_adjust_weekly(day,lab):return occurrence_type(r,day,lab) in ('avulsa','pontual','excecao')
            titles={}
            def conflict_title(record):
                if record['id'] not in titles:
                    subject=c.execute('SELECT name FROM subjects WHERE id=?',(record.get('subject'),)).fetchone()
                    titles[record['id']]=subject['name'] if subject else record['title']
                return titles[record['id']]
            def describe_conflict(left,right,day,lab_id):
                lab_name=c.execute('SELECT name FROM labs WHERE id=?',(lab_id,)).fetchone()
                return {'date':day,'lab':lab_id,'lab_name':lab_name['name'] if lab_name else 'Laboratório não encontrado','request_id':left['id'],'request_display_id':display_id(c,'requests',left['id'],left['semester_id']),'request_origin':left.get('request_origin') or 'R','request_title':conflict_title(left),'reservation':right['id'],'reservation_display_id':display_id(c,'requests',right['id'],right['semester_id']),'reservation_origin':right.get('request_origin') or 'R','reservation_title':conflict_title(right),'kind':right['kind'],'is_exception':request_lab_is_exception(right,day,lab_id),'times':[times[slot-1] for slot in request_slots_on_date(left,day) if self.overlapping_slots([slot],request_slots_on_date(right,day),times)]}
            def blocking_conflicts(left,right):
                return [describe_conflict(left,right,day,lab) for day,lab in collision_occurrences(left,right) if (occurrence_type(left,day,lab) in ['avulsa','pontual','excecao'] and occurrence_type(right,day,lab) in ['avulsa','pontual','excecao']) or occurrence_type(left,day,lab)==occurrence_type(right,day,lab)=='semanal']
            others={other['id']:dict(other) for other in c.execute("SELECT * FROM requests WHERE status='Aprovada' AND active=1 AND id<>? AND semester_id=?",(rid,r['semester_id']))}
            blocked=[conflict for other in others.values() for conflict in blocking_conflicts(r,other)]
            if blocked:raise ReservationConflict(blocked,False,blocking=True)
            adjusted=set()
            if resolutions is not None:
                if not isinstance(resolutions,list):raise ValueError('Ajustes de semanais inválidos.')
                for resolution in resolutions:
                    if not isinstance(resolution,dict) or type(resolution.get('id'))!=int or resolution['id'] in adjusted:raise ValueError('Reserva semanal inválida para ajuste.')
                    target=others.get(resolution['id'])
                    if not target or target['kind']!='semanal':raise ValueError('Só é permitido ajustar uma reserva semanal aprovada em conflito.')
                    allowed={day for day,lab in collision_occurrences(r,target) if can_adjust_weekly(day,lab)}
                    changes=resolution.get('exceptions')
                    if not isinstance(changes,list) or not changes:raise ValueError('Defina as exceções da reserva semanal.')
                    merged=json.loads(target['lab_exceptions'] or '[]');seen=set()
                    for change in changes:
                        if not isinstance(change,dict) or not isinstance(change.get('date'),str) or change['date'] not in allowed or change['date'] in seen:raise ValueError('Ajuste somente as datas da semanal que estão em conflito.')
                        value=change.get('lab')
                        if 'lab' not in change or (value is not None and (type(value)!=int or not c.execute('SELECT id FROM labs WHERE id=? AND active=1 AND semester_id=? AND is_classroom=0',(value,r['semester_id'])).fetchone())):raise ValueError('Escolha outro laboratório ou Sem laboratório para a semanal.')
                        seen.add(change['date'])
                        day=change['date']
                        remaining=[lab for lab in request_labs_on_date(target,day) if lab not in request_labs_on_date(r,day)]
                        if value is not None:remaining.append(value)
                        merged=[item for item in merged if item['date']!=day]+exception_entries_for_labs(target,day,remaining)
                    target['lab_exceptions']=json.dumps(sorted(merged,key=lambda item:item['date']))
                    adjusted.add(target['id'])
            conflicts=[]
            for other in others.values():
                for day,lab in collision_occurrences(r,other):
                    conflicts.append({**describe_conflict(r,other,day,lab),'can_adjust_weekly':other['kind']=='semanal' and can_adjust_weekly(day,lab)})
            if conflicts:raise ReservationConflict(sorted(conflicts,key=lambda item:(item['date'],item['reservation'])),r['kind']=='semanal' and any(item['kind'] in ('avulsa','pontual') or item['is_exception'] for item in conflicts),any(item['can_adjust_weekly'] for item in conflicts))
            for target_id in adjusted:
                target=others[target_id]
                for other in [r,*others.values()]:
                    if other['id']==target_id:continue
                    blocked=blocking_conflicts(target,other)
                    if blocked:raise ReservationConflict(blocked,False,blocking=True)
                    days=collision_days(target,other)
                    if days:raise ReservationConflict([describe_conflict(target,other,day,lab) for day,lab in collision_occurrences(target,other)],False)
                c.execute('UPDATE requests SET lab_exceptions=? WHERE id=?',(target['lab_exceptions'],target_id))
            c.execute("UPDATE requests SET status='Aprovada',lab=?,schedule_details=?,lab_exceptions=?,dates=?,slots=?,programs_notes=? WHERE id=?",(lab,json.dumps(details) if details else None,r.get('lab_exceptions'),r['dates'],r['slots'],notes,rid))
    def reject(self,uid,rid):
        if self.user(uid)['role'] not in ['admin','tecnico']: raise PermissionError('Apenas a equipe de TI pode rejeitar pedidos.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_activity import require_current_record
            require_current_record(c,'requests',rid)
            result=c.execute("UPDATE requests SET status='Rejeitada',lab=NULL WHERE id=? AND status='Pendente'",(rid,))
            if result.rowcount!=1: raise ValueError('Somente pedidos pendentes podem ser rejeitados.')
    def request_cancellation(self,uid,rid):
        if self.user(uid)['role']=='funcionario':raise PermissionError('Funcionários não podem alterar reservas.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_activity import require_current_record
            require_current_record(c,'requests',rid)
            row=c.execute('SELECT owner,requested_by,status,cancellation_status FROM requests WHERE id=?',(rid,)).fetchone()
            if not row:raise ValueError('Reserva não encontrada.')
            if uid not in [row['owner'],row['requested_by']]:raise PermissionError('Somente o responsável pelo pedido pode solicitar a retirada.')
            if row['status']!='Aprovada' or row['cancellation_status'] is not None:raise ValueError('Somente reservas aprovadas sem solicitação de retirada podem ser desfeitas.')
            c.execute("UPDATE requests SET cancellation_status='Pendente',cancellation_requested_at=CURRENT_TIMESTAMP WHERE id=?",(rid,))
    def accept_cancellation(self,uid,rid):
        if self.user(uid)['role'] not in ['admin','tecnico']:raise PermissionError('Apenas técnico ou administrador pode aceitar a retirada.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_activity import require_current_record
            require_current_record(c,'requests',rid)
            result=c.execute("UPDATE requests SET status='Reserva desfeita',cancellation_status='Aceita',cancellation_decided_at=CURRENT_TIMESTAMP,cancellation_decided_by=? WHERE id=? AND status='Aprovada' AND cancellation_status='Pendente'",(uid,rid))
            if result.rowcount!=1:raise ValueError('Solicitação de retirada indisponível para aceite.')
    def remove_reservation(self,uid,rid):
        if self.user(uid)['role'] not in ['admin','tecnico']:raise PermissionError('Apenas técnico ou administrador pode remover reservas.')
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_activity import require_current_record
            require_current_record(c,'requests',rid)
            result=c.execute("UPDATE requests SET status='Reserva removida',cancellation_status='Removida',cancellation_decided_at=CURRENT_TIMESTAMP,cancellation_decided_by=? WHERE id=? AND status='Aprovada'",(uid,rid))
            if result.rowcount!=1:raise ValueError('Somente reservas aprovadas podem ser removidas.')
    @staticmethod
    def overlapping_slots(left,right,slots):
        def interval(index):
            values=slots[index-1].split('–')
            return tuple(int(v.split(':')[0])*60+int(v.split(':')[1]) for v in values)
        return any(interval(a)[0]<interval(b)[1] and interval(b)[0]<interval(a)[1] for a in left for b in right)

store=Store(Path(os.environ.get('CDTI_DB',str(ROOT/'cdti.db')))); sessions={}
def synchronized_request(method):
    def wrapped(self):
        with store._lock:return method(self)
    return wrapped

class Handler(BaseHTTPRequestHandler):
    def respond(self,status,payload,cookie=None):
        data=json.dumps(payload,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store')
        if cookie: self.send_header('Set-Cookie',cookie)
        self.end_headers(); self.wfile.write(data)
    @synchronized_request
    def do_GET(self):
        if self.path.startswith('/api/'):
            route=urlparse(self.path).path
            try:
                with store.db() as c: installed=bool(c.execute('SELECT count(*) FROM users').fetchone()[0])
                if self.path=='/api/status': return self.respond(200,{'installed':installed,'multiple_exception_labs':True,'classroom_registry':True,'password_vault':True,'coordinator_withdrawal_only':True,'course_coordinator_roles':True,'request_programs_notes':True,'labs_csv':True,'academic_csv':True,'complete_spaces_only':True,'saved_schedule_abbreviations':True,'tab_scoped_auth':True})
                uid=self.uid(allow_password_change=route=='/api/state')
                if self.path=='/api/backup':
                    if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode gerar backups.')
                    from backup_ops import export_backup
                    data=export_backup(store)
                    self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Disposition','attachment; filename="backup-completo.cdti-backup"');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data);return
                if route=='/api/export-lab-schedule':
                    query=parse_qs(urlparse(self.path).query)
                    with store.db() as c:current=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
                    semester_id=int(query.get('semester_id',[current])[0])
                    from excel_export import export_workbook
                    data,filename=export_workbook(store,uid,semester_id,query.get('date',[None])[0],query.get('context',['current'])[0])
                    self.send_response(200);self.send_header('Content-Type','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');self.send_header('Content-Disposition','attachment; filename="'+filename+'"');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data);return
                if route=='/api/state' and store.user(uid)['must_change_password']:return self.respond(200,{'user':store.user(uid),'password_change_required':True})
                if route=='/api/classroom-schedule':
                    from classroom_schedule import classroom_schedule
                    query=parse_qs(urlparse(self.path).query)
                    semester_id=query.get('semester_id',[None])[0]
                    return self.respond(200,classroom_schedule(store,uid,query.get('date',[''])[0],int(semester_id) if semester_id is not None else None))
                if urlparse(self.path).path=='/api/lab-schedule':
                    query=parse_qs(urlparse(self.path).query)
                    day=query.get('date',[''])[0]
                    semester_id=query.get('semester_id',[None])[0]
                    if semester_id is not None:
                        if store.user(uid)['role'] not in ['admin','tecnico']:raise PermissionError('Somente técnicos e administrador podem consultar outros semestres.')
                        semester_id=int(semester_id)
                    data=store.lab_schedule(day,semester_id)
                    if semester_id is not None:data['requests']=store.requests(uid,semester_id)
                    return self.respond(200,data)
                if route=='/api/state':
                    u=store.user(uid);query=parse_qs(urlparse(self.path).query)
                    if query.get('include_inactive',['0'])[0]=='1':raise ValueError('Selecione um único semestre; não existe opção de visualizar todos.')
                    selected=query.get('semester_id',[None])[0]
                    if selected is not None:
                        if u['role']!='admin':raise PermissionError('Somente o administrador pode escolher outro semestre nas listas.')
                        try:selected=int(selected)
                        except ValueError:raise ValueError('Selecione um único semestre válido.')
                    catalog=store.catalog(uid,semester_id=selected);selected=catalog['view_semester_id']
                    data={'user':u,**catalog,'requests':store.requests(uid,selected)}
                    if u['role']=='coordenador':data['coordinated_requests']=store.requests(uid,selected,coordinated=True)
                    if u['role'] in ['admin','tecnico','coordenador']:
                        with store.db() as c:
                            if u['role'] in ('admin','tecnico'):
                                data['lab_types']=[dict(row) for row in c.execute('SELECT id,name,color,is_classroom FROM lab_types')]
                            if u['role'] in ('tecnico','coordenador'):
                                data['avulsa_request_users']=store.avulsa_request_users(c,u,selected)
                            data['users']=[dict(r) for r in c.execute("SELECT id,name,login,role,base_role,abbreviation,active,semester_id,batch_pending FROM users WHERE role IN ('admin','tecnico') OR (active=1 AND semester_id=?)",(selected,))]
                            if selected!=data['semester']['semester_id']:
                                data['users']=[r for r in data['users'] if r['role'] in ['admin','tecnico']]
                                data['users'] += [dict(r) for r in c.execute('SELECT users.id,profile.name,users.login,profile.role,profile.base_role,profile.abbreviation,profile.active,profile.semester_id,users.batch_pending FROM semester_user_profiles profile JOIN users ON users.id=profile.user_id WHERE profile.semester_id=?',(selected,))]
                            data['users']=[decorate(c,'users',row) for row in data['users']]
                            from batch_completion import completion_metadata
                            data['users']=[completion_metadata('users',row) for row in data['users']]
                            if u['role']=='coordenador':
                                for record in data['users']:record.pop('semester_id',None)
                    return self.respond(200,data)
                return self.respond(404,{'error':'Não encontrado.'})
            except PermissionError as e: return self.respond(401,{'error':str(e)})
            except ValueError as e:return self.respond(400,{'error':str(e)})
        asset_path=urlparse(self.path).path
        if asset_path not in ['/','/app.js','/tab_auth.js','/admin.js','/teacher.js','/lab_schedule.js','/vault.js','/academic_csv.js','/style.css']: self.send_error(404); return
        file=ROOT/('index.html' if asset_path=='/' else asset_path[1:]); self.send_response(200); self.send_header('Content-Type',{'html':'text/html','js':'text/javascript','css':'text/css'}[file.suffix[1:]]+'; charset=utf-8'); self.send_header('Cache-Control','no-store, max-age=0')
        if asset_path=='/':self.send_header('Set-Cookie','session=; Max-Age=0; Path=/')
        self.end_headers(); self.wfile.write(file.read_bytes())
    def uid(self,allow_password_change=False):
        token,record=authenticated_session(sessions,self.headers)
        uid=record.user_id
        if not allow_password_change and store.user(uid)['must_change_password']:raise PermissionError('Altere sua senha temporária antes de acessar o sistema.')
        return uid
    @synchronized_request
    def do_POST(self):
        try:
            if self.headers.get('Origin') and self.headers['Origin']!='http://'+self.headers.get('Host',''): raise PermissionError('Origem inválida.')
            size=int(self.headers.get('Content-Length',0))
            if size>(28*1024*1024 if self.path=='/api/restore' else 2*1024*1024 if self.path in ('/api/labs-csv','/api/academic-csv') else 100000): raise ValueError('Pedido muito grande.')
            p=json.loads(self.rfile.read(size) or '{}')
            if self.path=='/api/setup': store.setup(p.get('password',''),p.get('timetable'),p.get('semester')); return self.respond(200,{'ok':True})
            if self.path=='/api/login':
                tab=self.headers.get('X-CDTI-Tab','')
                if not valid_tab_id(tab):raise ValueError('Atualize a página para entrar nesta aba.')
                u=store.login(p.get('login',''),p.get('password',''))
                # Trocar a conta nesta aba revoga somente a credencial anterior dela.
                try:previous,_=authenticated_session(sessions,self.headers);sessions.pop(previous,None)
                except PermissionError:pass
                token=issue_session(sessions,u['id'],tab)
                return self.respond(200,{**u,'session_token':token},'session=; Max-Age=0; Path=/')
            uid=self.uid(allow_password_change=self.path in ['/api/change-password','/api/logout'])
            if self.path=='/api/restore':
                if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode restaurar backups.')
                if p.get('confirmed') is not True or type(p.get('backup_current'))!=bool:raise ValueError('Confirme a restauração e escolha se deseja guardar os dados atuais.')
                try:data=base64.b64decode(p.get('file',''),validate=True)
                except (ValueError,TypeError):raise ValueError('Arquivo de backup inválido.')
                from backup_ops import restore_backup
                safety=restore_backup(store,data,p['backup_current']);sessions.clear()
                return self.respond(200,{'ok':True,'safety_backup':safety},'session=; Max-Age=0; Path=/')
            if self.path=='/api/change-profile':return self.respond(200,store.change_profile(uid,p))
            if self.path=='/api/semesters':
                from semester_ops import create_semester
                return self.respond(201,create_semester(store,uid,p))
            if self.path=='/api/activate-semester':
                if p.get('confirmed') is not True:raise ValueError('Confirme a mudança do semestre em exercício.')
                from semester_ops import activate_semester
                return self.respond(200,activate_semester(store,uid,int(p['id'])))
            if self.path=='/api/edit-semester':
                from semester_ops import edit_semester
                return self.respond(200,edit_semester(store,uid,p))
            if self.path=='/api/delete-semester':
                from semester_ops import delete_semester
                result=delete_semester(store,uid,p)
                for user_id in result['deleted_users']:revoke_user_sessions(sessions,user_id)
                return self.respond(200,result)
            if self.path=='/api/change-password':
                store.change_password(uid,p)
                active,_=authenticated_session(sessions,self.headers)
                revoke_user_sessions(sessions,uid,except_token=active)
                return self.respond(200,{'ok':True})
            if self.path=='/api/labs-csv':
                from lab_csv import import_lab_csv
                return self.respond(200,import_lab_csv(store,uid,p))
            if self.path=='/api/academic-csv':
                from academic_csv import import_academic_csv
                return self.respond(200,import_academic_csv(store,uid,p))
            if self.path=='/api/password-vault':
                from password_vault import manage_vault
                return self.respond(200,manage_vault(store,uid,p))
            if self.path=='/api/admin':
                from admin_ops import manage
                result=manage(store,uid,p)
                target=result.pop('invalidate_user',None)
                if target:
                    revoke_user_sessions(sessions,target)
                return self.respond(200,result)
            if self.path=='/api/logout':
                active,_=authenticated_session(sessions,self.headers)
                sessions.pop(active,None)
                return self.respond(200,{'ok':True},'session=; Max-Age=0; Path=/')
            if self.path=='/api/requests-batch': return self.respond(201,store.request_batch(uid,p))
            if self.path=='/api/requests': return self.respond(201,store.request(uid,p))
            if self.path=='/api/edit-request':
                from pending_request_ops import edit_pending_request
                return self.respond(200,edit_pending_request(store,uid,p))
            if self.path=='/api/approve': store.approve(uid,int(p['id']),int(p['lab']) if p.get('lab') is not None else None,p.get('allocations'),exceptions=p.get('exceptions'),resolutions=p.get('conflict_resolutions'),programs_notes=p.get('programs_notes')); return self.respond(200,{'ok':True})
            if self.path=='/api/change-reservation-labs': store.approve(uid,int(p['id']),int(p['lab']) if p.get('lab') is not None else None,p.get('allocations'),reassign=True,exceptions=p.get('exceptions'),resolutions=p.get('conflict_resolutions'),timing=p.get('timing'),programs_notes=p.get('programs_notes')); return self.respond(200,{'ok':True})
            if self.path=='/api/request-cancellation': store.request_cancellation(uid,int(p['id'])); return self.respond(200,{'ok':True})
            if self.path=='/api/accept-cancellation': store.accept_cancellation(uid,int(p['id'])); return self.respond(200,{'ok':True})
            if self.path=='/api/remove-reservation':
                if p.get('confirmed') is not True:raise ValueError('Confirme a remoção da reserva.')
                store.remove_reservation(uid,int(p['id'])); return self.respond(200,{'ok':True})
            if self.path=='/api/reject': store.reject(uid,int(p['id'])); return self.respond(200,{'ok':True})
            if self.path=='/api/semester':
                if store.user(uid)['role']!='admin': raise PermissionError('Apenas administrador.')
                a=date.fromisoformat(p['start']); b=date.fromisoformat(p['end'])
                if a>b or (b-a).days>366: raise ValueError('Intervalo inválido (máximo um ano).')
                with store.db() as c:
                    if c.execute('SELECT count(*) FROM requests').fetchone()[0]: raise ValueError('O semestre só pode ser configurado antes do primeiro pedido.')
                    c.execute('UPDATE settings SET start=?,end=?',(a.isoformat(),b.isoformat()))
                return self.respond(200,{'ok':True})
            self.respond(404,{'error':'Não encontrado.'})
        except PermissionError as e: self.respond(403,{'error':str(e)})
        except SubjectReservationConflict as e:self.respond(409,{'error':str(e),'affected_requests':e.requests})
        except ReservationConflict as e:self.respond(409,{'error':str(e),'conflicts':e.conflicts,'can_create_exception':e.can_create_exception,'can_adjust_weekly':e.can_adjust_weekly,'blocking':e.blocking})
        except (ValueError,KeyError,TypeError) as e: self.respond(400,{'error':str(e)})

if __name__=='__main__':
    port=int(os.environ.get('PORT','8080')); print(f'CDTI em http://localhost:{port}',flush=True); ThreadingHTTPServer(('0.0.0.0',port),Handler).serve_forever()
