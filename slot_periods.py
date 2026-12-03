"""Tempos permitidos para o período de cada disciplina."""
from slot_normalization import OFFICIAL_SLOTS,minutes


def slots_for_period(period,slots=OFFICIAL_SLOTS,periods=None):
    if period not in ['Manhã','Tarde','Noite']:raise ValueError('Defina um período válido para a disciplina.')
    if periods is not None:return [index for index,value in enumerate(periods,1) if value==period]
    def allowed(name):
        start,end=minutes(name)
        return (period=='Manhã' and end<=13*60) or (period=='Tarde' and start>=13*60 and end<=18*60) or (period=='Noite' and start>=18*60)
    return [index for index,name in enumerate(slots,1) if allowed(name)]


def validate_period_slots(period,ids,slots=OFFICIAL_SLOTS,periods=None):
    allowed=set(slots_for_period(period,slots,periods))
    if any(type(slot)!=int or slot not in allowed for slot in ids):raise ValueError('Os tempos de aula precisam pertencer ao período da disciplina: '+period+'.')
