"""Importação transacional de laboratórios e salas por CSV."""
import csv
import io
import unicodedata

from admin_ops import lab_fields
from semester_membership import active_semester_id
from space_registry import space_aliases

MAX_CSV_BYTES = 1024 * 1024
MAX_CSV_ROWS = 500
HEADERS = {'nome', 'abreviacao', 'capacidade'}


def normalized_header(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.strip().casefold())
                   if not unicodedata.combining(c))


def read_csv(text):
    if not isinstance(text, str) or not text.strip() or len(text.encode('utf-8')) > MAX_CSV_BYTES:
        raise ValueError('Selecione um CSV preenchido com até 1 MB.')
    if '\x00' in text:
        raise ValueError('Salve o arquivo no formato CSV UTF-8 e tente novamente.')
    text = text.lstrip('\ufeff')
    reader = None
    for separator in (';', ','):
        candidate = csv.reader(io.StringIO(text, newline=''), delimiter=separator, strict=True)
        try:
            header = next(candidate)
        except (StopIteration, csv.Error):
            continue
        normalized = [normalized_header(value) for value in header]
        if len(normalized) == 3 and set(normalized) == HEADERS:
            reader, columns = candidate, normalized
            break
    if reader is None:
        raise ValueError('O cabeçalho deve conter somente Nome, Abreviação e Capacidade, separados por ponto e vírgula ou vírgula.')
    rows = []
    try:
        for fields in reader:
            line = reader.line_num
            if not any(value.strip() for value in fields):
                continue
            if len(fields) != 3:
                raise ValueError(f'Linha {line}: preencha as três colunas do modelo.')
            data = dict(zip(columns, (value.strip() for value in fields)))
            if not all(data.values()):
                raise ValueError(f'Linha {line}: nome, abreviação e capacidade são obrigatórios.')
            rows.append((line, data))
            if len(rows) > MAX_CSV_ROWS:
                raise ValueError('O arquivo deve conter no máximo 500 registros.')
    except csv.Error:
        raise ValueError(f'CSV inválido próximo da linha {reader.line_num}. Confira as aspas e os separadores.') from None
    if not rows:
        raise ValueError('O arquivo contém somente o cabeçalho. Adicione os registros antes de importar.')
    return rows


def import_lab_csv(store, uid, payload):
    if store.user(uid)['role'] not in ('admin', 'tecnico'):
        raise PermissionError('Somente técnicos e administrador podem criar laboratórios e salas em lote.')
    if not isinstance(payload, dict) or payload.get('action') not in ('preview', 'create'):
        raise ValueError('Ação de importação inválida.')
    is_classroom = payload.get('is_classroom')
    if type(is_classroom) is not bool:
        raise ValueError('Selecione laboratórios ou salas de aula.')
    raw_rows = read_csv(payload.get('csv'))
    with store.db() as connection:
        if payload['action'] == 'create':
            connection.execute('BEGIN IMMEDIATE')
        semester = active_semester_id(connection)
        if type(payload.get('semester_id')) is not int or payload['semester_id'] != semester:
            raise ValueError('O semestre em exercício mudou. Reabra a importação e confira o arquivo.')
        rows, used = [], set()
        for line, data in raw_rows:
            try:
                name, capacity, _, abbreviation = lab_fields(
                    connection, {'name': data['nome'], 'abbreviation': data['abreviacao'],
                                 'capacity': data['capacidade'], 'category': None},
                    semester, is_classroom=is_classroom, requires_type=True)
                aliases = space_aliases({'name': name, 'abbreviation': abbreviation})
                if used.intersection(aliases):
                    raise ValueError('Nome ou abreviação repetidos dentro do arquivo.')
                used.update(aliases)
                rows.append({'line': line, 'name': name, 'abbreviation': abbreviation, 'capacity': capacity})
            except ValueError as error:
                raise ValueError(f'Linha {line}: {error}') from None
        if payload['action'] == 'preview':
            return {'rows': rows, 'semester_id': semester}
        position = connection.execute('SELECT COALESCE(MAX(display_order),0) FROM labs WHERE semester_id=?', (semester,)).fetchone()[0]
        ids = []
        for index, row in enumerate(rows, 1):
            ids.append(connection.execute(
                'INSERT INTO labs(name,abbreviation,capacity,category,semester_id,active,display_order,is_classroom,requires_type) VALUES(?,?,?,NULL,?,1,?,?,1)',
                (row['name'], row['abbreviation'], row['capacity'], semester, position + index, int(is_classroom))).lastrowid)
        return {'ok': True, 'created': len(ids), 'ids': ids}
