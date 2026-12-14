import base64
import binascii
import re


MAX_FILE_SIZE = 2 * 1024 * 1024

MAX_INPUT_SIZE = 3 * 1024 * 1024


def encode_base64(
    text,
    variant='standard',
    padding=True
):

    raw = text.encode('utf-8')

    if len(raw) > MAX_FILE_SIZE:

        raise ValueError(
            'Maximum text size is 2 MB'
        )

    if variant == 'urlsafe':

        encoded = base64.urlsafe_b64encode(raw)

    else:

        encoded = base64.b64encode(raw)

    output = encoded.decode('ascii')

    if not padding:

        output = output.rstrip('=')

    return output


def decode_base64(text, variant='standard'):

    # Remove Base64 Data URL prefix

    if text.startswith('data:'):

        header, separator, text = text.partition(',')

        if (
            not separator
            or not header.lower().endswith(';base64')
        ):

            raise ValueError('Invalid Base64 Data URL')

    # Remove whitespace

    text = re.sub(r'[ \t\r\n]', '', text)

    if not text:

        raise ValueError('Base64 input is required')

    # Validate allowed characters

    pattern = (
        r'[A-Za-z0-9_-]+={0,2}'
        if variant == 'urlsafe'
        else r'[A-Za-z0-9+/]+={0,2}'
    )

    if not re.fullmatch(pattern, text):

        raise ValueError(
            'Invalid Base64 characters'
        )

    if '=' in text and len(text) % 4 != 0:

        raise ValueError('Invalid Base64 padding')

    if len(text) % 4 == 1:

        raise ValueError('Invalid Base64 length')

    # Restore missing padding

    text += '=' * (-len(text) % 4)

    try:

        raw = base64.b64decode(
            text,
            altchars=(
                b'-_' if variant == 'urlsafe'
                else None
            ),
            validate=True
        )

    except (binascii.Error, ValueError):

        raise ValueError('Invalid Base64 data')

    if len(raw) > MAX_FILE_SIZE:

        raise ValueError(
            'Decoded data exceeds 2 MB'
        )

    # Verify canonical encoding

    canonical = (
        base64.urlsafe_b64encode(raw)
        if variant == 'urlsafe'
        else base64.b64encode(raw)
    ).decode('ascii')

    if canonical != text:

        raise ValueError(
            'Invalid Base64 padding bits'
        )

    return raw


def convert_base64(
    text,
    action='encode',
    variant='standard',
    padding=True
):

    original_size = len(text.encode('utf-8'))

    if not text:

        raise ValueError('Input data is required')

    if original_size > MAX_INPUT_SIZE:

        raise ValueError(
            'Maximum input size is 3 MB'
        )

    binary_data = False

    if action == 'encode':

        output = encode_base64(
            text,
            variant,
            padding
        )

        output_size = len(output.encode('utf-8'))

        file_base64 = None

    elif action == 'decode':

        raw = decode_base64(text, variant)

        output_size = len(raw)

        file_base64 = base64.b64encode(
            raw
        ).decode('ascii')

        try:

            output = raw.decode('utf-8')

        except UnicodeDecodeError:

            output = ''

            binary_data = True

    else:

        raise ValueError('Invalid action')

    return {

        'action': action,

        'variant': variant,

        'output': output,

        'original_size': original_size,

        'output_size': output_size,

        'binary_data': binary_data,

        'file_base64': file_base64,

        'size_difference':
            output_size - original_size,

        'size_change_percentage': round(
            (output_size - original_size)
            / original_size * 100,
            2
        )

    }