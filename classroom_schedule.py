"""Grade diária das salas, baseada nos horários cadastrados das disciplinas."""
import json
import re
from datetime import date

from course_metadata import course_periods

def room_identifier(value):
    return re.sub(r'^(?:Sala|Laborat[oó]rio)\s+(?=\d+$)', '', (value or '').strip(), flags=re.I)


def classroom_schedule(store, user_id, day, semester_id=None):
    user = store.user(user_id)
    if semester_id is not None and user['role'] != 'admin':
        raise PermissionError('Somente o administrador pode consultar outro semestre nesta tela.')
    try:
        selected = date.fromisoformat(day)
    except ValueError:
        raise ValueError('Selecione uma data válida.') from None

    with store.db() as connection:
        current = connection.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()[0]
        scope = current if semester_id is None else semester_id
        semester = connection.execute('SELECT start,end FROM semesters WHERE id=?', (scope,)).fetchone()
        if not semester or not semester['start'] <= selected.isoformat() <= semester['end']:
            raise ValueError('Escolha uma data dentro do semestre.')

        rooms = {}
        aliases = {}
        incomplete_aliases = set()
        for lab in connection.execute('SELECT name,abbreviation,requires_type,category FROM labs WHERE semester_id=? ORDER BY id', (scope,)):
            if lab['requires_type'] and not lab['category']:
                incomplete_aliases.update(room_identifier(value).casefold() for value in (lab['name'],lab['abbreviation']) if value)
                continue
            label = room_identifier(lab['abbreviation'] or lab['name'])
            rooms.setdefault(label.casefold(), label)
            for value in (lab['name'], lab['abbreviation']):
                if value:
                    aliases[room_identifier(value).casefold()] = rooms[label.casefold()]
        assignments = {}
        for course in connection.execute('SELECT * FROM courses WHERE semester_id=?', (scope,)):
            data = json.loads(course['room_assignments'] or '{}')
            for period in course_periods(course):
                for stage, room in enumerate(data.get('periods', {}).get(period, []), 1):
                    if not room:
                        continue
                    room = room_identifier(room)
                    if room.casefold() in incomplete_aliases:
                        continue
                    room = aliases.get(room.casefold(), room)
                    room_key = room.casefold()
                    rooms.setdefault(room_key, room)
                    assignments[(course['id'], period, str(stage))] = (rooms[room_key], data['unit'])

        subjects = connection.execute(
            """SELECT s.id,s.name,s.abbreviation,s.course,s.period,s.semester,s.weekday,s.slots,s.schedules,
                      c.name AS course_name,c.abbreviation AS course_abbreviation,
                      COALESCE(CASE WHEN ?<>? THEN p.name END,u.name,'Professor indefinido') AS professor,
                      COALESCE(CASE WHEN ?<>? THEN p.abbreviation END,u.abbreviation) AS professor_abbreviation
               FROM subjects s JOIN courses c ON c.id=s.course AND c.semester_id=s.semester_id
               LEFT JOIN users u ON u.id=s.professor
               LEFT JOIN semester_user_profiles p ON p.user_id=s.professor AND p.semester_id=s.semester_id
               WHERE s.semester_id=? AND s.schedule_status='Ativa' AND (s.batch_created=0 OR s.professor IS NOT NULL) ORDER BY s.name COLLATE NOCASE,s.id""",
            (scope, current, scope, current, scope),
        )
        classes = []
        for subject in subjects:
            stage = str(subject['semester']).strip()
            assignment = assignments.get((subject['course'], subject['period'], stage))
            if not assignment:
                continue
            schedules = json.loads(subject['schedules']) if subject['schedules'] else [
                {'weekday': subject['weekday'], 'slots': json.loads(subject['slots'] or '[]')}
            ]
            slots = sorted({slot for schedule in schedules if schedule['weekday'] == selected.weekday()
                            for slot in schedule['slots']})
            if slots:
                room, unit = assignment
                classes.append({
                    'id': subject['id'], 'room': room, 'slots': slots, 'title': subject['name'],
                    'abbreviation': subject['abbreviation'], 'professor': subject['professor'],
                    'professor_abbreviation': subject['professor_abbreviation'],
                    'course': subject['course_name'], 'course_abbreviation': subject['course_abbreviation'],
                    'subject_semester': stage, 'unit': unit,
                })
    return {'date': selected.isoformat(), 'rooms': list(rooms.values()), 'classes': classes}
