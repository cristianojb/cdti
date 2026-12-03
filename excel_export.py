"""Exportação de um semestre para uma grade navegável de laboratórios."""
from io import BytesIO
from datetime import date,timedelta
from lab_types import apply_lab_colors
from lab_order import ordered_labs
from semester_timetable import timetable_catalog

def export_data(store,uid,semester_id,selected_day=None,context='current'):
    user=store.user(uid)
    if user['role'] not in ['admin','tecnico']:raise PermissionError('Somente técnicos e administrador podem exportar reservas.')
    with store.db() as c:
        current=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()['semester_id']
        if user['role']=='tecnico' and semester_id!=current and context!='semester-consult':raise PermissionError('Use Consultar semestre para exportar um semestre inativo.')
        semester=c.execute('SELECT * FROM semesters WHERE id=?',(semester_id,)).fetchone()
        if not semester:raise ValueError('Selecione um semestre válido.')
        semester=dict(semester)
        labs=apply_lab_colors(c,[dict(row) for row in c.execute('SELECT * FROM labs WHERE semester_id=? AND is_classroom=0',(semester_id,))])
        lab_names={lab['id']:lab['name'] for lab in labs}
        labs=[lab for lab in labs if not lab['is_incomplete']]
        subjects={row['id']:dict(row) for row in c.execute('SELECT * FROM subjects WHERE semester_id=?',(semester_id,))}
        courses={row['id']:dict(row) for row in c.execute('SELECT * FROM courses WHERE semester_id=?',(semester_id,))}
        timetable=timetable_catalog(c,semester_id)
        slots=timetable['slots']
    labs=ordered_labs(labs)
    if not labs:raise ValueError('Este semestre não tem laboratórios cadastrados.')
    start=date.fromisoformat(semester['start']);end=date.fromisoformat(semester['end'])
    days=[(start+timedelta(days=index)).isoformat() for index in range((end-start).days+1)]
    if selected_day not in days:selected_day=start.isoformat()
    requests=store.requests(uid,semester_id)
    from app import request_labs_on_date,request_lab_is_exception,request_slots_on_date
    by_lab={lab['id']:{'lab':lab,'bookings':[]} for lab in labs}
    register=[]
    for request in requests:
        subject=subjects.get(request['subject'],{});course=courses.get(subject.get('course'),{})
        code=(request.get('request_origin') or 'R')+str(request['display_id'])
        professor=request['professor'];short_professor=request.get('professor_abbreviation') or ('Professor indefinido' if professor=='Professor indefinido' else 'Abreviação não informada')
        title=subject.get('abbreviation') or ('Abreviação não informada' if subject else request['title'])
        if course:title+=' ('+(course.get('abbreviation') or 'Sigla não informada')+')'
        label=title+'\n'+short_professor+' ('+code+')'
        exceptions={entry['date'] for entry in request['lab_exceptions']}
        for day in request['dates']:
            times=request_slots_on_date(request,day)
            for lab_id in request_labs_on_date(request,day) or [None]:
                special=request['kind'] in ['avulsa','pontual'] or bool(request.get('extra_classes')) or request_lab_is_exception(request,day,lab_id)
                lab_name=lab_names.get(lab_id,'Sem laboratório' if lab_id is None else 'Laboratório não encontrado')
                register.append([code,request['kind'],request['status'],request['title'],course.get('name',''),professor,day,' / '.join(slots[index-1] for index in times),lab_name,'Sim' if request_lab_is_exception(request,day,lab_id) else 'Não','Sim' if request.get('extra_classes') else 'Não',semester['name']])
                if request['status']=='Aprovada' and day in days and lab_id in by_lab:
                    for slot in times:by_lab[lab_id]['bookings'].append({'date':day,'slot':slot,'label':label,'special':special,'code':code})
    return {'semester':semester,'selectedDay':selected_day,'days':days,'slots':slots,'slot_periods':timetable['slot_periods'],'labs':list(by_lab.values()),'register':register,'requestCount':len(requests)}


def export_workbook(store,uid,semester_id,selected_day=None,context='current'):
    data=export_data(store,uid,semester_id,selected_day,context)
    from excel_workbook import write_workbook
    output=BytesIO();write_workbook(data,output)
    return output.getvalue(),'Reservas_'+data['semester']['name']+'.xlsx'
