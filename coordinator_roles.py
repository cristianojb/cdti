"""Tipo Coordenador derivado dos vínculos de curso em cada semestre."""
import sqlite3

BASE_ROLES=('professor','funcionario')

def ensure_coordination(c):
 previous=c.row_factory;c.row_factory=sqlite3.Row
 try:
  added_id='coordinator_id' not in {r[1] for r in c.execute('PRAGMA table_info(courses)')}
  if added_id:c.execute('ALTER TABLE courses ADD COLUMN coordinator_id INTEGER')
  if 'base_role' not in {r[1] for r in c.execute('PRAGMA table_info(users)')}:c.execute('ALTER TABLE users ADD COLUMN base_role TEXT')
  if 'base_role' not in {r[1] for r in c.execute('PRAGMA table_info(semester_user_profiles)')}:c.execute('ALTER TABLE semester_user_profiles ADD COLUMN base_role TEXT')
  for u in c.execute('SELECT id,role,base_role FROM users').fetchall():
   if u['base_role'] is None:
    prior=c.execute("SELECT role FROM semester_user_profiles WHERE user_id=? AND role IN ('professor','funcionario') ORDER BY semester_id LIMIT 1",(u['id'],)).fetchone()
    base=u['role'] if u['role']!='coordenador' else prior[0] if prior else 'professor'
    c.execute('UPDATE users SET base_role=? WHERE id=?',(base,u['id']))
  c.execute("UPDATE semester_user_profiles SET base_role=CASE WHEN role='coordenador' THEN COALESCE((SELECT base_role FROM users WHERE id=user_id),'professor') ELSE role END WHERE base_role IS NULL")
  if added_id:
   for course in c.execute("SELECT id,coordinator,semester_id FROM courses WHERE coordinator_id IS NULL AND coordinator IS NOT NULL AND trim(coordinator)<>''").fetchall():
    rows=c.execute("SELECT u.id,CASE WHEN u.semester_id=? THEN u.role ELSE COALESCE(p.role,u.role) END AS role,CASE WHEN u.semester_id=? THEN u.name ELSE COALESCE(p.name,u.name) END AS name FROM users u LEFT JOIN semester_user_profiles p ON p.user_id=u.id AND p.semester_id=? WHERE u.base_role IN ('professor','funcionario') AND (u.semester_id=? OR p.user_id IS NOT NULL)",(course['semester_id'],course['semester_id'],course['semester_id'],course['semester_id'])).fetchall()
    matching=[u for u in rows if u['name']==course['coordinator']];preferred=[u for u in matching if u['role']=='coordenador'];matches=preferred if len(preferred)==1 else matching
    if len(matches)==1:c.execute('UPDATE courses SET coordinator_id=? WHERE id=?',(matches[0]['id'],course['id']))
  sync_coordination(c)
 finally:c.row_factory=previous

def sync_coordination(c):
 c.execute("UPDATE users SET base_role=CASE WHEN role='coordenador' THEN 'professor' ELSE role END WHERE base_role IS NULL")
 c.execute("UPDATE users SET role=CASE WHEN EXISTS(SELECT 1 FROM courses WHERE coordinator_id=users.id AND semester_id=users.semester_id) THEN 'coordenador' ELSE base_role END WHERE base_role IN ('professor','funcionario')")
 c.execute("UPDATE semester_user_profiles SET base_role=CASE WHEN role='coordenador' THEN COALESCE((SELECT base_role FROM users WHERE users.id=user_id),'professor') ELSE role END WHERE base_role IS NULL")
 c.execute("UPDATE semester_user_profiles SET role=CASE WHEN EXISTS(SELECT 1 FROM courses WHERE coordinator_id=semester_user_profiles.user_id AND semester_id=semester_user_profiles.semester_id) THEN 'coordenador' ELSE base_role END WHERE base_role IN ('professor','funcionario')")
 # O nome é apenas apresentação; permissões e sincronização usam o ID.
 c.execute("UPDATE courses SET coordinator=COALESCE((SELECT CASE WHEN u.semester_id=courses.semester_id THEN u.name ELSE COALESCE(p.name,u.name) END FROM users u LEFT JOIN semester_user_profiles p ON p.user_id=u.id AND p.semester_id=courses.semester_id WHERE u.id=courses.coordinator_id),coordinator) WHERE coordinator_id IS NOT NULL")
