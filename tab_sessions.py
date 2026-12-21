"""Credenciais de API explícitas, independentes do cookie compartilhado do navegador."""
from dataclasses import dataclass
import re
import secrets


@dataclass(frozen=True)
class TabSession:
    user_id: int
    tab_id: str


def valid_tab_id(value):
    return isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_-]{16,128}',value) is not None


def issue_session(sessions,user_id,tab_id):
    if not valid_tab_id(tab_id):raise ValueError('Identificação da aba inválida. Atualize a página para entrar.')
    token=secrets.token_urlsafe(32)
    sessions[token]=TabSession(user_id,tab_id)
    return token


def authenticated_session(sessions,headers):
    scheme,separator,token=headers.get('Authorization','').partition(' ')
    tab=headers.get('X-CDTI-Tab','')
    record=sessions.get(token) if separator and scheme.casefold()=='bearer' and len(token)<=128 else None
    if not isinstance(record,TabSession) or not valid_tab_id(tab) or not secrets.compare_digest(record.tab_id,tab):
        raise PermissionError('Entre nesta aba para continuar.')
    return token,record


def revoke_user_sessions(sessions,user_id,except_token=None):
    for token,record in list(sessions.items()):
        if isinstance(record,TabSession) and record.user_id==user_id and token!=except_token:
            sessions.pop(token,None)
