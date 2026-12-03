"""Campo opcional único de programas pedidos e observações da reserva."""

MAX_REQUEST_NOTES = 10000


def ensure_request_notes(connection):
    if 'programs_notes' not in {row[1] for row in connection.execute('PRAGMA table_info(requests)')}:
        connection.execute("ALTER TABLE requests ADD COLUMN programs_notes TEXT NOT NULL DEFAULT ''")


def request_notes(payload, fallback=''):
    value = payload.get('programs_notes', fallback)
    if value is None:
        value = ''
    if not isinstance(value, str) or len(value) > MAX_REQUEST_NOTES:
        raise ValueError('Programas pedidos e observações deve ser um texto com até 10000 caracteres.')
    return value.strip()
