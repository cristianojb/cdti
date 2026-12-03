"""Siglas e períodos disponíveis nos cursos."""
import json
PERIODS=['Manhã','Tarde','Noite']

def course_periods(row):
    values=row['periods'] if 'periods' in row.keys() else None
    values=json.loads(values) if isinstance(values,str) else values
    return values or ([row['period']] if row['period'] else [])

def validate_course_periods(values):
    if not isinstance(values,list) or not values or any(not isinstance(value,str) or value not in PERIODS for value in values):raise ValueError('Selecione um ou mais períodos válidos para o curso.')
    return [period for period in PERIODS if period in values]
COURSE_ABBREVIATIONS={
 'Banco de Dados':'DB',
 'Desenvolvimento de Software Multiplataforma':'DSM',
 'Engenharia de Produção':'EP',
 'Gestão da Produção Industrial':'GPI',
 'Logística':'LOG',
 'Manufatura Avançada':'MAV',
 'Manutenção de Aeronaves':'MNA',
 'Projetos de Estruturas Aeronáuticas':'PEA',
 'Análise e Desenvolvimento de Sistemas':'ADS',
}
def ensure_course_metadata(c):
    if 'abbreviation' not in {row['name'] for row in c.execute('PRAGMA table_info(courses)')}:
        c.execute('ALTER TABLE courses ADD COLUMN abbreviation TEXT')
    if 'period' not in {row['name'] for row in c.execute('PRAGMA table_info(courses)')}:
        c.execute('ALTER TABLE courses ADD COLUMN period TEXT')
        for row in c.execute("SELECT courses.id,MIN(subjects.period) AS period FROM courses JOIN subjects ON subjects.course=courses.id WHERE subjects.period IS NOT NULL AND trim(subjects.period)<>'' GROUP BY courses.id HAVING COUNT(DISTINCT subjects.period)=1").fetchall():
            c.execute('UPDATE courses SET period=? WHERE id=?',(row['period'],row['id']))
    if 'periods' not in {row['name'] for row in c.execute('PRAGMA table_info(courses)')}:
        c.execute('ALTER TABLE courses ADD COLUMN periods TEXT')
        for course in c.execute('SELECT * FROM courses').fetchall():
            values={row['period'] for row in c.execute('SELECT DISTINCT period FROM subjects WHERE course=?',(course['id'],)) if row['period'] in PERIODS}
            if course['period'] in PERIODS:values.add(course['period'])
            if course['name'] in ['Logística','Desenvolvimento de Software Multiplataforma']:values.update(['Manhã','Noite'])
            ordered=[period for period in PERIODS if period in values]
            c.execute('UPDATE courses SET periods=?,period=? WHERE id=?',(json.dumps(ordered),ordered[0] if len(ordered)==1 else None,course['id']))
    for row in c.execute("SELECT id,name FROM courses WHERE abbreviation IS NULL OR trim(abbreviation)='' ").fetchall():
        abbreviation=COURSE_ABBREVIATIONS.get(row['name'])
        if abbreviation:c.execute('UPDATE courses SET abbreviation=? WHERE id=?',(abbreviation,row['id']))
