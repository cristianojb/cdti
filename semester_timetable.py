"""Grade de tempos por semestre e consequências de suas alterações."""
import json
import re

PERIODS = ('Manhã', 'Tarde', 'Noite')


def legacy_timetable(connection):
    result = {period: [] for period in PERIODS}
    for row in connection.execute('SELECT name FROM official_slots ORDER BY id'):
        start, end = re.split('[–—-]', row[0])
        period = 'Manhã' if int(start[:2]) < 13 else 'Tarde' if int(start[:2]) < 18 else 'Noite'
        result[period].append({'start': start.strip(), 'end': end.strip()})
    return result


def validate_timetable(value):
    if not isinstance(value, dict) or set(value) != set(PERIODS):
        raise ValueError('Informe os tempos de manhã, tarde e noite.')
    normalized = {}
    occupied = []
    for period in PERIODS:
        entries = value[period]
        if not isinstance(entries, list) or len(entries) > 24:
            raise ValueError('Cadastre até 24 tempos por período.')
        normalized[period] = []
        previous = -1
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError('Horário inválido.')
            times = []
            for field in ('start', 'end'):
                raw = entry.get(field)
                if not isinstance(raw, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', raw):
                    raise ValueError('Preencha início e fim no formato HH:MM.')
                hour, minute = map(int, raw.split(':'))
                times.append(hour*60+minute)
            start, end = times
            if start >= end or start < previous:
                raise ValueError('Os tempos devem estar em ordem e terminar após o início.')
            if any(start < other_end and end > other_start for other_start, other_end in occupied):
                raise ValueError('Os tempos da grade não podem se sobrepor.')
            occupied.append((start, end))
            previous = end
            normalized[period].append({'start': entry['start'], 'end': entry['end']})
    if not occupied:
        raise ValueError('Cadastre pelo menos um tempo de aula.')
    return normalized


def ensure_timetables(connection):
    if 'timetable' not in {row[1] for row in connection.execute('PRAGMA table_info(semesters)')}:
        connection.execute('ALTER TABLE semesters ADD COLUMN timetable TEXT')
    default = json.dumps(legacy_timetable(connection), ensure_ascii=False)
    connection.execute('UPDATE semesters SET timetable=? WHERE timetable IS NULL', (default,))
    for row in connection.execute('SELECT timetable FROM semesters'):
        try:
            validate_timetable(json.loads(row[0]))
        except (ValueError,TypeError):
            raise ValueError('Grade horária do semestre inválida.') from None
    if 'schedule_status' not in {row[1] for row in connection.execute('PRAGMA table_info(subjects)')}:
        connection.execute("ALTER TABLE subjects ADD COLUMN schedule_status TEXT NOT NULL DEFAULT 'Ativa'")
    if 'slot_snapshot' not in {row[1] for row in connection.execute('PRAGMA table_info(requests)')}:
        connection.execute('ALTER TABLE requests ADD COLUMN slot_snapshot TEXT')


def get_timetable(connection, semester_id=None):
    row = connection.execute(
        'SELECT timetable FROM semesters WHERE id=COALESCE(?,(SELECT semester_id FROM semester_selection WHERE id=1))',
        (semester_id,),
    ).fetchone()
    return json.loads(row[0]) if row and row[0] else legacy_timetable(connection)


def flatten_timetable(timetable):
    return [(period, entry['start']+'–'+entry['end']) for period in PERIODS for entry in timetable[period]]


def timetable_catalog(connection, semester_id=None):
    timetable = get_timetable(connection, semester_id)
    flat = flatten_timetable(timetable)
    return {'timetable': timetable, 'slots': [name for _, name in flat], 'slot_periods': [period for period, _ in flat]}


def change_timetable(connection, semester_id, value, confirmed, user_id):
    timetable = validate_timetable(value)
    old = flatten_timetable(get_timetable(connection, semester_id))
    new = flatten_timetable(timetable)
    mapping = {index: new.index(slot)+1 for index, slot in enumerate(old, 1) if slot in new}
    changed = set(range(1, len(old)+1))-set(mapping)
    requests = [dict(row) for row in connection.execute('SELECT * FROM requests WHERE semester_id=?', (semester_id,))]
    subjects = [dict(row) for row in connection.execute('SELECT * FROM subjects WHERE semester_id=?', (semester_id,))]

    def used(row, details):
        return set(json.loads(row['slots'] or '[]')) | {slot for part in json.loads(row[details] or '[]') for slot in part['slots']}

    affected_requests = [row for row in requests if row['status'] in ('Pendente', 'Aprovada') and used(row, 'schedule_details') & changed]
    affected_subjects = [row for row in subjects if row['schedule_status'] != 'Cancelada' and used(row, 'schedules') & changed]
    if (affected_requests or affected_subjects) and confirmed is not True:
        raise ValueError('A alteração cancela reservas que usam os tempos modificados e deixa as disciplinas afetadas sem tempos. Confirme as consequências para continuar.')

    affected_request_ids = {row['id'] for row in affected_requests}
    for row in requests:
        if row['id'] in affected_request_ids:
            connection.execute(
                "UPDATE requests SET status='Reserva cancelada',cancellation_status=NULL,cancellation_decided_by=?,cancellation_decided_at=CURRENT_TIMESTAMP,slot_snapshot=? WHERE id=?",
                (user_id, json.dumps([name for _, name in old]), row['id']),
            )
        elif row['status'] in ('Pendente', 'Aprovada'):
            details = json.loads(row['schedule_details'] or '[]')
            for part in details:
                part['slots'] = [mapping[slot] for slot in part['slots']]
            connection.execute('UPDATE requests SET slots=?,schedule_details=? WHERE id=?',
                               (json.dumps([mapping[slot] for slot in json.loads(row['slots'])]), json.dumps(details), row['id']))
        elif not row['slot_snapshot']:
            connection.execute('UPDATE requests SET slot_snapshot=? WHERE id=?',
                               (json.dumps([name for _, name in old]), row['id']))
    affected_subject_ids = {row['id'] for row in affected_subjects}
    for row in subjects:
        if row['id'] in affected_subject_ids:
            connection.execute("UPDATE subjects SET schedule_status='Horários pendentes',slots='[]',schedules='[]',weekday=NULL WHERE id=?", (row['id'],))
        elif row['schedule_status'] == 'Ativa':
            schedules = json.loads(row['schedules'] or '[]')
            for part in schedules:
                part['slots'] = [mapping[slot] for slot in part['slots']]
            connection.execute('UPDATE subjects SET slots=?,schedules=? WHERE id=?',
                               (json.dumps([mapping[slot] for slot in json.loads(row['slots'] or '[]')]), json.dumps(schedules) if schedules else None, row['id']))
    connection.execute('UPDATE semesters SET timetable=? WHERE id=?', (json.dumps(timetable, ensure_ascii=False), semester_id))
    return {'pending_subjects': [row['id'] for row in affected_subjects], 'cancelled_requests': [row['id'] for row in affected_requests]}
