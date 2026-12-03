"""Ordem compartilhada pelas listas e grades de laboratórios."""
import re
import unicodedata


def ordered_labs(rows):
    def order_key(row):
        name = unicodedata.normalize('NFKD', row['name'].casefold())
        name = ''.join(char for char in name if not unicodedata.combining(char))
        natural_name = [int(part) if i % 2 else part
                        for i, part in enumerate(re.split(r'(\d+)', name))]
        position = row['display_order']
        return position is None, position or 0, natural_name, row['id']

    return sorted(rows, key=order_key)


def save_lab_order(connection, labs):
    connection.executemany(
        'UPDATE labs SET display_order=? WHERE id=?',
        ((position, lab['id']) for position, lab in enumerate(labs, 1)),
    )


def ensure_lab_order(connection):
    if 'display_order' not in {row[1] for row in connection.execute('PRAGMA table_info(labs)')}:
        connection.execute('ALTER TABLE labs ADD COLUMN display_order INTEGER')
    scopes = connection.execute(
        'SELECT DISTINCT semester_id FROM labs WHERE display_order IS NULL'
    ).fetchall()
    for (semester_id,) in scopes:
        rows = (dict(zip(('id', 'name', 'display_order'), row)) for row in connection.execute(
            'SELECT id,name,display_order FROM labs WHERE semester_id IS ?', (semester_id,)
        ))
        save_lab_order(connection, ordered_labs(rows))
