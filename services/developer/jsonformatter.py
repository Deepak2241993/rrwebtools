import json
import math


MAX_JSON_SIZE = 1024 * 1024


def reject_constant(value):

    raise ValueError(
        f'Invalid JSON constant: {value}'
    )


def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ValueError(
                f'Duplicate JSON key: {key}'
            )

        result[key] = value

    return result


def get_json_stats(data):

    stats = {
        'objects': 0,
        'arrays': 0,
        'keys': 0,
        'strings': 0,
        'numbers': 0,
        'booleans': 0,
        'null_values': 0,
        'max_depth': 0
    }

    stack = [(data, 0)]

    while stack:

        value, depth = stack.pop()

        stats['max_depth'] = max(
            stats['max_depth'], depth
        )

        if isinstance(value, dict):

            stats['objects'] += 1

            stats['keys'] += len(value)

            for item in value.values():

                stack.append((item, depth + 1))

        elif isinstance(value, list):

            stats['arrays'] += 1

            for item in value:

                stack.append((item, depth + 1))

        elif isinstance(value, str):

            stats['strings'] += 1

        elif isinstance(value, bool):

            stats['booleans'] += 1

        elif isinstance(value, (int, float)):

            if isinstance(value, float):

                if not math.isfinite(value):

                    raise ValueError(
                        'Number exceeds supported range'
                    )

            stats['numbers'] += 1

        elif value is None:

            stats['null_values'] += 1

    return stats


def format_json(
    json_text,
    action='format',
    indent=4,
    sort_keys=False
):

    original_size = len(
        json_text.encode('utf-8')
    )

    if original_size > MAX_JSON_SIZE:

        raise ValueError(
            'JSON size must not exceed 1 MB'
        )

    if not json_text.strip():

        raise ValueError(
            'JSON input is required'
        )

    data = json.loads(
        json_text,
        parse_constant=reject_constant,
        object_pairs_hook=reject_duplicate_keys
    )

    stats = get_json_stats(data)

    if action == 'minify':

        output = json.dumps(
            data,
            ensure_ascii=True,
            allow_nan=False,
            separators=(',', ':'),
            sort_keys=sort_keys
        )

    elif action == 'validate':

        output = json_text

    else:

        output = json.dumps(
            data,
            indent=indent,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=sort_keys
        )

    output_size = len(
        output.encode('utf-8')
    )

    if output_size > 5 * MAX_JSON_SIZE:

        raise ValueError(
            'Formatted output exceeds 5 MB'
        )

    return {

        'valid': True,

        'action': action,

        'output': output,

        'original_size': original_size,

        'output_size': output_size,

        'size_difference':
            original_size - output_size,

        'compression_percentage': round(
            (original_size - output_size)
            / original_size * 100,
            2
        ),

        'stats': stats

    }