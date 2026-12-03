"""Limpeza autorizada dos exemplos antigos; mantém os registros importados."""
import sqlite3,json,argparse
from contextlib import closing
from pathlib import Path
from datetime import datetime

def clean(path):
    c=sqlite3.connect(path);c.row_factory=sqlite3.Row
    try:
        with c:
            c.execute('BEGIN IMMEDIATE')
            imported_users={r[0] for r in c.execute("SELECT record_id FROM import_sources WHERE entity='users'")}
            imported_subjects={r[0] for r in c.execute("SELECT record_id FROM import_sources WHERE entity='subjects'")}
            protected={r['id']:dict(r) for r in c.execute('SELECT * FROM users') if r['id'] in imported_users or r['role'] in ['admin','tecnico']}
            old_users=[r['id'] for r in c.execute('SELECT * FROM users') if r['id'] not in protected]
            old_subjects=[r['id'] for r in c.execute('SELECT * FROM subjects') if r['id'] not in imported_subjects]
            requests=[r['id'] for r in c.execute('SELECT * FROM requests') if r['owner'] in old_users]
            # Restrito aos exemplos que o usuário revisou e autorizou remover.
            if old_users and set(old_users)!={3,4}:raise ValueError('Há outros usuários antigos; revise antes de excluir.')
            if old_subjects and set(old_subjects)!={1,2,3}:raise ValueError('Há outras disciplinas antigas; revise antes de excluir.')
            if set(requests)-set(range(1,9)):raise ValueError('Há novos pedidos antigos ainda não revisados.')
            original_subjects={r['id']:dict(r) for r in c.execute('SELECT * FROM subjects') if r['id'] in imported_subjects}
            preserved_requests={r['id']:dict(r) for r in c.execute('SELECT * FROM requests') if r['id'] not in requests}
            mapping=c.execute("SELECT record_id FROM import_sources WHERE entity='courses' AND source_key='ads'").fetchone()
            old_ads=mapping['record_id'];new_ads=old_ads;moved=0
            if old_ads==1:
                course=c.execute('SELECT * FROM courses WHERE id=1').fetchone()
                new_ads=c.execute('INSERT INTO courses(name,coordinator) VALUES(?,?)',(course['name'],course['coordinator'])).lastrowid
                for subject_id in imported_subjects:
                    moved+=c.execute('UPDATE subjects SET course=? WHERE id=? AND course=?',(new_ads,subject_id,old_ads)).rowcount
                c.execute("UPDATE import_sources SET record_id=? WHERE entity='courses' AND source_key='ads'",(new_ads,))
            for rid in requests:c.execute('DELETE FROM requests WHERE id=?',(rid,))
            for sid in old_subjects:
                if c.execute('SELECT id FROM requests WHERE subject=?',(sid,)).fetchone():raise ValueError('Disciplina antiga ainda possui pedidos que não foram autorizados para exclusão.')
                c.execute('DELETE FROM subjects WHERE id=?',(sid,))
            imported_courses={r[0] for r in c.execute("SELECT record_id FROM import_sources WHERE entity='courses'")}
            old_courses=[r[0] for r in c.execute('SELECT id FROM courses') if r[0] not in imported_courses]
            if set(old_courses)-{1,2}:raise ValueError('Há outros cursos antigos; revise antes de excluir.')
            for cid in old_courses:
                if c.execute('SELECT id FROM subjects WHERE course=?',(cid,)).fetchone():raise ValueError('Curso ainda vinculado a disciplinas.')
                c.execute('DELETE FROM courses WHERE id=?',(cid,))
            for uid in old_users:
                if c.execute('SELECT id FROM subjects WHERE professor=?',(uid,)).fetchone() or c.execute('SELECT id FROM requests WHERE owner=?',(uid,)).fetchone():raise ValueError('Usuário ainda vinculado a dados que devem ser mantidos.')
                c.execute('DELETE FROM users WHERE id=?',(uid,))
            for uid,old in protected.items():assert dict(c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())==old
            for sid,old in original_subjects.items():
                expected={**old,'course':new_ads} if old['course']==old_ads else old
                assert dict(c.execute('SELECT * FROM subjects WHERE id=?',(sid,)).fetchone())==expected
            for rid,old in preserved_requests.items():assert dict(c.execute('SELECT * FROM requests WHERE id=?',(rid,)).fetchone())==old
            assert not c.execute('SELECT s.id FROM subjects s LEFT JOIN courses c ON c.id=s.course WHERE c.id IS NULL').fetchone()
            assert not c.execute('SELECT s.id FROM subjects s LEFT JOIN users u ON u.id=s.professor WHERE s.professor IS NOT NULL AND u.id IS NULL').fetchone()
            return {'removed_requests':len(requests),'removed_users':len(old_users),'removed_subjects':len(old_subjects),'removed_courses':len(old_courses),'new_ads_id':new_ads,'transferred_subjects':moved,'totals':{table:c.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ['users','courses','subjects','requests']}}
    finally:c.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--database',default='cdti.db');p.add_argument('--apply',action='store_true');args=p.parse_args()
    if not args.apply:raise SystemExit('Use --apply somente após autorização para remover os exemplos e seus pedidos.')
    path=Path(args.database).resolve();backup=path.parent/'backups'/('antes-limpeza-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.db');backup.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(path)) as source,closing(sqlite3.connect(backup)) as target:source.backup(target)
    print(json.dumps(clean(path),ensure_ascii=False))
