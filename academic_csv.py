"""Conferência e criação atômica de disciplinas e usuários por CSV."""
import csv
import io
import secrets
from lab_csv import normalized_header, MAX_CSV_BYTES, MAX_CSV_ROWS
from semester_membership import active_semester_id

HEADERS = {'users': ('nome','login','abreviacao'), 'subjects': ('nome','abreviacao','semestre/ano','periodo')}


def read_rows(text, entity):
    if not isinstance(text,str) or not text.strip() or len(text.encode('utf-8')) > MAX_CSV_BYTES:
        raise ValueError('Selecione um CSV preenchido com até 1 MB.')
    if '\x00' in text: raise ValueError('Salve o arquivo como CSV UTF-8.')
    headers = HEADERS[entity]
    for separator in (';', ','):
        reader = csv.reader(io.StringIO(text.lstrip('\ufeff'),newline=''),delimiter=separator,strict=True)
        try: columns = [normalized_header(value) for value in next(reader)]
        except (StopIteration,csv.Error): continue
        if len(columns)==len(headers) and set(columns)==set(headers): break
    else: raise ValueError('Use somente as colunas do modelo CSV: '+', '.join(headers)+'.')
    rows = []
    try:
        for values in reader:
            if not any(value.strip() for value in values): continue
            if len(values)!=len(headers) or not all(value.strip() for value in values):
                raise ValueError(f'Linha {reader.line_num}: preencha todas as colunas do modelo.')
            rows.append((reader.line_num,dict(zip(columns,(value.strip() for value in values)))))
            if len(rows)>MAX_CSV_ROWS: raise ValueError('O arquivo deve conter no máximo 500 registros.')
    except csv.Error: raise ValueError(f'CSV inválido próximo da linha {reader.line_num}.') from None
    if not rows: raise ValueError('Adicione registros abaixo do cabeçalho do modelo.')
    return rows


def import_academic_csv(store, uid, payload):
    user = store.user(uid)
    entity = payload.get('entity')
    if user['role'] not in ('admin','tecnico') or (entity=='subjects' and user['role']!='admin'):
        raise PermissionError('Sem permissão para criar estes cadastros em lote.')
    if entity not in HEADERS or payload.get('action') not in ('preview','create'):
        raise ValueError('Importação inválida.')
    # O arquivo não pode determinar tipos privilegiados ou outros campos ocultos.
    if set(payload)-{'entity','csv','action','course','semester_id'}: raise ValueError('Use somente os campos do modelo de importação.')
    raw_rows = read_rows(payload.get('csv'),entity)
    with store.db() as c:
        if payload['action']=='create': c.execute('BEGIN IMMEDIATE')
        semester_id = active_semester_id(c)
        if type(payload.get('semester_id')) is not int or payload['semester_id']!=semester_id:
            raise ValueError('O semestre em exercício mudou. Reabra a importação.')
        course = None
        if entity=='subjects':
            from semester_activity import require_current_record
            from course_metadata import course_periods
            course = payload.get('course')
            if type(course) is not int: raise ValueError('Selecione o curso das disciplinas.')
            require_current_record(c,'courses',course)
            target = c.execute('SELECT * FROM courses WHERE id=?',(course,)).fetchone()
            if not target: raise ValueError('Curso não encontrado.')
            periods = course_periods(target)
            existing_subjects={(row['name'].casefold(),row['semester'],row['period']) for row in c.execute('SELECT name,semester,period FROM subjects WHERE course=? AND semester_id=?',(course,semester_id))}
        rows, used = [], set()
        for line, data in raw_rows:
            try:
                name, abbreviation = data['nome'], data['abreviacao']
                if len(name)>(240 if entity=='subjects' else 120): raise ValueError('Nome muito longo.')
                if len(abbreviation)>(28 if entity=='subjects' else 120): raise ValueError('Abreviação muito longa.')
                row = dict(name=name,abbreviation=abbreviation,line=line)
                if entity=='users':
                    login=data['login'].lower()
                    if len(login)>60: raise ValueError('Login: máximo de 60 caracteres.')
                    if login in used or c.execute('SELECT 1 FROM users WHERE login=? COLLATE NOCASE',(login,)).fetchone():
                        raise ValueError('Login repetido ou já cadastrado.')
                    used.add(login);row['login']=login
                else:
                    from subject_metadata import normalize_semester
                    stage=normalize_semester(data['semestre/ano']);period=data['periodo']
                    if period not in periods: raise ValueError('Período indisponível no curso selecionado.')
                    key=(name.casefold(),stage,period)
                    if key in used or key in existing_subjects:
                        raise ValueError('Disciplina já cadastrada para este curso, semestre/ano e período.')
                    used.add(key);row.update(semester=stage,period=period)
                rows.append(row)
            except ValueError as error: raise ValueError(f'Linha {line}: {error}') from None
        if payload['action']=='preview': return {'rows':rows,'semester_id':semester_id}
        ids=[]
        for row in rows:
            if entity=='users':
                from app import password
                # Sem senha utilizável: apenas uma credencial aleatória, nunca exibida.
                rid=c.execute("INSERT INTO users(name,login,abbreviation,role,base_role,hash,semester_id,active,batch_pending) VALUES(?,?,?,'professor','professor',?,?,1,3)",
                    (row['name'],row['login'],row['abbreviation'],password(secrets.token_hex(32)),semester_id)).lastrowid
            else:
                rid=c.execute("INSERT INTO subjects(name,abbreviation,course,professor,semester,period,weekday,slots,schedules,semester_id,active,schedule_status,batch_created) VALUES(?,?,?,NULL,?,?,0,'[]','[]',?,1,'Horários pendentes',1)",
                    (row['name'],row['abbreviation'],course,row['semester'],row['period'],semester_id)).lastrowid
            ids.append(rid)
        return {'ok':True,'created':len(ids),'ids':ids}
