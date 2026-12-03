"""Tipos de laboratório compartilhados entre os semestres e identificação na consulta."""

import re

DEFAULT_LAB_TYPES = ('Sala ambiente', 'Laboratório geral', 'Laboratório simples')
LAB_COLOR_COLUMNS = frozenset(('labs', 'lab_types'))
INITIAL_TYPE_COLORS = {
    'Sala ambiente': '#00b0f0',
    'Laboratório geral': '#ffffff',
    'Laboratório simples': '#ff5c5c',
}
COLOR_PATTERN = re.compile(r'#[0-9a-fA-F]{6}')
LAB_METADATA_COLUMNS = {'labs': {'abbreviation', 'color', 'display_order','is_classroom','requires_type'}, 'lab_types': {'color','is_classroom'}}


def ensure_lab_types(connection):
    if 'requires_type' not in {row[1] for row in connection.execute('PRAGMA table_info(labs)')}:
        connection.execute('ALTER TABLE labs ADD COLUMN requires_type INTEGER NOT NULL DEFAULT 0 CHECK(requires_type IN (0,1))')
    existing_table = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='lab_types'"
    ).fetchone()
    if not existing_table:
        connection.execute(
            'CREATE TABLE lab_types(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE)'
        )
        existing = connection.execute(
            "SELECT DISTINCT category FROM labs WHERE category IS NOT NULL AND category<>''"
        ).fetchall()
        names = dict.fromkeys((*DEFAULT_LAB_TYPES, *(row[0] for row in existing)))
        connection.executemany('INSERT INTO lab_types(name) VALUES(?)', ((name,) for name in names))
    for table in LAB_COLOR_COLUMNS:
        if 'color' not in {row[1] for row in connection.execute(f'PRAGMA table_info({table})')}:
            connection.execute(f'ALTER TABLE {table} ADD COLUMN color TEXT')
    if 'is_classroom' not in {row[1] for row in connection.execute('PRAGMA table_info(lab_types)')}:
        connection.execute('ALTER TABLE lab_types ADD COLUMN is_classroom INTEGER NOT NULL DEFAULT 0 CHECK(is_classroom IN (0,1))')
        connection.execute("UPDATE lab_types SET is_classroom=1 WHERE name='Sala ambiente'")
    if 'abbreviation' not in {row[1] for row in connection.execute('PRAGMA table_info(labs)')}:
        connection.execute('ALTER TABLE labs ADD COLUMN abbreviation TEXT')
    labs_without_abbreviation = connection.execute(
        "SELECT id,name FROM labs WHERE abbreviation IS NULL OR trim(abbreviation)=''"
    ).fetchall()
    connection.executemany(
        'UPDATE labs SET abbreviation=? WHERE id=?',
        ((default_lab_abbreviation(name), lab_id) for lab_id, name in labs_without_abbreviation),
    )
    connection.executemany(
        'UPDATE lab_types SET color=? WHERE name=? AND color IS NULL',
        ((color, name) for name, color in INITIAL_TYPE_COLORS.items()),
    )


def default_lab_abbreviation(name):
    name = (name or '').strip()
    number = re.search(r'\b\d+$', name)
    return number.group() if number else re.sub(r'^Laboratório\s+', '', name, flags=re.I)


def lab_color(value):
    if not isinstance(value, str) or not COLOR_PATTERN.fullmatch(value):
        raise ValueError('Escolha uma cor válida.')
    return value.lower()


def apply_lab_colors(connection, labs):
    type_colors = dict(connection.execute('SELECT name,color FROM lab_types'))
    for lab in labs:
        color = type_colors.get(lab['category'])
        lab['is_incomplete'] = bool(lab.get('requires_type') and not lab['category'])
        lab['missing_fields'] = ['tipo'] if lab['is_incomplete'] else []
        lab['display_color'] = '#d93025' if lab['is_incomplete'] else color if isinstance(color, str) and COLOR_PATTERN.fullmatch(color) else None
    return labs


def manage_lab_type(store, role, action, record_id, payload):
    if role != 'admin':
        raise PermissionError('Somente o administrador pode gerenciar tipos de laboratório.')
    if action not in ('create', 'view', 'edit', 'delete'):
        raise ValueError('Ação inválida para tipo de laboratório.')

    with store.db() as connection:
        if action != 'view':
            connection.execute('BEGIN IMMEDIATE')
        record = None
        if action != 'create':
            record = connection.execute(
                'SELECT id,name,color,is_classroom FROM lab_types WHERE id=?', (record_id,)
            ).fetchone()
            if not record:
                raise ValueError('Tipo de laboratório não encontrado.')

        if action in ('view', 'delete'):
            lab_count = connection.execute(
                'SELECT count(*) FROM labs WHERE category=?', (record['name'],)
            ).fetchone()[0]
            if action == 'view':
                return {**dict(record), 'lab_count': lab_count}
            if payload.get('confirmed') is not True:
                raise ValueError('Confirme a exclusão antes de continuar.')
            if lab_count:
                raise ValueError('Altere o tipo dos laboratórios vinculados antes de excluir este tipo.')
            connection.execute('DELETE FROM lab_types WHERE id=?', (record_id,))
            return {'ok': True}

        name = payload.get('name')
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
            raise ValueError('Informe um nome com até 120 caracteres.')
        name = name.strip()
        color = lab_color(payload.get('color', record['color'] if record else None))
        is_classroom = payload.get('is_classroom', bool(record['is_classroom']) if record else False)
        if type(is_classroom) is not bool:
            raise ValueError('Informe se o tipo é sala de aula.')
        if any(
            name.casefold() == row['name'].casefold()
            for row in connection.execute('SELECT name FROM lab_types WHERE id<>?', (record_id if record else 0,))
        ):
            raise ValueError('Já existe um tipo de laboratório com esse nome.')

        if action == 'create':
            record_id = connection.execute('INSERT INTO lab_types(name,color,is_classroom) VALUES(?,?,?)', (name,color,int(is_classroom))).lastrowid
        else:
            connection.execute('UPDATE lab_types SET name=?,color=?,is_classroom=? WHERE id=?', (name, color, int(is_classroom), record_id))
            connection.execute('UPDATE labs SET category=? WHERE category=?', (name, record['name']))
        return {'ok': True, 'id': record_id}
