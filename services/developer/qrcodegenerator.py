import qrcode
import base64
import io
import re

from PIL import Image, ImageDraw
from qrcode.exceptions import DataOverflowError


MAX_DATA_SIZE = 2000

ALLOWED_SIZES = [256, 512, 1024, 2048]

ERROR_LEVELS = {
    'L': qrcode.constants.ERROR_CORRECT_L,
    'M': qrcode.constants.ERROR_CORRECT_M,
    'Q': qrcode.constants.ERROR_CORRECT_Q,
    'H': qrcode.constants.ERROR_CORRECT_H
}


def validate_color(color):

    if not isinstance(color, str):

        raise ValueError('Invalid color')

    if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):

        raise ValueError('Invalid hexadecimal color')

    return color


def generate_qrcode(
    data,
    size=512,
    foreground='#000000',
    background='#ffffff',
    error_correction='M',
    margin=4
):

    if not isinstance(data, str) or not data.strip():

        raise ValueError('QR Code data is required')

    if len(data.encode('utf-8')) > MAX_DATA_SIZE:

        raise ValueError('Maximum data size is 2000 bytes')

    if type(size) is not int or size not in ALLOWED_SIZES:

        raise ValueError('Invalid QR Code size')

    if error_correction not in ERROR_LEVELS:

        raise ValueError('Invalid error correction level')

    if type(margin) is not int or not 4 <= margin <= 10:

        raise ValueError('Margin must be between 4 and 10')

    foreground = validate_color(foreground)

    background = validate_color(background)

    if foreground.lower() == background.lower():

        raise ValueError(
            'Foreground and background colors must be different'
        )

    # Create QR Code

    qr = qrcode.QRCode(

        version=None,

        error_correction=ERROR_LEVELS[error_correction],

        box_size=1,

        border=margin

    )

    qr.add_data(data)

    try:

        qr.make(fit=True)

    except DataOverflowError:

        raise ValueError(
            'Data is too large for the selected error correction level'
        )

    matrix = qr.get_matrix()

    module_count = len(matrix)

    scale = size // module_count

    if scale < 1:

        raise ValueError('Select a larger image size')

    actual_size = module_count * scale

    offset = (size - actual_size) // 2

    # Generate PNG image

    image = Image.new(
        'RGB',
        (size, size),
        background
    )

    draw = ImageDraw.Draw(image)

    svg_paths = []

    for row_index, row in enumerate(matrix):

        for col_index, module in enumerate(row):

            if module:

                x = offset + col_index * scale

                y = offset + row_index * scale

                draw.rectangle(

                    [
                        x,
                        y,
                        x + scale - 1,
                        y + scale - 1
                    ],

                    fill=foreground

                )

                svg_paths.append(

                    f'M{x} {y}h{scale}v{scale}h-{scale}z'

                )

    buffer = io.BytesIO()

    image.save(buffer, format='PNG')

    png_bytes = buffer.getvalue()

    png_base64 = base64.b64encode(
        png_bytes
    ).decode('ascii')

    # Generate SVG image

    path_data = ''.join(svg_paths)

    svg = (

        f'<svg xmlns="http://www.w3.org/2000/svg" '

        f'width="{size}" height="{size}" '

        f'viewBox="0 0 {size} {size}" '

        f'shape-rendering="crispEdges">'

        f'<rect width="100%" height="100%" '

        f'fill="{background}"/>'

        f'<path d="{path_data}" fill="{foreground}"/>'

        f'</svg>'

    )

    return {

        'png': f'data:image/png;base64,{png_base64}',

        'svg': svg,

        'width': size,

        'height': size,

        'version': qr.version,

        'modules': qr.modules_count,

        'error_correction': error_correction,

        'foreground': foreground,

        'background': background,

        'margin': margin,

        'data_size': len(data.encode('utf-8')),

        'image_size': len(png_bytes)

    }