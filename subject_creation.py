"""Criação de disciplina pelo administrador no curso de destino."""
import json
from subject_metadata import normalize_semester
from semester_membership import active_semester_id


def validate_subject_schedules(store,schedules,period=None):
    if not isinstance(schedules,list) or not 1<=len(schedules)<=7:raise ValueError('Cadastre de um a sete dias de aula.')
    catalog=store.catalog();official_count=len(catalog['slots']);seen=set();normalized=[]
    for schedule in schedules:
        if not isinstance(schedule,dict):raise ValueError('Horário inválido.')
        weekday=schedule.get('weekday');slots=schedule.get('slots')
        if type(weekday)!=int or not 0<=weekday<=6 or weekday in seen:raise ValueError('Selecione dias da semana válidos, sem repetir.')
        if not isinstance(slots,list) or not slots or any(type(slot)!=int or not 1<=slot<=official_count for slot in slots):raise ValueError('Selecione ao menos um tempo oficial em cada dia.')
        from slot_periods import validate_period_slots
        validate_period_slots(period,slots,catalog['slots'],catalog['slot_periods'])
        seen.add(weekday);normalized.append({'weekday':weekday,'slots':sorted(set(slots))})
    normalized.sort(key=lambda item:item['weekday'])
    return normalized


def create_subject(store,uid,p):
    if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode criar disciplinas.')
    if p.get('confirmed') is not True:raise ValueError('Confirme a criação da disciplina.')
    def text(key,limit):
        value=p.get(key)
        if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:raise ValueError('Preencha '+key+' com até '+str(limit)+' caracteres.')
        return value.strip()
    name=text('name',240);abbreviation=text('abbreviation',28)
    semester=normalize_semester(p.get('semester'))
    if semester is None:raise ValueError('Selecione o Semestre/Ano da disciplina, de 1 a 6.')
    period=p.get('period')
    if period not in ['Manhã','Tarde','Noite','Integral']:raise ValueError('Selecione um período válido.')
    if 'professor' not in p:raise ValueError('Selecione um professor ou Professor não definido.')
    professor=None if p['professor'] in [None,''] else int(p['professor'])
    course=int(p['id'])
    normalized=validate_subject_schedules(store,p.get('schedules'),period)
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        target=c.execute('SELECT * FROM courses WHERE id=?',(course,)).fetchone()
        if not target:raise ValueError('Curso de destino não encontrado.')
        from semester_activity import require_current_record
        require_current_record(c,'courses',course)
        if professor is not None:require_current_record(c,'users',professor)
        if professor is not None:
            from batch_completion import require_complete_user
            require_complete_user(c,professor)
        from course_metadata import course_periods
        if period not in course_periods(target):raise ValueError('Selecione um dos períodos disponíveis no curso de destino.')
        if professor is not None and not c.execute("SELECT 1 FROM users WHERE id=? AND role IN ('professor','coordenador')",(professor,)).fetchone():raise ValueError('Professor inválido.')
        semester_id=active_semester_id(c)
        first=normalized[0]
        rid=c.execute('INSERT INTO subjects(name,abbreviation,course,professor,semester,period,weekday,slots,schedules,semester_id) VALUES(?,?,?,?,?,?,?,?,?,?)',(name,abbreviation,course,professor,semester,period,first['weekday'],json.dumps(first['slots']),json.dumps(normalized),semester_id)).lastrowid
    return {'ok':True,'id':rid}
