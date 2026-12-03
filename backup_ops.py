"""Backup completo em SQLite, com validação antes da restauração."""
import sqlite3,tempfile
from pathlib import Path
from contextlib import closing
from datetime import datetime,date
from lab_types import LAB_METADATA_COLUMNS,ensure_lab_types
from lab_order import ensure_lab_order
from course_rooms import ensure_course_rooms
from semester_timetable import ensure_timetables
from space_registry import ensure_space_registry

MAX_BACKUP_SIZE=20*1024*1024

def export_backup(store):
    with store._lock,tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'backup.db'
        with store.db() as source,closing(sqlite3.connect(path)) as target:source.backup(target)
        from password_vault import export_vault_key
        with closing(sqlite3.connect(path)) as target:export_vault_key(store,target)
        return path.read_bytes()

def restore_backup(store,data,backup_current):
    if not isinstance(data,bytes) or not data.startswith(b'SQLite format 3\x00') or len(data)>MAX_BACKUP_SIZE:raise ValueError('Arquivo de backup inválido ou maior que 20 MB.')
    with store._lock,tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'restore.db';path.write_bytes(data)
        try:
            with closing(sqlite3.connect(path)) as source:
                if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('O arquivo de backup está corrompido.')
                with store.db() as current:
                    tables=[r[0] for r in current.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
                    migrate_identifiers=False
                    for table in tables:
                        if not source.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                            if table=='record_identifiers':migrate_identifiers=True;continue
                            if table in ('lab_types','password_vault'):continue
                            raise ValueError('O arquivo não é um backup completo deste sistema.')
                        quoted='"'+table.replace('"','""')+'"'
                        expected={r[1] for r in current.execute('PRAGMA table_info('+quoted+')')}
                        actual={r[1] for r in source.execute('PRAGMA table_info('+quoted+')')}
                        missing=expected-actual
                        compatible_columns={'password_vault':{'notes'},'users':{'base_role','batch_pending'},'semester_user_profiles':{'base_role'},'courses':{'room_assignments','coordinator_id'},'semesters':{'timetable'},'subjects':{'schedule_status','batch_created'},'requests':{'slot_snapshot','programs_notes'}}.get(table,LAB_METADATA_COLUMNS.get(table,set()))
                        if not missing<=compatible_columns:raise ValueError('Backup incompatível com esta versão do sistema.')
                    if migrate_identifiers:
                        from semester_identifiers import ensure_identifiers
                        source.row_factory=sqlite3.Row
                        ensure_identifiers(source)
                        source.commit();source.row_factory=None
                    from password_vault import read_backup_key
                    recovery_key=read_backup_key(source)
                    ensure_lab_types(source)
                    ensure_lab_order(source)
                    ensure_course_rooms(source)
                    ensure_timetables(source)
                    ensure_space_registry(source)
                    from coordinator_roles import ensure_coordination
                    ensure_coordination(source)
                    from request_notes import ensure_request_notes
                    ensure_request_notes(source)
                    from batch_completion import ensure_batch_metadata
                    ensure_batch_metadata(source)
                    source.commit()
                    for name, in current.execute("SELECT name FROM sqlite_master WHERE type='trigger'"):
                        if not source.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?",(name,)).fetchone():raise ValueError('Backup incompatível: faltam regras de integridade do sistema.')
                if source.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0]!=1 or source.execute('SELECT count(*) FROM settings').fetchone()[0]!=1:raise ValueError('Backup sem administrador ou configuração válida.')
                selected=source.execute('SELECT semesters.start,semesters.end FROM semester_selection JOIN semesters ON semesters.id=semester_selection.semester_id WHERE semester_selection.id=1').fetchone()
                settings=source.execute('SELECT start,end FROM settings WHERE id=1').fetchone()
                if not selected or source.execute('SELECT count(*) FROM semester_selection').fetchone()[0]!=1 or settings!=selected:raise ValueError('Backup sem um semestre em exercício válido ou com configuração incompatível.')
                if date.fromisoformat(selected[0])>date.fromisoformat(selected[1]):raise ValueError('Backup com datas inválidas para o semestre em exercício.')
                safety=None
                if backup_current:
                    directory=Path(store.path).parent/'backups';directory.mkdir(exist_ok=True)
                    target=directory/('antes-restauracao-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.cdti-backup')
                    target.write_bytes(export_backup(store));safety=str(target)
                from password_vault import key_path,write_key
                old_key=key_path(store).read_bytes() if key_path(store).exists() else None
                try:
                    if recovery_key:write_key(store,recovery_key)
                    with closing(sqlite3.connect(store.path)) as destination:source.backup(destination)
                except Exception:
                    if recovery_key:
                        if old_key:write_key(store,old_key)
                        else:key_path(store).unlink(missing_ok=True)
                    raise
                return safety
        except sqlite3.DatabaseError as error:raise ValueError('Não foi possível validar ou restaurar o arquivo de backup.') from error
