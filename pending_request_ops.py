"""Staff edits to pending requests, preserving request identity and provenance."""
import json
from request_notes import request_notes

def edit_pending_request(store,uid,p):
    if store.user(uid)['role'] not in ['admin','tecnico']:raise PermissionError('Somente técnicos e administrador podem alterar pedidos.')
    if p.get('confirmed') is not True:raise ValueError('Confirme que deseja salvar as alterações.')
    from semester_activity import require_current_record
    rid=int(p['id'])
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=require_current_record(c,'requests',rid)
        if old['status']!='Pendente':raise ValueError('Somente pedidos pendentes podem ser editados nesta opção.')
        notes=request_notes(p,old['programs_notes'])
        kind=p.get('kind');extra=kind=='pontual' and p.get('extra_classes') is True
        if kind=='avulsa':
            values=store.prepare_request(uid,p,staff_edit=True)
            owner=old['owner'];details=[];dates=json.loads(values[4]);slots=json.loads(values[5])
        else:
            schedules=p.get('schedules')
            if not isinstance(schedules,list) or not 1<=len(schedules)<=7:raise ValueError('Selecione dias e tempos para o pedido.')
            seen=set();details=[]
            for schedule in schedules:
                if not isinstance(schedule,dict) or type(schedule.get('weekday'))!=int or schedule['weekday'] in seen:raise ValueError('Cada dia da semana deve aparecer uma única vez.')
                seen.add(schedule['weekday'])
                values=store.prepare_request(uid,{'kind':kind,'subject':p.get('subject'),'weekday':schedule['weekday'],'slots':schedule.get('slots',[]),'dates':schedule.get('dates',[]),'extra_classes':extra},staff_edit=True)
                details.append({'weekday':schedule['weekday'],'slots':json.loads(values[5]),'dates':json.loads(values[4])})
            owner=values[0];dates=sorted({day for item in details for day in item['dates']});slots=sorted({slot for item in details for slot in item['slots']})
        c.execute('UPDATE requests SET owner=?,kind=?,title=?,subject=?,dates=?,slots=?,schedule_details=?,extra_classes=?,lab=NULL,lab_exceptions=?,programs_notes=? WHERE id=?',(owner,kind,values[2],values[3],json.dumps(dates),json.dumps(slots),json.dumps(details),int(extra),'[]',notes,rid))
    return {'ok':True}
