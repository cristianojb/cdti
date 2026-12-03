"""Cópia transacional de cadastros e reservas semanais entre semestres."""
import json
from datetime import date,timedelta
from semester_membership import SEMESTER_USER_ROLE_SQL


def ensure_profiles(c):
    c.execute('CREATE TABLE IF NOT EXISTS semester_user_profiles(semester_id INTEGER NOT NULL,user_id INTEGER NOT NULL,name TEXT,abbreviation TEXT,role TEXT,base_role TEXT,PRIMARY KEY(semester_id,user_id))')


def snapshot_current_profiles(c):
    ensure_profiles(c)
    if 'base_role' not in {r[1] for r in c.execute('PRAGMA table_info(semester_user_profiles)')}:c.execute('ALTER TABLE semester_user_profiles ADD COLUMN base_role TEXT')
    current=c.execute('SELECT semester_id FROM semester_selection WHERE id=1').fetchone()
    if current:
        for user in c.execute("SELECT id,name,abbreviation,role,base_role FROM users WHERE semester_id=? AND active=1 AND role IN "+SEMESTER_USER_ROLE_SQL,(current['semester_id'],)).fetchall():
            c.execute('INSERT OR REPLACE INTO semester_user_profiles(semester_id,user_id,name,abbreviation,role,base_role) VALUES(?,?,?,?,?,?)',(current['semester_id'],user['id'],user['name'],user['abbreviation'],user['role'],user['base_role']))


def insert_record(c,table,record):
    fields=list(record)
    return c.execute('INSERT INTO '+table+'('+','.join(fields)+') VALUES('+','.join('?' for _ in fields)+')',tuple(record[field] for field in fields)).lastrowid


def clone_semester(c,source_id,target_id,start,end):
    ensure_profiles(c)
    counts={}
    users=c.execute("SELECT id,name,abbreviation,role,base_role FROM users WHERE semester_id=? AND role IN "+SEMESTER_USER_ROLE_SQL+" ORDER BY id",(source_id,)).fetchall()
    for user in users:
        for semester_id in [source_id,target_id]:
            c.execute('INSERT OR REPLACE INTO semester_user_profiles(semester_id,user_id,name,abbreviation,role,base_role) VALUES(?,?,?,?,?,?)',(semester_id,user['id'],user['name'],user['abbreviation'],user['role'],user['base_role']))
        c.execute('UPDATE users SET semester_id=? WHERE id=?',(target_id,user['id']))
    counts['users']=len(users)
    mappings={}
    for table in ['courses','labs','subjects']:
        mapping={}
        for row in c.execute('SELECT * FROM '+table+' WHERE semester_id=? ORDER BY id',(source_id,)).fetchall():
            record=dict(row);old_id=record.pop('id');record['semester_id']=target_id
            if 'semesters' in record:record['semesters']=None
            if table=='subjects':
                if record['course'] not in mappings['courses']:raise ValueError('Uma disciplina está vinculada a um curso fora do semestre de origem.')
                record['course']=mappings['courses'][record['course']]
            mapping[old_id]=insert_record(c,table,record)
        mappings[table]=mapping;counts[table]=len(mapping)
    def lab(value):
        if value is None:return None
        if value not in mappings['labs']:raise ValueError('Uma reserva semanal usa laboratório fora do semestre de origem.')
        return mappings['labs'][value]
    calendar=[(start+timedelta(days=index)).isoformat() for index in range((end-start).days+1)]
    counts['requests']=0
    for row in c.execute("SELECT * FROM requests WHERE semester_id=? AND kind='semanal' ORDER BY id",(source_id,)).fetchall():
        record=dict(row);record.pop('id');record.pop('created',None)
        original_details=json.loads(record['schedule_details'] or '[]')
        if not original_details:
            days=sorted({date.fromisoformat(day).weekday() for day in json.loads(record['dates'])})
            original_details=[{'weekday':day,'slots':json.loads(record['slots'])} for day in days]
        details=[]
        for item in original_details:
            dates=[day for day in calendar if date.fromisoformat(day).weekday()==item['weekday']]
            if not dates:continue
            details.append({'weekday':item['weekday'],'dates':dates,'slots':item['slots'],'lab':lab(item.get('lab',record['lab']))})
        if not details:raise ValueError('O intervalo do novo semestre não contém os dias de uma reserva semanal.')
        record['dates']=json.dumps(sorted({day for item in details for day in item['dates']}))
        record['slots']=json.dumps(sorted({slot for item in details for slot in item['slots']}))
        record['schedule_details']=json.dumps(details)
        record['lab']=lab(record['lab']);record['lab_exceptions']='[]';record['semester_id']=target_id;record['extra_classes']=0
        if record['subject'] is not None:
            if record['subject'] not in mappings['subjects']:raise ValueError('Uma reserva semanal usa disciplina fora do semestre de origem.')
            record['subject']=mappings['subjects'][record['subject']]
        insert_record(c,'requests',record);counts['requests']+=1
    return counts
