"""Place and replace images and tables in the PDF editor."""
import io
import re

import pymupdf as fitz
from PIL import Image, ImageOps


def _rect(page, values):
    try:
        if len(values) != 4:
            raise ValueError()
        rect = fitz.Rect([float(v) for v in values]).normalize() * page.transformation_matrix
        if rect.is_empty or not page.rect.contains(rect * page.rotation_matrix):
            raise ValueError()
        return rect
    except (TypeError, ValueError, KeyError):
        raise ValueError('An image or table is outside the page.')


def _color(value, fallback):
    value = str(value or '').lstrip('#')
    if not re.fullmatch(r'[0-9a-fA-F]{6}', value):
        value = fallback
    return tuple(int(value[i:i+2], 16) / 255 for i in (0, 2, 4))


def apply_objects(document, page, edits, files, prepare):
    if not prepare:
        for kind, rect, payload in edits:
            if kind.startswith('image'):
                page.insert_image(rect, stream=payload, keep_proportion=False, overlay=True)
            else:
                cells, size, border, background, text_color = payload
                rows, cols = len(cells), len(cells[0])
                width, height = rect.width / cols, rect.height / rows
                for r, row in enumerate(cells):
                    for c, text in enumerate(row):
                        cell = fitz.Rect(rect.x0 + c*width, rect.y0 + r*height,
                                         rect.x0 + (c+1)*width, rect.y0 + (r+1)*height)
                        page.draw_rect(cell, color=border, fill=background, width=0.7, overlay=True)
                        if text:
                            inner = cell + (3, 2, -3, -2)
                            current = size
                            while current >= 5:
                                if page.insert_textbox(inner, text, fontsize=current, color=text_color,
                                                       fontname='helv', overlay=True) >= 0:
                                    break
                                current -= 0.5
                            else:
                                raise ValueError('Table text does not fit. Enlarge the table or reduce the font size.')
        return

    prepared, image_removals, table_removals = [], [], []
    for edit in edits:
        kind = edit['type']
        original = _rect(page, edit.get('original_rect')) if kind.endswith('_edit') else None
        if edit.get('deleted'):
            if original is None:
                raise ValueError('Only existing objects can be removed.')
            (image_removals if kind.startswith('image') else table_removals).append(original)
            continue
        rect = _rect(page, edit.get('rect'))
        if kind.startswith('image'):
            upload = files.get(edit.get('image_key', '')) if edit.get('image_key') else None
            if upload and upload.filename:
                payload = upload.read(20 * 1024 * 1024 + 1)
                if len(payload) > 20 * 1024 * 1024:
                    raise ValueError('Images must be 20 MB or smaller.')
                upload.stream.seek(0)
                try:
                    with Image.open(io.BytesIO(payload)) as image:
                        if image.width * image.height > 40_000_000:
                            raise ValueError('Image dimensions exceed 40 megapixels.')
                        image = ImageOps.exif_transpose(image).convert('RGBA')
                        normalized = io.BytesIO()
                        image.save(normalized, format='PNG')
                        payload = normalized.getvalue()
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError('Choose a valid image file.') from exc
            elif original is not None:
                try:
                    xref = int(edit['xref'])
                    info = document.extract_image(xref)
                    if info.get('smask'):
                        pix = fitz.Pixmap(document, xref)
                        mask = fitz.Pixmap(document, info['smask'])
                        payload = fitz.Pixmap(pix, mask).tobytes('png')
                    else:
                        payload = info['image']
                except Exception as exc:
                    raise ValueError('Could not read the original image.') from exc
            else:
                raise ValueError('Choose an image for the new image box.')
            if original is not None:
                image_removals.append(original)
            prepared.append((kind, rect, payload))
        else:
            cells = edit.get('cells')
            if (not isinstance(cells, list) or not 1 <= len(cells) <= 40 or
                not isinstance(cells[0], list) or not 1 <= len(cells[0]) <= 20 or
                any(not isinstance(row, list) or len(row) != len(cells[0]) for row in cells)):
                raise ValueError('Enter a table with up to 40 rows and 20 columns.')
            cells = [[str(cell)[:1000] for cell in row] for row in cells]
            try:
                size = max(5, min(72, float(edit.get('font_size', 10))))
            except (TypeError, ValueError):
                size = 10
            if original is not None:
                table_removals.append(original)
            prepared.append((kind, rect, (cells, size, _color(edit.get('border'), '555555'),
                                           _color(edit.get('background'), 'ffffff'),
                                           _color(edit.get('color'), '000000'))))
    # Remove only the original content before inserting replacements.
    for rects, image_mode, graphics_mode, text_mode in (
            (image_removals, 1, 0, 1), (table_removals, 0, 1, 0)):
        if rects:
            for rect in rects:
                page.add_redact_annot(rect, fill=False, cross_out=False)
            page.apply_redactions(images=image_mode, graphics=graphics_mode, text=text_mode)
    return prepared
