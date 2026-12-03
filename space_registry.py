"""Registered classrooms and laboratories share one semester-scoped space registry."""
import json
import re


def room_label(value):
    return re.sub(r'^(?:Sala|Laborat[oó]rio)\s+(?=\d+$)', '', str(value or '').strip(), flags=re.I)


def room_key(value):
    value=room_label(value)
    return str(int(value)) if value.isdecimal() else value.casefold()


def space_aliases(space):
    return {room_key(space[key]) for key in ('name','abbreviation') if space[key]}


def space_label(space):
    return room_label(space['abbreviation'] or space['name'])


def ensure_space_registry(c):
    if 'is_classroom' not in {row[1] for row in c.execute('PRAGMA table_info(labs)')}:
        c.execute('ALTER TABLE labs ADD COLUMN is_classroom INTEGER NOT NULL DEFAULT 0 CHECK(is_classroom IN (0,1))')
    active=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    active=active[0] if active else None
    cursor=c.execute('SELECT id,semester_id,room_assignments FROM courses WHERE room_assignments IS NOT NULL ORDER BY semester_id,id')
    for course_id,semester_id,raw in cursor.fetchall():
        if semester_id is None:continue
        records=c.execute('SELECT name,abbreviation FROM labs WHERE semester_id=?',(semester_id,)).fetchall()
        aliases={room_key(value):room_label(abbreviation or name) for name,abbreviation in records for value in (name,abbreviation) if value}
        data=json.loads(raw);changed=False
        for rooms in data.get('periods',{}).values():
            for index,value in enumerate(rooms):
                if not value:continue
                key=room_key(value)
                if key not in aliases:
                    label=room_label(value)
                    position=c.execute('SELECT COALESCE(MAX(display_order),0)+1 FROM labs WHERE semester_id=?',(semester_id,)).fetchone()[0]
                    name='Sala '+label if label.isdecimal() else label
                    c.execute('INSERT INTO labs(name,abbreviation,capacity,category,semester_id,active,display_order,is_classroom) VALUES(?,?,NULL,NULL,?,?,?,1)',(name,label,semester_id,int(semester_id==active),position))
                    aliases[key]=label
                if value!=aliases[key]:rooms[index]=aliases[key];changed=True
        if changed:c.execute('UPDATE courses SET room_assignments=? WHERE id=?',(json.dumps(data,ensure_ascii=False),course_id))


def validate_space_identifiers(c,name,abbreviation,semester_id,exclude_id=0):
    keys={room_key(name),room_key(abbreviation)}
    for row in c.execute('SELECT id,name,abbreviation FROM labs WHERE semester_id=? AND id<>?',(semester_id,exclude_id)):
        if keys&{room_key(value) for value in row[1:] if value}:
            raise ValueError('Já existe uma sala de aula ou laboratório com essa identificação ou abreviação neste semestre.')


def validate_course_room_choices(c,raw,semester_id):
    aliases={}
    for space in c.execute('SELECT name,abbreviation FROM labs WHERE semester_id=? AND active=1',(semester_id,)):
        for value in space:
            if value:aliases[room_key(value)]=room_label(space[1] or space[0])
    data=json.loads(raw)
    for period,rooms in data.get('periods',{}).items():
        for index,value in enumerate(rooms):
            if value is None:continue
            key=room_key(value)
            if key not in aliases:raise ValueError('Selecione uma sala de aula ou laboratório cadastrado neste semestre.')
            rooms[index]=aliases[key]
    return json.dumps(data,ensure_ascii=False)


def courses_using_space(c,space):
    keys=space_aliases(space)
    return [row for row in c.execute('SELECT id,room_assignments FROM courses WHERE semester_id=?',(space['semester_id'],))
            if any(room_key(value) in keys for rooms in json.loads(row['room_assignments'] or '{}').get('periods',{}).values() for value in rooms if value)]


def update_course_space_labels(c,old,name,abbreviation):
    keys=space_aliases(old);label=room_label(abbreviation or name)
    for course_id,raw in courses_using_space(c,old):
        data=json.loads(raw)
        for rooms in data.get('periods',{}).values():
            for index,value in enumerate(rooms):
                if value and room_key(value) in keys:rooms[index]=label
        c.execute('UPDATE courses SET room_assignments=? WHERE id=?',(json.dumps(data,ensure_ascii=False),course_id))
