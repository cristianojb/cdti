"""Padronização dos tempos autorizados e migração de referências existentes."""
import json,re
OFFICIAL_SLOTS=['07:10–07:55','07:55–08:40','09:15–10:00','10:00–10:45','10:55–11:40','11:40–12:25','18:45–19:35','19:35–20:25','20:25–21:15','21:25–22:15','22:15–23:05']
def minutes(name):
    values=list(map(int,re.findall(r'\d+',name)))
    if len(values)!=4:raise ValueError('Horário inválido: '+name)
    return values[0]*60+values[1],values[2]*60+values[3]
def nearest_slot(name):
    start,end=minutes(name)
    return min(range(1,len(OFFICIAL_SLOTS)+1),key=lambda sid:sum(abs(a-b) for a,b in zip((start,end),minutes(OFFICIAL_SLOTS[sid-1]))))
def normalize_slots(c):
    old=[dict(r) for r in c.execute('SELECT id,name FROM official_slots ORDER BY id')]
    if old==[{'id':sid,'name':name} for sid,name in enumerate(OFFICIAL_SLOTS,1)]:return
    mapping={row['id']:nearest_slot(row['name']) for row in old}
    def convert(raw):
        ids=json.loads(raw)
        result=sorted({mapping[sid] for sid in ids})
        if len(result)!=len(set(ids)):raise ValueError('A conversão uniria tempos da mesma aula ou reserva. Revise antes de aplicar.')
        return result
    subjects=[]
    for row in c.execute('SELECT id,slots,schedules FROM subjects'):
        slots=convert(row['slots']);schedules=json.loads(row['schedules']) if row['schedules'] else None
        if schedules:
            for schedule in schedules:schedule['slots']=convert(json.dumps(schedule['slots']))
        subjects.append((json.dumps(slots),json.dumps(schedules) if schedules else None,row['id']))
    requests=[];approved=[]
    for row in c.execute('SELECT id,slots,status,lab,dates FROM requests'):
        slots=convert(row['slots']);requests.append((json.dumps(slots),row['id']))
        if row['status']=='Aprovada' and row['lab'] is not None:
            dates=set(json.loads(row['dates']))
            for other in approved:
                if row['lab']==other['lab'] and dates & other['dates'] and set(slots) & other['slots']:raise ValueError('A conversão causaria conflito entre as reservas '+str(row['id'])+' e '+str(other['id'])+'.')
            approved.append({'id':row['id'],'lab':row['lab'],'dates':dates,'slots':set(slots)})
    c.executemany('UPDATE subjects SET slots=?,schedules=? WHERE id=?',subjects)
    c.executemany('UPDATE requests SET slots=? WHERE id=?',requests)
    c.execute('DELETE FROM official_slots')
    c.executemany('INSERT INTO official_slots(id,name) VALUES(?,?)',enumerate(OFFICIAL_SLOTS,1))
