"""Abreviações dos usuários."""

def user_abbreviation(name):
    words = name.split()
    return ' '.join([words[0], words[-1]]) if len(words) > 1 else ' '.join(words)


def ensure_user_metadata(c):
    if 'abbreviation' not in {row['name'] for row in c.execute('PRAGMA table_info(users)')}:
        c.execute('ALTER TABLE users ADD COLUMN abbreviation TEXT')
    for row in c.execute("SELECT id,name,role FROM users WHERE abbreviation IS NULL OR trim(abbreviation)=''").fetchall():
        c.execute('UPDATE users SET abbreviation=? WHERE id=?', ('ADM' if row['role']=='admin' else user_abbreviation(row['name']), row['id']))

    c.execute("UPDATE users SET abbreviation='ADM' WHERE role='admin' AND (abbreviation IS NULL OR abbreviation<>'ADM')")
