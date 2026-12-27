"""Apply preview editor changes to a PDF using PyMuPDF."""
import json

import pymupdf as fitz


def _font_name(name):
    name = name.lower()
    bold = 'bold' in name or 'black' in name
    italic = 'italic' in name or 'oblique' in name
    if 'courier' in name or 'mono' in name:
        return 'cobi' if bold and italic else 'cobo' if bold else 'coit' if italic else 'cour'
    if 'times' in name or 'serif' in name and 'sans' not in name:
        return 'tibi' if bold and italic else 'tibo' if bold else 'tiit' if italic else 'tiro'
    return 'hebi' if bold and italic else 'hebo' if bold else 'heit' if italic else 'helv'


def inspect_pdf(data):
    try:
        document = fitz.open(stream=data, filetype='pdf')
    except Exception as exc:
        raise ValueError('Choose a valid PDF file.') from exc
    with document:
        if document.needs_pass:
            raise ValueError('Password-protected PDFs are not supported.')
        pages, images, tables = [], [], []
        for page in document:
            inverse = ~page.transformation_matrix
            spans = []
            for block in page.get_text('dict', flags=fitz.TEXT_PRESERVE_WHITESPACE)['blocks']:
                for line in block.get('lines', []):
                    for span in line.get('spans', []):
                        if not span.get('text', '').strip():
                            continue
                        rect = fitz.Rect(span['bbox']) * inverse
                        origin = fitz.Point(span['origin']) * inverse
                        spans.append({'text': span['text'], 'rect': list(rect),
                                      'origin': list(origin), 'font_size': round(span['size'], 2),
                                      'font_name': _font_name(span.get('font', '')),
                                      'color': f"#{span['color']:06x}"})
            pages.append(spans)
            images.append([{'rect': list(fitz.Rect(info['bbox']) * inverse), 'xref': info['xref']}
                           for info in page.get_image_info(xrefs=True) if info.get('xref')])
            page_tables = []
            try:
                for table in page.find_tables().tables:
                    page_tables.append({'rect': list(fitz.Rect(table.bbox) * inverse),
                                        'cells': [[str(cell or '') for cell in row] for row in table.extract()]})
            except (ValueError, RuntimeError):
                pass
            tables.append(page_tables)
        return {'pages': pages, 'images': images, 'tables': tables}


def edit_pdf(data, edits_json, files=None):
    try:
        edits = json.loads(edits_json)
    except (TypeError, ValueError):
        raise ValueError('Invalid editor changes.')
    if not isinstance(edits, list) or not 1 <= len(edits) <= 500:
        raise ValueError('Add at least one change (maximum 500).')
    try:
        document = fitz.open(stream=data, filetype='pdf')
    except Exception as exc:
        raise ValueError('Choose a valid PDF file.') from exc
    with document:
        if document.needs_pass:
            raise ValueError('Password-protected PDFs are not supported.')
        grouped, objects = {}, {}
        for edit in edits:
            if edit.get('type') in ('image_add', 'image_edit', 'table_add', 'table_edit'):
                index = int(edit.get('page', 0)) - 1
                if not 0 <= index < len(document):
                    raise ValueError('Invalid object page.')
                objects.setdefault(index, []).append(edit)
                continue
            try:
                index = int(edit['page']) - 1
                kind = edit['type']
                coords = [float(v) for v in edit['rect']]
                text = str(edit['text'])
                size = float(edit.get('font_size', 12))
                font_name = edit.get('font_name', 'helv')
                color = str(edit.get('color', '#000000')).lstrip('#')
                if len(coords) != 4 or len(color) != 6:
                    raise ValueError()
                rgb = tuple(int(color[i:i+2], 16) / 255 for i in (0, 2, 4))
            except (KeyError, TypeError, ValueError):
                raise ValueError('Invalid text box settings.')
            if not 0 <= index < len(document) or kind not in ('add', 'replace'):
                raise ValueError('Invalid page or edit type.')
            if font_name not in ('helv', 'hebo', 'heit', 'hebi', 'tiro', 'tibo', 'tiit', 'tibi', 'cour', 'cobo', 'coit', 'cobi'):
                font_name = 'helv'
            if (kind == 'add' and not text.strip()) or len(text) > 4000 or not 5 <= size <= 100:
                raise ValueError('Enter text and a font size between 5 and 100.')
            page = document[index]
            # Browser coordinates are in PDF space; PyMuPDF uses top-left page space.
            rect = fitz.Rect(coords).normalize() * page.transformation_matrix
            if rect.is_empty or not page.rect.contains(rect * page.rotation_matrix):
                raise ValueError('A text box is outside its page.')
            origin = None
            if kind == 'replace':
                try:
                    origin = fitz.Point(*[float(v) for v in edit['origin']]) * page.transformation_matrix
                except (KeyError, TypeError, ValueError):
                    raise ValueError('Invalid original text position.')
            grouped.setdefault(index, []).append((kind, rect, text, size, rgb, origin, font_name))
        from services.pdfimage.pdf_editor_objects import apply_objects
        for index in set(grouped) | set(objects):
            page = document[index]
            changes = grouped.get(index, [])
            prepared = apply_objects(document, page, objects.get(index, []), files or {}, prepare=True)
            for kind, rect, *_ in changes:
                if kind == 'replace':
                    page.add_redact_annot(rect, fill=False, cross_out=False)
            if any(change[0] == 'replace' for change in changes):
                page.apply_redactions(images=0, graphics=0, text=0)
            for kind, rect, text, size, rgb, origin, font_name in changes:
                if not text.strip():
                    continue
                if kind == 'replace':
                    page.insert_text(origin, text, fontsize=size, fontname=font_name, color=rgb, overlay=True)
                    continue
                # Fit text within the drawn box without changing surrounding content.
                current = size
                while current >= 5:
                    remaining = page.insert_textbox(rect, text, fontsize=current,
                                                    fontname=font_name, color=rgb, overlay=True)
                    if remaining >= 0:
                        break
                    current -= 0.5
                else:
                    raise ValueError('Text does not fit its box. Draw a larger box or use smaller text.')
            apply_objects(document, page, prepared, files or {}, prepare=False)
        return document.tobytes(garbage=4, deflate=True)


def preview_pdf(data, edits_json, page_number, scale, files=None):
    edited = edit_pdf(data, edits_json, files)
    with fitz.open(stream=edited, filetype='pdf') as document:
        if not 1 <= page_number <= len(document):
            raise ValueError('Invalid preview page.')
        page = document[page_number - 1]
        scale = max(0.5, min(2.5, scale))
        # Limit preview memory for unusually large PDF pages.
        area = max(1, page.rect.width * page.rect.height)
        scale = min(scale, (16_000_000 / area) ** 0.5)
        return page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).tobytes('png')
