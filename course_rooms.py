"""Salas de cada turma, organizadas pelo período do curso."""
import json

from course_metadata import course_periods


ROOM_MAP = {
    'Análise e Desenvolvimento de Sistemas': {'Manhã': '304 107 110 307 410 305'},
    'Desenvolvimento de Software Multiplataforma': {'Manhã': '112 108 309 306 308 306'},
    'Engenharia de Produção': {'Manhã': '106 - - - -'},
    'Logística': {'Manhã': '206 202 204 208 210 212', 'Noite': '206 202 204 208 210 212'},
    'Manufatura Avançada': {'Manhã': '- - 102 105 104 103'},
    'Banco de Dados': {'Noite': '304 301 412 308 305 306'},
    'Gestão da Produção Industrial': {'Noite': '311 205 207 209 307 309'},
    'Manutenção de Aeronaves': {'Noite': '201 107 108 110 211 203'},
    'Projetos de Estruturas Aeronáuticas': {'Noite': '112 101 102 105 104 103'},
}


def room_unit(name):
    return 'ano' if name == 'Engenharia de Produção' else 'semestre'


def room_count(unit):
    return 5 if unit == 'ano' else 6


def ensure_course_rooms(connection):
    if 'room_assignments' not in {row[1] for row in connection.execute('PRAGMA table_info(courses)')}:
        connection.execute('ALTER TABLE courses ADD COLUMN room_assignments TEXT')
    cursor = connection.execute(
        'SELECT courses.id,courses.name,courses.period,courses.periods,semesters.name AS term '
        'FROM courses LEFT JOIN semesters ON semesters.id=courses.semester_id '
        'WHERE courses.room_assignments IS NULL'
    )
    columns = [column[0] for column in cursor.description]
    for values in cursor.fetchall():
        course = dict(zip(columns, values))
        unit = room_unit(course['name'])
        reference = ROOM_MAP.get(course['name'], {}) if course['term'] == '2026S2' else {}
        assignments = {}
        for period in course_periods(course):
            assigned = reference.get(period)
            assignments[period] = [None if room == '-' else room for room in assigned.split()] if assigned else [None]*room_count(unit)
        connection.execute(
            'UPDATE courses SET room_assignments=? WHERE id=?',
            (json.dumps({'unit': unit, 'periods': assignments}, ensure_ascii=False), course['id']),
        )


def edited_course_rooms(course, periods, submitted=None):
    existing = json.loads(course['room_assignments']) if course.get('room_assignments') else {}
    unit = existing.get('unit', room_unit(course['name']))
    count = room_count(unit)
    if submitted is not None and (not isinstance(submitted, dict) or set(submitted) != set(periods)):
        raise ValueError('Informe as salas de cada período selecionado.')
    assignments = existing.get('periods', {}) if submitted is None else submitted
    clean = {}
    for period in periods:
        rooms = assignments.get(period, [None]*count)
        if not isinstance(rooms, list) or len(rooms) != count:
            raise ValueError('Informe uma sala, ou deixe em branco, para cada turma.')
        if any(room is not None and (not isinstance(room, str) or len(room.strip()) > 120) for room in rooms):
            raise ValueError('Use até 120 caracteres por sala.')
        clean[period] = [(room or '').strip() or None for room in rooms]
    return json.dumps({'unit': unit, 'periods': clean}, ensure_ascii=False)
