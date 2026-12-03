"""Keep subject edits and their reservation consequences in one transaction."""
import json
from datetime import date
from semester_identifiers import display_id


class SubjectReservationConflict(ValueError):
    def __init__(self, requests, *, request_only=False):
        super().__init__('Os novos horários são incompatíveis com reservas existentes. Solicite a retirada à equipe de TI e aguarde o aceite antes de alterar os horários da disciplina.' if request_only else 'Os novos horários são incompatíveis com pedidos ou reservas existentes. Para salvar, é necessário remover as reservas indicadas.')
        self.requests = requests


def update_subject_reservations(c, uid, role, old, name, professor, schedules, confirmed_ids):
    from app import request_slots_on_date
    allowed = {item['weekday']: set(item['slots']) for item in schedules}
    affected = []
    for row in c.execute("SELECT * FROM requests WHERE subject=? AND semester_id=? AND active=1 AND status IN ('Pendente','Aprovada') ORDER BY id", (old['id'], old['semester_id'])):
        if row['kind'] == 'avulsa' or (row['kind'] == 'pontual' and row['extra_classes']):
            continue
        if any(not set(request_slots_on_date(row, day)) <= allowed.get(date.fromisoformat(day).weekday(), set()) for day in json.loads(row['dates'])):
            affected.append({'id': row['id'], 'display_id': display_id(c, 'requests', row['id'], row['semester_id']), 'request_origin': row['request_origin'] or 'R', 'title': row['title'], 'kind': row['kind'], 'status': row['status']})
    if role=='coordenador' and any(row['status']=='Pendente' for row in affected):
        raise ValueError('Existem pedidos pendentes incompatíveis. Solicite à equipe de TI que ajuste ou rejeite esses pedidos antes de alterar os horários da disciplina.')
    if affected and (not isinstance(confirmed_ids, list) or any(type(value) is not int for value in confirmed_ids) or sorted(confirmed_ids) != sorted(row['id'] for row in affected)):
        raise SubjectReservationConflict(affected,request_only=role=='coordenador')
    if affected and role=='coordenador':
        for row in affected:
            c.execute("UPDATE requests SET cancellation_status='Pendente',cancellation_requested_at=CURRENT_TIMESTAMP WHERE id=? AND cancellation_status IS NULL",(row['id'],))
        return affected
    status = 'Reserva removida'
    decision = 'Removida'
    for row in affected:
        c.execute('UPDATE requests SET status=?,cancellation_status=?,cancellation_decided_at=CURRENT_TIMESTAMP,cancellation_decided_by=? WHERE id=?', (status, decision, uid, row['id']))
    # The requester and original reservation dates/labs remain as the audit trail.
    c.execute('UPDATE requests SET owner=?,title=? WHERE subject=? AND semester_id=?', (professor, name, old['id'], old['semester_id']))
    return affected
