"""Operações administrativas transacionais e proteção de referências."""
import json,re
from datetime import date
from lab_types import apply_lab_colors,default_lab_abbreviation,manage_lab_type
from lab_order import ordered_labs,save_lab_order
from course_rooms import edited_course_rooms
from coordinator_roles import sync_coordination,BASE_ROLES
from semester_membership import SEMESTER_USER_ROLES
from space_registry import validate_space_identifiers,validate_course_room_choices,courses_using_space,update_course_space_labels

def lab_fields(c,p,semester_id,exclude_id=0,is_classroom=False,requires_type=False):
    name=p.get('name')
    if not isinstance(name,str) or not name.strip() or len(name.strip())>120:raise ValueError('Informe a identificação do laboratório com até 120 caracteres.')
    name=name.strip();category=None if is_classroom and not requires_type else p.get('category') or None
    abbreviation=p.get('abbreviation',default_lab_abbreviation(name))
    if not isinstance(abbreviation,str) or not abbreviation.strip() or len(abbreviation.strip())>120:
        raise ValueError('Informe uma abreviação de até 120 caracteres.')
    if category is not None and (not isinstance(category,str) or not c.execute('SELECT 1 FROM lab_types WHERE name=?',(category,)).fetchone()):raise ValueError('Selecione um tipo de laboratório cadastrado.')
    capacity=p.get('capacity')
    if capacity in [None,'']:capacity=None
    else:
        try:
            if isinstance(capacity,bool):raise ValueError()
            capacity=int(str(capacity))
        except (ValueError,TypeError):raise ValueError('Informe uma capacidade inteira válida.')
        if not 1<=capacity<=10000:raise ValueError('A capacidade deve ser de 1 a 10000 lugares.')
    validate_space_identifiers(c,name,abbreviation,semester_id,exclude_id)
    return name,capacity,category,abbreviation.strip()

def manage(store, uid, p):
    from app import password,request_slots_on_date,request_labs_on_date
    user=store.user(uid)
    employee_view=user['role']=='funcionario' and p.get('action')=='view' and p.get('entity') in ('courses','subjects')
    if user['role']=='funcionario' and not employee_view:
        raise PermissionError('Funcionários só podem consultar os cadastros acadêmicos.')
    lab_view=p.get('entity')=='labs' and p.get('action')=='view'
    if user['role'] not in ['admin','tecnico','coordenador'] and not (lab_view or employee_view): raise PermissionError('Sem permissão para gerenciar estes cadastros.')
    entity=p.get('entity'); action=p.get('action'); rid=int(p.get('id',0))
    if entity=='lab_types':return manage_lab_type(store,user['role'],action,rid,p)
    if 'semesters' in p:raise ValueError('O campo Semestres foi substituído por Semestre vigente, preenchido automaticamente.')
    if entity not in ['users','subjects','courses','labs']: raise ValueError('Cadastro inválido.')
    from semester_activity import require_current_record
    if action=='cancel' and entity=='subjects':
        if user['role']!='admin':raise PermissionError('Somente o administrador pode cancelar disciplinas.')
        if p.get('confirmed') is not True:raise ValueError('Confirme o cancelamento da disciplina.')
        with store.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM subjects WHERE id=?',(rid,)).fetchone():raise ValueError('Disciplina não encontrada.')
            c.execute("UPDATE subjects SET schedule_status='Cancelada' WHERE id=?",(rid,))
            c.execute("UPDATE requests SET status='Reserva cancelada',cancellation_status=NULL,cancellation_decided_by=?,cancellation_decided_at=CURRENT_TIMESTAMP WHERE subject=? AND status IN ('Pendente','Aprovada')",(uid,rid))
        return {'ok':True}
    if action=='move' and entity=='labs':
        if user['role'] not in ('admin','tecnico'):raise PermissionError('Somente técnicos e administrador podem ordenar laboratórios.')
        direction=p.get('direction')
        if direction not in ('up','down'):raise ValueError('Direção inválida.')
        with store.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_membership import active_semester_id
            semester_id=active_semester_id(c)
            require_current_record(c,'labs',rid)
            rows=ordered_labs(c.execute('SELECT id,name,display_order FROM labs WHERE semester_id=? AND active=1',(semester_id,)))
            index=next(i for i,row in enumerate(rows) if row['id']==rid)
            neighbor=index+(-1 if direction=='up' else 1)
            if not 0<=neighbor<len(rows):raise ValueError('O laboratório já está no limite da lista.')
            rows[index],rows[neighbor]=rows[neighbor],rows[index]
            save_lab_order(c,rows)
        return {'ok':True}
    if action=='create' and entity=='labs':
        if user['role'] not in ['admin','tecnico']:raise PermissionError('Somente técnicos e administrador podem criar laboratórios.')
        with store.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_membership import active_semester_id
            semester_id=active_semester_id(c)
            if p.get('semester_id',semester_id)!=semester_id:raise ValueError('O laboratório deve ser criado no semestre em exercício.')
            is_classroom=p.get('is_classroom',False)
            if type(is_classroom) is not bool:raise ValueError('Tipo de espaço inválido.')
            name,capacity,category,abbreviation=lab_fields(c,p,semester_id,is_classroom=is_classroom)
            position=c.execute('SELECT COALESCE(MAX(display_order),0)+1 FROM labs WHERE semester_id=?',(semester_id,)).fetchone()[0]
            new_id=c.execute('INSERT INTO labs(name,capacity,category,abbreviation,semester_id,active,display_order,is_classroom) VALUES(?,?,?,?,?,1,?,?)',(name,capacity,category,abbreviation,semester_id,position,int(is_classroom))).lastrowid
        return {'ok':True,'id':new_id}
    if action in ['create-subject','copy-subject']:
        with store.db() as c:
            require_current_record(c,'courses',rid)
            if action=='copy-subject':require_current_record(c,'subjects',int(p['source_subject']))
    if action=='create-subject':
        if entity!='courses':raise ValueError('Selecione o curso de destino.')
        from subject_creation import create_subject
        return create_subject(store,uid,p)
    if action=='copy-subject':
        if user['role']!='admin' or entity!='courses':raise PermissionError('Apenas o administrador pode adicionar disciplinas a um curso.')
        if p.get('confirmed') is not True:raise ValueError('Confirme a inclusão da disciplina.')
        if 'professor' not in p:raise ValueError('Selecione um professor ou Professor não definido.')
        from subject_creation import validate_subject_schedules
        schedules=validate_subject_schedules(store,p.get('schedules'),p.get('period'))
        from subject_metadata import normalize_semester
        semester=normalize_semester(p.get('semester'))
        if semester is None:raise ValueError('Selecione o novo Semestre/Ano da disciplina, de 1 a 6.')
        with store.db() as c:
            c.execute('BEGIN IMMEDIATE')
            target=c.execute('SELECT * FROM courses WHERE id=?',(rid,)).fetchone()
            if not target:raise ValueError('Curso de destino não encontrado.')
            from course_metadata import course_periods
            period=p.get('period')
            if not isinstance(period,str) or period not in course_periods(target):raise ValueError('Selecione um dos períodos disponíveis no curso de destino.')
            source=c.execute('SELECT * FROM subjects WHERE id=?',(int(p['source_subject']),)).fetchone()
            if not source:raise ValueError('Disciplina de origem não encontrada.')
            from batch_completion import require_complete
            require_complete('subjects',source)
            professor=None if p['professor'] in [None,''] else int(p['professor'])
            if professor is not None:require_current_record(c,'users',professor)
            if professor is not None:
                from batch_completion import require_complete_user
                require_complete_user(c,professor)
            if professor is not None and not c.execute("SELECT 1 FROM users WHERE id=? AND role IN ('professor','coordenador')",(professor,)).fetchone():raise ValueError('Selecione um professor ou coordenador válido.')
            from semester_membership import active_semester_id
            semester_id=active_semester_id(c)
            fields=['name','abbreviation']
            first=schedules[0]
            new_id=c.execute('INSERT INTO subjects('+','.join(fields)+',course,professor,semester_id,weekday,slots,schedules,semester,period) VALUES('+','.join('?' for _ in range(len(fields)+8))+')',tuple(source[field] for field in fields)+(rid,professor,semester_id,first['weekday'],json.dumps(first['slots']),json.dumps(schedules),semester,period)).lastrowid
        return {'ok':True,'id':new_id}
    if action=='create':
        allowed=BASE_ROLES+(('tecnico',) if user['role']=='admin' else ())
        if entity!='users' or user['role'] not in ['admin','tecnico'] or p.get('role') not in allowed:raise PermissionError('Sem permissão para criar este tipo de usuário.')
        def required(key,limit):
            value=p.get(key)
            if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:raise ValueError('Preencha '+key+' com até '+str(limit)+' caracteres.')
            return value.strip()
        name=required('name',120);login=required('login',60).lower();role=p['role']
        if p.get('confirmation') is not None and p['confirmation']!=p.get('password'):raise ValueError('As senhas não coincidem.')
        hashed=password(p.get('password',''))
        from user_metadata import user_abbreviation
        abbreviation=p.get('abbreviation') or user_abbreviation(name)
        if not isinstance(abbreviation,str) or not abbreviation.strip() or len(abbreviation.strip())>120:raise ValueError('Abreviação: máximo de 120 caracteres.')
        with store.db() as c:
            c.execute('BEGIN IMMEDIATE')
            from semester_membership import ensure_memberships,active_semester_id
            ensure_memberships(c)
            semester_id=active_semester_id(c) if role in SEMESTER_USER_ROLES else None
            if c.execute('SELECT id FROM users WHERE login=?',(login,)).fetchone():raise ValueError('Este usuário/login já está em uso.')
            new_id=c.execute('INSERT INTO users(name,login,role,base_role,hash,abbreviation,semester_id) VALUES(?,?,?,?,?,?,?)',(name,login,role,role,hashed,abbreviation.strip(),semester_id)).lastrowid
        return {'ok':True,'id':new_id}
    if action not in ['view','edit','delete','password']: raise ValueError('Ação inválida.')
    technician_users=user['role']=='tecnico' and entity=='users' and action in ['view','edit','delete','password']
    technician_labs=user['role']=='tecnico' and entity=='labs' and action in ['view','edit']
    if user['role']!='admin' and not technician_users and not technician_labs and not lab_view and (entity not in ['courses','subjects'] or action not in ['view','edit']): raise PermissionError('Sem permissão para esta ação.')
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT * FROM '+entity+' WHERE id=?',(rid,)).fetchone()
        if not row: raise ValueError('Registro não encontrado. Atualize a página.')
        old=dict(row)
        pending_admin=user['role']=='admin' and entity=='subjects' and action=='edit' and old.get('schedule_status')=='Horários pendentes'
        if action=='view' and entity=='users' and user['role']=='admin' and p.get('semester_id') is not None and old['role'] in SEMESTER_USER_ROLES:
            selected=int(p['semester_id'])
            if selected!=old.get('semester_id'):
                profile=c.execute('SELECT name,abbreviation,role,base_role,semester_id,active FROM semester_user_profiles WHERE semester_id=? AND user_id=?',(selected,rid)).fetchone()
                if not profile:raise ValueError('Usuário não encontrado no semestre escolhido.')
                old.update(dict(profile))
        if not (action=='view' and user['role']=='admin') and not pending_admin:require_current_record(c,entity,rid)
        if technician_users and old['role'] not in SEMESTER_USER_ROLES:raise PermissionError('Técnicos só podem gerenciar professores, coordenadores e funcionários.')
        if user['role']=='coordenador' and entity in ['courses','subjects']:
            coordinated={r['id'] for r in c.execute('SELECT id FROM courses WHERE coordinator_id=?',(uid,))}
            current_course=rid if entity=='courses' else old['course']
            if action=='view':
                visible=current_course in coordinated or (entity=='subjects' and old['professor']==uid) or (entity=='courses' and c.execute('SELECT id FROM subjects WHERE course=? AND professor=?',(rid,uid)).fetchone())
                if not visible:raise PermissionError('Curso ou disciplina fora da sua atuação.')
            else:
                if current_course not in coordinated:raise PermissionError('Só é permitido editar os cursos que você coordena e suas disciplinas.')
                if entity=='subjects' and int(p.get('course',old['course'])) not in coordinated:raise PermissionError('Não é permitido transferir disciplinas para cursos que você não coordena.')
                if entity=='courses' and str(p.get('coordinator_id',uid))!=str(uid):raise PermissionError('A transferência de coordenação deve ser feita pela equipe técnica ou administrador.')

        def exists(sql,args): return bool(c.execute(sql,args).fetchone())
        def text(key,limit=120):
            v=p.get(key)
            if not isinstance(v,str) or not v.strip() or len(v.strip())>limit: raise ValueError('Preencha '+key+' com até '+str(limit)+' caracteres.')
            return v.strip()
        def number(key,minimum=1,maximum=10000):
            try: n=int(p[key])
            except (ValueError,TypeError,KeyError): raise ValueError('Valor inválido: '+key)
            if n<minimum or n>maximum: raise ValueError('Valor fora do intervalo: '+key)
            return n
        if action=='view':
            from semester_identifiers import decorate
            old=decorate(c,entity,old)
            if entity in ('users','subjects'):
                from batch_completion import completion_metadata
                old=completion_metadata(entity,old)
            old.pop('hash',None)
            if entity in ['users','courses','subjects']:
                old.pop('semesters',None)
                if user['role'] not in ['admin','tecnico'] or (entity=='users' and old['role'] not in SEMESTER_USER_ROLES):old.pop('semester_id',None)
            if employee_view and entity=='subjects':
                professor=c.execute('SELECT name FROM users WHERE id=?',(old['professor'],)).fetchone()
                old['professor_name']=professor['name'] if professor else None
            if entity=='labs':
                apply_lab_colors(c,[old])
                old['reservations']=[dict(r) for r in c.execute("SELECT id,title,lab,dates,slots,schedule_details,lab_exceptions FROM requests WHERE status='Aprovada' AND (lab=? OR EXISTS(SELECT 1 FROM json_each(requests.schedule_details) WHERE json_extract(value,'$.lab')=?) OR EXISTS(SELECT 1 FROM json_each(requests.lab_exceptions) WHERE json_extract(value,'$.lab')=?)) ORDER BY id",(rid,rid,rid))]
                for reservation in old['reservations']:
                    dates=[day for day in json.loads(reservation['dates']) if rid in request_labs_on_date(reservation,day)]
                    reservation['dates']=json.dumps(dates)
                    reservation['slots']=json.dumps(sorted({slot for day in dates for slot in request_slots_on_date(reservation,day)}))
                    if reservation['schedule_details']:
                        reservation['schedule_details']=json.dumps([{**detail,'dates':[day for day in detail['dates'] if day in dates],'lab':rid} for detail in json.loads(reservation['schedule_details']) if any(day in dates for day in detail['dates'])])
                old['reservations']=[r for r in old['reservations'] if json.loads(r['dates'])]
            return old
        if action=='password':
            if entity!='users': raise ValueError('Ação disponível apenas para usuários.')
            if p.get('confirmation') is not None and p['confirmation']!=p.get('password'):raise ValueError('As senhas não coincidem.')
            c.execute('UPDATE users SET hash=?,must_change_password=1,batch_pending=(batch_pending & ~2) WHERE id=?',(password(p.get('password','')),rid))
            return {'ok':True,'invalidate_user':rid}
        if action=='delete':
            if p.get('confirmed') is not True: raise ValueError('Confirme a exclusão antes de continuar.')
            if entity=='users':
                if old['role']=='admin': raise ValueError('O administrador principal não pode ser excluído.')
                if old['role'] in ['professor','coordenador']:
                    c.execute('UPDATE subjects SET professor=NULL WHERE professor=? AND active=1',(rid,))
                    c.execute('UPDATE requests SET owner=NULL WHERE owner=? AND active=1',(rid,))
                    if old['role']=='coordenador':
                        c.execute('UPDATE courses SET coordinator=NULL,coordinator_id=NULL WHERE coordinator_id=? AND active=1',(rid,))
                        c.execute('UPDATE courses SET coordinator_id=NULL WHERE coordinator_id=? AND active=0',(rid,))
                elif exists('SELECT id FROM subjects WHERE professor=?',(rid,)) or exists('SELECT id FROM requests WHERE owner=?',(rid,)) or exists('SELECT id FROM courses WHERE coordinator_id=?',(rid,)):
                    raise ValueError('Usuário vinculado a disciplinas, cursos ou pedidos. Remova os vínculos permitidos antes de excluir; o histórico de reservas será preservado.')
            if entity=='subjects' and exists('SELECT id FROM requests WHERE subject=?',(rid,)): raise ValueError('Disciplina vinculada a pedidos ou reservas. Exclusão bloqueada para preservar o histórico.')
            if entity=='courses' and exists('SELECT id FROM subjects WHERE course=?',(rid,)): raise ValueError('Curso vinculado a disciplinas. Transfira as disciplinas antes de excluir.')
            if entity=='labs' and courses_using_space(c,old):raise ValueError('Espaço vinculado às salas por turma de um curso. Altere a seleção no curso antes de excluir.')
            if entity=='labs' and exists("SELECT id FROM requests WHERE lab=? OR EXISTS(SELECT 1 FROM json_each(requests.schedule_details) WHERE json_extract(value,'$.lab')=?) OR EXISTS(SELECT 1 FROM json_each(requests.lab_exceptions) WHERE json_extract(value,'$.lab')=?)",(rid,rid,rid)): raise ValueError('Laboratório vinculado a reservas. Exclusão bloqueada para preservar o histórico.')
            if entity=='users':
                c.execute('UPDATE courses SET coordinator=NULL,coordinator_id=NULL WHERE coordinator_id=? AND active=1',(rid,))
                c.execute('UPDATE courses SET coordinator_id=NULL WHERE coordinator_id=? AND active=0',(rid,))
                c.execute('UPDATE requests SET requested_by=NULL WHERE requested_by=? AND active=1',(rid,))
            c.execute('DELETE FROM '+entity+' WHERE id=?',(rid,))
            if entity in ('users','courses'):sync_coordination(c)
            return {'ok':True, 'invalidate_user':rid if entity=='users' else None}
        if action=='edit' and entity in ['users','courses','subjects']:
            from semester_membership import active_semester_id
            eligible=entity!='users' or p.get('role',old.get('role')) in SEMESTER_USER_ROLES
            value=(old.get('semester_id') or active_semester_id(c)) if eligible else None
            if 'semester_id' in p and p['semester_id']!=value:raise ValueError('O semestre vigente é preenchido automaticamente e aceita somente um semestre.')
            if eligible and old.get('semester_id') is None:c.execute('UPDATE '+entity+' SET semester_id=? WHERE id=?',(value,rid))
            elif entity=='users' and not eligible:c.execute('UPDATE users SET semester_id=NULL WHERE id=?',(rid,))
        if entity=='users':
            name=text('name'); login=text('login',60).lower(); role=p.get('role',old['base_role'])
            if old['batch_pending'] and role not in BASE_ROLES:raise ValueError('Complete o usuário em lote como professor ou funcionário. Técnicos e administradores não podem ser criados em lote.')
            if role=='coordenador':raise ValueError('O tipo Coordenador é definido pelo cadastro do curso.')
            if old['role']=='admin' and (login!=old['login'] or p.get('abbreviation',old.get('abbreviation'))!=old.get('abbreviation')):raise PermissionError('O administrador não pode alterar a abreviação ou o nome de usuário.')
            if role not in ('admin','tecnico',*SEMESTER_USER_ROLES): raise ValueError('Tipo de usuário inválido.')
            if technician_users and role not in SEMESTER_USER_ROLES:raise PermissionError('Técnicos só podem atribuir os tipos professor e funcionário.')
            if (old['role']=='admin' and role!='admin') or (old['role']!='admin' and role=='admin'): raise ValueError('O papel de administrador principal não pode ser transferido por esta tela.')
            if exists('SELECT id FROM users WHERE login=? AND id<>?',(login,rid)): raise ValueError('Este usuário/login já está em uso.')
            linked=exists('SELECT id FROM courses WHERE coordinator_id=?',(rid,))
            if linked and role!=old['base_role']:raise ValueError('Retire o usuário da coordenação dos cursos antes de alterar seu tipo anterior.')
            if role!='professor' and old['role']!='coordenador' and exists('SELECT id FROM subjects WHERE professor=? AND active=1',(rid,)):raise ValueError('Transfira as disciplinas antes de alterar o tipo deste professor.')
            if name!=old['name']:c.execute('UPDATE courses SET coordinator=? WHERE coordinator_id=? AND active=1',(name,rid))
            from user_metadata import user_abbreviation
            abbreviation=p.get('abbreviation',old.get('abbreviation'))
            if abbreviation is None or (isinstance(abbreviation,str) and not abbreviation.strip()):abbreviation='ADM' if role=='admin' else user_abbreviation(name)
            if not isinstance(abbreviation,str) or len(abbreviation.strip())>120:raise ValueError('Abreviação: máximo de 120 caracteres.')
            abbreviation=abbreviation.strip()
            c.execute('UPDATE users SET name=?,login=?,role=?,base_role=?,abbreviation=? WHERE id=?',(name,login,role,role,abbreviation,rid))
            if old['batch_pending']:
                pending=old['batch_pending']
                if 'role' in p:pending &= ~1
                if p.get('password'):
                    if p.get('confirmation')!=p['password']:raise ValueError('As senhas não coincidem.')
                    c.execute('UPDATE users SET hash=?,must_change_password=1 WHERE id=?',(password(p['password']),rid))
                    pending &= ~2
                c.execute('UPDATE users SET batch_pending=? WHERE id=?',(pending,rid))
            sync_coordination(c)
            effective=c.execute('SELECT role FROM users WHERE id=?',(rid,)).fetchone()[0]
            return {'ok':True,'invalidate_user':rid if effective!=old['role'] else None}
        if entity=='courses':
            name=text('name'); raw=p.get('coordinator_id',old.get('coordinator_id'))
            coordinator_id=None if raw in (None,'') else number('coordinator_id')
            coordinator=None
            if coordinator_id is not None:
                require_current_record(c,'users',coordinator_id)
                from batch_completion import require_complete_user
                require_complete_user(c,coordinator_id)
                coordinator=c.execute("SELECT name FROM users WHERE id=? AND base_role IN ('professor','funcionario')",(coordinator_id,)).fetchone()
                if not coordinator:raise ValueError('Selecione um professor ou funcionário para coordenar o curso.')
            abbreviation=p.get('abbreviation',old.get('abbreviation')) or None
            if abbreviation is not None and (not isinstance(abbreviation,str) or len(abbreviation.strip())>37):raise ValueError('Sigla do curso: máximo de 37 caracteres.')
            from course_metadata import course_periods,validate_course_periods
            periods=validate_course_periods(p.get('periods',course_periods(old)))
            rooms=validate_course_room_choices(c,edited_course_rooms(old,periods,p.get('room_assignments')),old['semester_id'])
            c.execute('UPDATE courses SET name=?,coordinator=?,coordinator_id=?,abbreviation=?,periods=?,period=?,room_assignments=? WHERE id=?',(name,coordinator['name'] if coordinator else None,coordinator_id,abbreviation.strip() if abbreviation else None,json.dumps(periods),periods[0] if len(periods)==1 else None,rooms,rid))
            sync_coordination(c)
        elif entity=='subjects':
            from semester_timetable import timetable_catalog
            grid=timetable_catalog(c,old['semester_id'])
            name=text('name',240); course=number('course'); professor=None if not p.get('professor') and old['professor'] is None else number('professor'); weekday=number('weekday',0,6)
            from subject_metadata import subject_abbreviation
            abbreviation=p.get('abbreviation',old.get('abbreviation'))
            if not abbreviation or (isinstance(abbreviation,str) and not abbreviation.strip()) or (name!=old['name'] and abbreviation==old.get('abbreviation') and old.get('abbreviation')==subject_abbreviation(old['name'])):
                abbreviation=subject_abbreviation(name)
            if not isinstance(abbreviation,str) or len(abbreviation.strip())>28:raise ValueError('Abreviação: máximo de 28 caracteres.')
            abbreviation=abbreviation.strip()
            semester=p.get('semester',old.get('semester')) or None;period=p.get('period',old.get('period')) or None
            from subject_metadata import normalize_semester
            semester=normalize_semester(semester)
            if period is not None and period not in ['Manhã','Tarde','Noite']:raise ValueError('Período inválido.')
            slots=p.get('slots')
            if not isinstance(slots,list) or not slots or any(type(s)!=int or not 1<=s<=len(grid['slots']) for s in slots): raise ValueError('Selecione tempos oficiais válidos.')
            slots=sorted(set(slots))
            schedules=p.get('schedules') or [{'weekday':weekday,'slots':slots}]
            if not isinstance(schedules,list) or not schedules or len(schedules)>7:raise ValueError('Horários inválidos.')
            seen=set()
            for schedule in schedules:
                day=schedule.get('weekday');times=schedule.get('slots')
                if type(day)!=int or not 0<=day<=6 or day in seen or not isinstance(times,list) or not times or any(type(s)!=int or not 1<=s<=len(grid['slots']) for s in times):raise ValueError('Cada dia precisa ter tempos válidos e aparecer uma única vez.')
                seen.add(day);schedule['slots']=sorted(set(times))
            from slot_periods import validate_period_slots
            for schedule in schedules:validate_period_slots(period,schedule['slots'],grid['slots'],grid['slot_periods'])
            if not exists('SELECT id FROM courses WHERE id=?',(course,)): raise ValueError('Curso inválido.')
            if pending_admin:
                if not c.execute('SELECT 1 FROM courses WHERE id=? AND semester_id=?',(course,old['semester_id'])).fetchone():raise ValueError('Selecione um curso do semestre da disciplina.')
                if professor is not None and not c.execute('SELECT 1 FROM users WHERE id=? AND (semester_id=? OR id IN (SELECT user_id FROM semester_user_profiles WHERE semester_id=?))',(professor,old['semester_id'],old['semester_id'])).fetchone():raise ValueError('Selecione um professor do semestre da disciplina.')
            else:
                require_current_record(c,'courses',course)
                if professor is not None:require_current_record(c,'users',professor)
            if professor is not None and not exists("SELECT id FROM users WHERE id=? AND role IN ('professor','coordenador')",(professor,)): raise ValueError('Professor inválido.')
            if professor is not None:
                from batch_completion import require_complete_user
                require_complete_user(c,professor)
            from subject_reservation_ops import update_subject_reservations
            affected=update_subject_reservations(c,uid,user['role'],old,name,professor,schedules,p.get('cancel_incompatible_requests'))
            if user['role']=='coordenador' and affected:return {'ok':True,'withdrawal_requested':affected,'subject_updated':False}
            if old['schedule_status']=='Cancelada':raise ValueError('A disciplina foi cancelada e permanece disponível para consulta.')
            c.execute("UPDATE subjects SET name=?,course=?,professor=?,weekday=?,slots=?,schedules=?,semester=?,period=?,abbreviation=?,schedule_status='Ativa' WHERE id=?",(name,course,professor,schedules[0]['weekday'],json.dumps(schedules[0]['slots']),json.dumps(schedules),semester,period,abbreviation,rid))
            return {'ok':True,'invalidated_requests':affected}
        elif entity=='labs':
            name,capacity,category,abbreviation=lab_fields(c,{**old,**p},old['semester_id'],rid,is_classroom=bool(old['is_classroom']),requires_type=bool(old['requires_type']))
            update_course_space_labels(c,old,name,abbreviation)
            c.execute('UPDATE labs SET name=?,capacity=?,category=?,abbreviation=? WHERE id=?',(name,capacity,category,abbreviation,rid))
        return {'ok':True}
