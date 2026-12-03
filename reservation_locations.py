"""Effective laboratory allocations, including simultaneous date exceptions."""
import json


def items(row, field):
    value = row[field] if field in row.keys() else None
    return json.loads(value) if isinstance(value, str) else value or []


def request_base_lab_on_date(row, day):
    for detail in items(row, 'schedule_details'):
        if day in detail['dates']:
            return detail.get('lab', row['lab'])
    return row['lab']


def request_labs_on_date(row, day):
    exceptions = [item for item in items(row, 'lab_exceptions') if item['date'] == day]
    base = request_base_lab_on_date(row, day)
    values = ([base] if not exceptions or any(item.get('keep_original') for item in exceptions) else [])
    values += [item['lab'] for item in exceptions]
    return list(dict.fromkeys(value for value in values if value is not None))


def request_lab_is_exception(row, day, lab):
    exceptions = [item for item in items(row, 'lab_exceptions') if item['date'] == day]
    if lab == request_base_lab_on_date(row, day) and any(item.get('keep_original') for item in exceptions):
        return False
    return any(item['lab'] == lab for item in exceptions)


def request_lab_on_date(row, day):
    """Compatibility accessor for callers which need a single display value."""
    return next(iter(request_labs_on_date(row, day)), None)


def exception_entries_for_labs(row, day, labs):
    """Represent effective labs without turning a retained original into an exception."""
    labs = list(dict.fromkeys(labs))
    base = request_base_lab_on_date(row, day)
    if base in labs:
        return [{'date': day, 'lab': lab, **({'keep_original': True} if index == 0 else {})}
                for index, lab in enumerate(value for value in labs if value != base)]
    return [{'date': day, 'lab': lab} for lab in labs] or [{'date': day, 'lab': None}]
