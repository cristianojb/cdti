"""Separa metadados de turma sem mudar IDs, vínculos ou horários."""
import re

ABBREVIATION_LIMIT=28

def subject_abbreviation(name):
    words=name.split()
    if not words:raise ValueError('Informe o nome da disciplina.')
    roman=words[-1] if len(words)>1 and words[-1].isupper() and re.fullmatch(r'(?=[MDCLXVI]+$)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})',words[-1]) else ''
    meaningful=words[:-1] if roman else words
    suffix=(' '+roman) if roman else ''
    small_words={'a','as','o','os','e','de','d','da','das','do','dos','em','para','por','com','à','às','ao','aos','na','no','nas','nos'}
    middle=meaningful[1:-1]
    last=meaningful[-1]
    def render(middle_words,last_word,compact=False):
        if len(meaningful)==1:return meaningful[0]+suffix
        initials=[word.rstrip('.') if word.casefold().strip('.') in small_words else word[0]+'.' for word in middle_words]
        return meaningful[0]+' '+(''.join(initials) if compact else ' '.join(initials))+(' ' if initials else '')+last_word+suffix
    abbreviation=render(middle,last)
    if len(abbreviation)>ABBREVIATION_LIMIT:
        middle=[word for word in middle if word.casefold().strip('.') not in small_words]
        abbreviation=render(middle,last)
    if len(abbreviation)>ABBREVIATION_LIMIT:
        abbreviation=render(middle,last[:4]+'.')
    if len(abbreviation)>ABBREVIATION_LIMIT:
        abbreviation=render(middle,last[:3]+'.')
    if len(abbreviation)>ABBREVIATION_LIMIT:
        abbreviation=render(middle,last[:3]+'.',compact=True)
    if len(abbreviation)>ABBREVIATION_LIMIT:
        raise ValueError('A abreviação não cabe em 28 caracteres mantendo a primeira palavra. Ajuste o nome da disciplina.')
    return abbreviation

def normalize_semester(value):
    if value is None or not str(value).strip():return None
    match=re.fullmatch(r'([1-6])(?:\s*[º°]\s*(?:semestre|ano))?',str(value).strip(),re.IGNORECASE)
    if not match:raise ValueError('Semestre/Ano deve ser um número de 1 a 6.')
    return match.group(1)

def ensure_subject_metadata(c):
    columns={r['name'] for r in c.execute('PRAGMA table_info(subjects)')}
    if 'abbreviation' not in columns:c.execute('ALTER TABLE subjects ADD COLUMN abbreviation TEXT CHECK(abbreviation IS NULL OR length(abbreviation)<=28)')
    for field in ['semester','period']:
        if field not in columns:c.execute('ALTER TABLE subjects ADD COLUMN '+field+' TEXT')
    for row in c.execute('SELECT id,name,semester,period FROM subjects').fetchall():
        match=re.fullmatch(r'(.+?)\s+—\s+(\d+\s*[º°]\s*(?:semestre|ano))\s*·\s*(Manhã|Tarde|Noite|Integral)',row['name'])
        if match:
            name,semester,period=match.groups()
            c.execute('UPDATE subjects SET name=?,semester=?,period=? WHERE id=?',(name,row['semester'] or semester,row['period'] or period,row['id']))
    for row in c.execute('SELECT id,semester FROM subjects WHERE semester IS NOT NULL').fetchall():
        normalized=normalize_semester(row['semester'])
        if normalized!=row['semester']:c.execute('UPDATE subjects SET semester=? WHERE id=?',(normalized,row['id']))
    for row in c.execute("SELECT id,name FROM subjects WHERE abbreviation IS NULL OR trim(abbreviation)='' ").fetchall():
        c.execute('UPDATE subjects SET abbreviation=? WHERE id=?',(subject_abbreviation(row['name']),row['id']))
    c.execute("CREATE TRIGGER IF NOT EXISTS subjects_abbreviation_limit_insert BEFORE INSERT ON subjects WHEN length(NEW.abbreviation)>28 BEGIN SELECT RAISE(ABORT,'Abreviação: máximo de 28 caracteres.'); END")
    c.execute("CREATE TRIGGER IF NOT EXISTS subjects_abbreviation_limit_update BEFORE UPDATE OF abbreviation ON subjects WHEN length(NEW.abbreviation)>28 BEGIN SELECT RAISE(ABORT,'Abreviação: máximo de 28 caracteres.'); END")
