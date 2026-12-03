"""Períodos acadêmicos e limites oficiais das reservas."""
from datetime import date
import json
from semester_timetable import get_timetable,change_timetable


def ensure_semesters(c):
    c.execute('CREATE TABLE IF NOT EXISTS semesters(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,year INTEGER NOT NULL,semester INTEGER NOT NULL CHECK(semester IN (1,2)),start TEXT NOT NULL,end TEXT NOT NULL,UNIQUE(year,semester))')
    c.execute('CREATE TABLE IF NOT EXISTS semester_selection(id INTEGER PRIMARY KEY CHECK(id=1),semester_id INTEGER NOT NULL)')
    current=c.execute('SELECT start,end FROM settings LIMIT 1').fetchone()
    if current and not c.execute('SELECT 1 FROM semesters LIMIT 1').fetchone():
        start=date.fromisoformat(current['start'])
        term=1 if start.month<=6 else 2
        c.execute('INSERT INTO semesters(name,year,semester,start,end) VALUES(?,?,?,?,?)',(f'{start.year}S{term}',start.year,term,current['start'],current['end']))
    if c.execute("SELECT 1 FROM semesters WHERE name<>CAST(year AS TEXT)||'S'||CAST(semester AS TEXT) LIMIT 1").fetchone():
        c.execute("UPDATE semesters SET name=CAST(year AS TEXT)||'S'||CAST(semester AS TEXT) WHERE name<>CAST(year AS TEXT)||'S'||CAST(semester AS TEXT)")
    if current and not c.execute('SELECT 1 FROM semester_selection WHERE id=1').fetchone():
        matching=c.execute('SELECT id FROM semesters WHERE start=? AND end=? ORDER BY id DESC LIMIT 1',(current['start'],current['end'])).fetchone()
        if matching:c.execute('INSERT INTO semester_selection(id,semester_id) VALUES(1,?)',(matching['id'],))


def activate_semester(store,uid,rid):
    if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode definir o semestre das reservas.')
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute('SELECT * FROM semesters WHERE id=?',(rid,)).fetchone()
        if not row:raise ValueError('Semestre não encontrado.')
        from semester_clone import snapshot_current_profiles
        snapshot_current_profiles(c)
        from semester_membership import SEMESTER_USER_ROLE_SQL
        c.execute("UPDATE users SET semester_id=?,name=(SELECT name FROM semester_user_profiles WHERE semester_id=? AND user_id=users.id),abbreviation=(SELECT abbreviation FROM semester_user_profiles WHERE semester_id=? AND user_id=users.id),role=(SELECT role FROM semester_user_profiles WHERE semester_id=? AND user_id=users.id),base_role=(SELECT base_role FROM semester_user_profiles WHERE semester_id=? AND user_id=users.id) WHERE role IN "+SEMESTER_USER_ROLE_SQL+" AND id IN (SELECT user_id FROM semester_user_profiles WHERE semester_id=?)",(rid,rid,rid,rid,rid,rid))
        c.execute('UPDATE settings SET start=?,end=?',(row['start'],row['end']))
        c.execute('INSERT OR REPLACE INTO semester_selection(id,semester_id) VALUES(1,?)',(rid,))
        from semester_activity import refresh_activity
        from coordinator_roles import sync_coordination
        sync_coordination(c)
        refresh_activity(c)
    return {'ok':True}


def delete_semester(store, uid, payload):
    if store.user(uid)['role'] != 'admin':
        raise PermissionError('Somente o administrador pode excluir semestres.')
    if payload.get('confirmed') is not True:
        raise ValueError('Confirme a exclusão definitiva dos dados do semestre.')
    semester_id = int(payload['id'])
    with store.db() as connection:
        connection.execute('BEGIN IMMEDIATE')
        if not connection.execute('SELECT 1 FROM semesters WHERE id=?', (semester_id,)).fetchone():
            raise ValueError('Semestre não encontrado.')
        current = connection.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()[0]
        if semester_id == current:
            raise ValueError('Coloque outro semestre em exercício antes de excluir este semestre.')
        users = connection.execute(
            "SELECT id FROM users WHERE role NOT IN ('admin','tecnico') AND (semester_id=? OR id IN (SELECT user_id FROM semester_user_profiles WHERE semester_id=?))",
            (semester_id, semester_id),
        ).fetchall()
        connection.execute('DELETE FROM requests WHERE semester_id=?', (semester_id,))
        for entity in ('subjects', 'labs', 'courses'):
            connection.execute('DELETE FROM '+entity+' WHERE semester_id=?', (semester_id,))
        connection.execute('DELETE FROM semester_user_profiles WHERE semester_id=?', (semester_id,))
        deleted_users = []
        for (user_id,) in users:
            user = connection.execute('SELECT semester_id FROM users WHERE id=?', (user_id,)).fetchone()
            other = connection.execute('SELECT semester_id,name,abbreviation,role,base_role FROM semester_user_profiles WHERE user_id=? ORDER BY semester_id DESC LIMIT 1', (user_id,)).fetchone()
            shared = connection.execute(
                'SELECT semester_id FROM subjects WHERE professor=? UNION SELECT semester_id FROM requests WHERE owner=? OR requested_by=? LIMIT 1',
                (user_id, user_id, user_id),
            ).fetchone()
            if user[0] != semester_id:
                continue
            if other:
                connection.execute('UPDATE users SET semester_id=?,name=?,abbreviation=?,role=?,base_role=? WHERE id=?', (*other, user_id))
            elif shared:
                connection.execute('UPDATE users SET semester_id=? WHERE id=?', (shared[0], user_id))
            elif not shared:
                connection.execute('DELETE FROM users WHERE id=?', (user_id,))
                deleted_users.append(user_id)
        connection.execute('DELETE FROM record_identifiers WHERE semester_id=?', (semester_id,))
        connection.execute('DELETE FROM semesters WHERE id=?', (semester_id,))
        from semester_activity import refresh_activity
        from coordinator_roles import sync_coordination
        sync_coordination(connection)
        refresh_activity(connection)
    return {'ok': True, 'deleted_users': deleted_users}


def create_semester(store,uid,p):
    if p.get('confirmed') is not True:raise ValueError('Confirme a criação do semestre e a cópia dos cadastros e reservas semanais.')
    return save_semester(store,uid,p)


def edit_semester(store,uid,p):
    if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode editar semestres.')
    if p.get('confirmed') is not True:raise ValueError('Confirme que deseja salvar as alterações.')
    with store.db() as c:
        rid=int(p['id'])
        row=c.execute('SELECT year,semester FROM semesters WHERE id=?',(rid,)).fetchone()
        if not row:raise ValueError('Semestre não encontrado.')
        if any(key in p and str(p[key])!=str(row[key]) for key in ['year','semester']):raise ValueError('Não é permitido alterar o ano ou o semestre de um cadastro existente.')
        return save_semester(store,uid,{**p,'year':row['year'],'semester':row['semester']},rid)


def save_semester(store,uid,p,rid=None):
    if store.user(uid)['role']!='admin':raise PermissionError('Apenas o administrador pode cadastrar semestres.')
    try:
        year=int(str(p.get('year','')))
        term=int(str(p.get('semester','')))
        start=date.fromisoformat(p.get('start',''))
        end=date.fromisoformat(p.get('end',''))
    except (ValueError,TypeError):raise ValueError('Preencha o ano, o semestre e as datas corretamente.')
    if not 1900<=year<=9999 or term not in (1,2):raise ValueError('Informe um ano válido e o semestre 1 ou 2.')
    if start>end or (end-start).days>366:raise ValueError('A data final deve ser igual ou posterior à inicial, com intervalo máximo de um ano.')
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        ensure_semesters(c)
        if c.execute('SELECT 1 FROM semesters WHERE year=? AND semester=? AND id<>?',(year,term,rid or 0)).fetchone():raise ValueError('Já existe um cadastro para esse ano e semestre.')
        values=(f'{year}S{term}',year,term,start.isoformat(),end.isoformat())
        if rid is None:
            from semester_membership import ensure_memberships,active_semester_id
            ensure_memberships(c)
            source_id=active_semester_id(c)
            if p.get('source_semester_id')!=source_id:raise ValueError('O semestre em exercício mudou. Reabra o formulário e confira a origem da cópia.')
            rid=c.execute('INSERT INTO semesters(name,year,semester,start,end) VALUES(?,?,?,?,?)',values).lastrowid
            c.execute('UPDATE semesters SET timetable=? WHERE id=?',(json.dumps(get_timetable(c,source_id),ensure_ascii=False),rid))
            from semester_clone import clone_semester
            copied=clone_semester(c,source_id,rid,start,end)
            active=True
        else:
            if not c.execute('SELECT 1 FROM semesters WHERE id=?',(rid,)).fetchone():raise ValueError('Semestre não encontrado.')
            c.execute('UPDATE semesters SET start=?,end=? WHERE id=?',(start.isoformat(),end.isoformat(),rid))
            active=bool(c.execute('SELECT 1 FROM semester_selection WHERE semester_id=?',(rid,)).fetchone())
        consequences={}
        if 'timetable' in p:
            consequences=change_timetable(c,rid,p['timetable'],p.get('confirm_timetable_changes'),uid)
        if active:
            c.execute('UPDATE settings SET start=?,end=?',(start.isoformat(),end.isoformat()))
            c.execute('INSERT OR REPLACE INTO semester_selection(id,semester_id) VALUES(1,?)',(rid,))
        from semester_activity import refresh_activity
        from coordinator_roles import sync_coordination
        sync_coordination(c)
        refresh_activity(c)
    return {'ok':True,'id':rid,**consequences,**({'copied':copied} if 'copied' in locals() else {})}
