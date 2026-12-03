"""Permanent public numbers per entity/semester, independent of relational keys."""
ENTITIES=('users','courses','subjects','labs','requests')


def _assign(c,entity,scope,record_id):
    if scope is None:return
    c.execute('INSERT OR IGNORE INTO record_identifiers(entity,semester_id,record_id,number) SELECT ?,?,?,(SELECT COALESCE(MAX(number),0)+1 FROM record_identifiers WHERE entity=? AND semester_id=?) WHERE NOT EXISTS(SELECT 1 FROM record_identifiers WHERE entity=? AND semester_id=? AND record_id=?)',(entity,scope,record_id,entity,scope,entity,scope,record_id))


def ensure_identifiers(c):
    c.execute('CREATE TABLE IF NOT EXISTS record_identifiers(entity TEXT NOT NULL,semester_id INTEGER NOT NULL,record_id INTEGER NOT NULL,number INTEGER NOT NULL CHECK(number>0),PRIMARY KEY(entity,semester_id,record_id),UNIQUE(entity,semester_id,number))')
    for entity in ENTITIES:
        fields='id,semester_id,role' if entity=='users' else 'id,semester_id'
        for row in c.execute('SELECT '+fields+' FROM '+entity+' ORDER BY id').fetchall():
            scope=0 if entity=='users' and row['role'] in ['admin','tecnico'] else row['semester_id']
            _assign(c,entity,scope,row['id'])
    for row in c.execute('SELECT semester_id,user_id FROM semester_user_profiles ORDER BY semester_id,user_id').fetchall():_assign(c,'users',row['semester_id'],row['user_id'])
    for table in (*ENTITIES,'semester_user_profiles'):
        entity='users' if table=='semester_user_profiles' else table
        scope="CASE WHEN NEW.role IN ('admin','tecnico') THEN 0 ELSE NEW.semester_id END" if table=='users' else 'NEW.semester_id'
        record='NEW.user_id' if table=='semester_user_profiles' else 'NEW.id'
        for event,operation in [('insert','INSERT'),('update','UPDATE OF semester_id,role' if table=='users' else 'UPDATE OF semester_id,user_id' if table=='semester_user_profiles' else 'UPDATE OF semester_id')]:
            c.execute(f"CREATE TRIGGER IF NOT EXISTS identifier_{table}_{event} AFTER {operation} ON {table} WHEN ({scope}) IS NOT NULL BEGIN INSERT OR IGNORE INTO record_identifiers(entity,semester_id,record_id,number) SELECT '{entity}',({scope}),{record},(SELECT COALESCE(MAX(number),0)+1 FROM record_identifiers WHERE entity='{entity}' AND semester_id=({scope})) WHERE NOT EXISTS(SELECT 1 FROM record_identifiers WHERE entity='{entity}' AND semester_id=({scope}) AND record_id={record}); END")
        if table in ('courses','subjects','labs'):
            # These tables can reuse SQLite keys after deletion. Retire the
            # public number under a negative key so its number stays reserved.
            c.execute(f"CREATE TRIGGER IF NOT EXISTS identifier_{table}_delete AFTER DELETE ON {table} BEGIN UPDATE record_identifiers SET record_id=-number WHERE entity='{entity}' AND record_id=OLD.id; END")


def display_id(c,entity,record_id,semester_id):
    row=c.execute('SELECT number FROM record_identifiers WHERE entity=? AND semester_id=? AND record_id=?',(entity,semester_id,record_id)).fetchone()
    if not row:raise ValueError('Identificação do cadastro não encontrada para este semestre.')
    return ('T' if entity=='users' and semester_id==0 else '')+str(row['number'])


def decorate(c,entity,record,semester_id=None):
    record=dict(record)
    scope=semester_id if semester_id is not None else record.get('semester_id')
    if entity=='users' and record.get('role') in ['admin','tecnico']:scope=0
    record['display_id']=display_id(c,entity,record['id'],scope)
    return record
