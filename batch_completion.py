"""Pendências dos cadastros acadêmicos importados, sem afetar os antigos."""
import json


def ensure_batch_metadata(c):
    for table, field in (('users', 'batch_pending'), ('subjects', 'batch_created')):
        if field not in {row[1] for row in c.execute('PRAGMA table_info('+table+')')}:
            c.execute('ALTER TABLE '+table+' ADD COLUMN '+field+' INTEGER NOT NULL DEFAULT 0')


def completion_metadata(entity, row):
    result = dict(row)
    missing = []
    if entity == 'users':
        pending = result.get('batch_pending', 0)
        if pending & 1: missing.append('tipo de usuário')
        if pending & 2: missing.append('senha')
    elif entity == 'subjects' and result.get('batch_created'):
        if not result.get('professor'): missing.append('professor')
        try: schedules = json.loads(result.get('schedules') or '[]')
        except (ValueError, TypeError): schedules = []
        if not schedules or any(not schedule.get('slots') for schedule in schedules): missing.append('dias e tempos de aula')
        for field, label in [('name','nome'),('abbreviation','abreviação'),('course','curso'),('semester','semestre/ano'),('period','período')]:
            if not result.get(field): missing.append(label)
    result.update(is_incomplete=bool(missing), missing_fields=missing)
    return result


def require_complete(entity, row, error_type=ValueError):
    result = completion_metadata(entity, row)
    if result['is_incomplete']:
        label = 'Este usuário' if entity == 'users' else 'Esta disciplina'
        raise error_type(label+' foi importado em lote e precisa ter o cadastro completado para ser utilizado. Falta preencher: '+', '.join(result['missing_fields'])+'. Procure o administrador ou técnico.')
    return result


def require_complete_user(c, uid):
    row = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if row: require_complete('users', row)
