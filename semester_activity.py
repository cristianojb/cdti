"""Atividade e isolamento dos registros do semestre em exercício."""
TABLES=('users','courses','subjects','labs','requests','semester_user_profiles')


def ensure_activity(c):
    for table in TABLES:
        if 'active' not in {row['name'] for row in c.execute('PRAGMA table_info('+table+')')}:
            c.execute('ALTER TABLE '+table+' ADD COLUMN active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))')
    refresh_activity(c)


def refresh_activity(c):
    selection=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    if not selection:return
    semester_id=selection['semester_id']
    for table in TABLES:
        expression="CASE WHEN role IN ('admin','tecnico') THEN 1 WHEN semester_id=? THEN 1 ELSE 0 END" if table=='users' else 'CASE WHEN semester_id=? THEN 1 ELSE 0 END'
        c.execute('UPDATE '+table+' SET active='+expression,(semester_id,))


def require_current_record(c,table,rid):
    if table not in ['users','courses','subjects','labs','requests']:raise ValueError('Cadastro inválido.')
    row=c.execute('SELECT * FROM '+table+' WHERE id=?',(rid,)).fetchone()
    if not row:raise ValueError('Registro não encontrado.')
    if table=='users' and row['role'] in ['admin','tecnico']:return row
    selection=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    if not selection or row['semester_id']!=selection['semester_id'] or not row['active']:raise PermissionError('Registro inativo. Dados de outros semestres estão disponíveis somente em Consultar semestre, sem alterações.')
    return row
