"""Semestre vigente único dos cadastros e semestre fixo das reservas."""

ENTITIES=('users','courses','subjects','labs')
SEMESTER_USER_ROLES=('professor','coordenador','funcionario')
SEMESTER_USER_ROLE_SQL="("+",".join(repr(role) for role in SEMESTER_USER_ROLES)+")"


def ensure_memberships(c):
    active=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    for entity in ENTITIES:
        if 'semester_id' not in {row['name'] for row in c.execute('PRAGMA table_info('+entity+')')}:
            c.execute('ALTER TABLE '+entity+' ADD COLUMN semester_id INTEGER REFERENCES semesters(id)')
        if active:
            condition=" AND role IN "+SEMESTER_USER_ROLE_SQL if entity=='users' else ''
            if c.execute('SELECT 1 FROM '+entity+' WHERE semester_id IS NULL'+condition+' LIMIT 1').fetchone():
                c.execute('UPDATE '+entity+' SET semester_id=? WHERE semester_id IS NULL'+condition,(active['semester_id'],))
    if 'semester_id' not in {row['name'] for row in c.execute('PRAGMA table_info(requests)')}:
        c.execute('ALTER TABLE requests ADD COLUMN semester_id INTEGER REFERENCES semesters(id)')
    if active and c.execute('SELECT 1 FROM requests WHERE semester_id IS NULL LIMIT 1').fetchone():
        c.execute('UPDATE requests SET semester_id=? WHERE semester_id IS NULL',(active['semester_id'],))
    for name,sql in {
        'request_semester_required':"CREATE TRIGGER request_semester_required BEFORE INSERT ON requests WHEN typeof(NEW.semester_id)<>'integer' OR NOT EXISTS(SELECT 1 FROM semesters WHERE id=NEW.semester_id) BEGIN SELECT RAISE(ABORT,'Reserva precisa de um único semestre válido.'); END",
        'request_semester_fixed':"CREATE TRIGGER request_semester_fixed BEFORE UPDATE OF semester_id ON requests WHEN OLD.semester_id IS NOT NULL AND NEW.semester_id IS NOT OLD.semester_id BEGIN SELECT RAISE(ABORT,'O semestre da reserva não pode ser alterado.'); END",
    }.items():
        if not c.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?",(name,)).fetchone():c.execute(sql)


def active_semester_id(c):
    row=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    if not row:raise ValueError('Defina o semestre em exercício antes de criar cadastros.')
    return row['semester_id']
