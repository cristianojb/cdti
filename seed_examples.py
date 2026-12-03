"""Adiciona exemplos identificados, sem substituir os dados da instalação."""
import json
import sqlite3
from datetime import date, timedelta, datetime
from pathlib import Path
from app import Store, ROOT


def seed(path=ROOT / 'cdti.db'):
    store = Store(path)
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        original_users = [tuple(r) for r in c.execute('SELECT * FROM users ORDER BY id')]
        original_requests = {r['id']: tuple(r) for r in c.execute('SELECT * FROM requests')}
        professor = c.execute("SELECT id FROM users WHERE login='professor'").fetchone()
        if not professor:
            raise ValueError('Conta demonstrativa professor não encontrada.')
        uid = professor['id']
        semester = c.execute('SELECT * FROM settings WHERE id=1').fetchone()
        start, end = date.fromisoformat(semester['start']), date.fromisoformat(semester['end'])
        days = [start + timedelta(days=i) for i in range((end-start).days+1)]
        subjects = [dict(r) for r in c.execute('SELECT * FROM subjects WHERE professor=? ORDER BY id', (uid,))]
        labs = [r['id'] for r in c.execute('SELECT id FROM labs WHERE is_classroom=0 ORDER BY id')]
        if not subjects or not labs:
            raise ValueError('É necessário ter disciplina e laboratório cadastrados.')
        # Backup consistente antes de qualquer inserção; não expõe hashes no relatório.
        backup_dir = ROOT / 'backups'
        backup_dir.mkdir(exist_ok=True)
        backup_path = backup_dir / ('antes-exemplos-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.db')
        with sqlite3.connect(path) as source, sqlite3.connect(backup_path) as target:
            source.backup(target)
        inserted, skipped = [], []
        for status in ['Pendente', 'Aprovada']:
            for i, kind in enumerate(['semanal', 'pontual', 'avulsa']):
                subject = subjects[i % len(subjects)] if kind != 'avulsa' else None
                label = {'semanal': 'Uso semanal', 'pontual': 'Aula prática pontual', 'avulsa': 'Oficina de ferramentas digitais'}[kind]
                title = '[DEMONSTRAÇÃO] ' + label + ' — ' + status
                if subject:
                    title += ' · ' + subject['name']
                if c.execute('SELECT id FROM requests WHERE owner=? AND title=?', (uid, title)).fetchone():
                    skipped.append(title)
                    continue
                matching = [d.isoformat() for d in days if subject is None or d.weekday() == subject['weekday']]
                future = [d for d in matching if d >= date.today().isoformat()]
                dates = matching if kind == 'semanal' else (future or matching)[:2]
                if not dates:
                    raise ValueError('Sem datas compatíveis com o semestre.')
                slots = json.loads(subject['slots']) if subject else [10, 11]
                lab = None
                if status == 'Aprovada':
                    for candidate in labs:
                        conflict = any(
                            set(dates) & set(json.loads(r['dates'])) and set(slots) & set(json.loads(r['slots']))
                            for r in c.execute("SELECT dates,slots FROM requests WHERE status='Aprovada' AND lab=?", (candidate,))
                        )
                        if not conflict:
                            lab = candidate
                            break
                    if lab is None:
                        raise ValueError('Não há laboratório livre para o exemplo; nenhuma inserção será salva.')
                cursor = c.execute('INSERT INTO requests(owner,kind,title,subject,dates,slots,status,lab) VALUES(?,?,?,?,?,?,?,?)',
                    (uid, kind, title, subject['id'] if subject else None, json.dumps(dates), json.dumps(slots), status, lab))
                inserted.append({'id': cursor.lastrowid, 'kind': kind, 'status': status, 'lab': lab})
        assert original_users == [tuple(r) for r in c.execute('SELECT * FROM users ORDER BY id')], 'Usuários alterados'
        for rid, original in original_requests.items():
            assert original == tuple(c.execute('SELECT * FROM requests WHERE id=?', (rid,)).fetchone()), 'Registro existente alterado'
    return {'inserted': inserted, 'skipped': len(skipped), 'preserved_existing_requests': len(original_requests), 'users_unchanged': True}


if __name__ == '__main__':
    print(json.dumps(seed(), ensure_ascii=False))
