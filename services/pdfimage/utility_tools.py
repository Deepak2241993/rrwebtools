"""Processing for the new PDF and image tools."""
import html
import io
import re
import zlib
import zipfile
import xml.etree.ElementTree as ET
from collections import deque
from PIL import Image as PILImage

from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (DecodedStreamObject, DictionaryObject,
                           FloatObject, NameObject, NumberObject, StreamObject)


def _pdf_reader(data):
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted and not reader.decrypt(''):
        raise ValueError('This PDF requires an opening password.')
    return reader


def _page_indices(value, page_count, empty_means_all=False):
    if not value.strip():
        return set(range(page_count)) if empty_means_all else set()
    selected = set()
    for part in value.split(','):
        match = re.fullmatch(r'\s*(\d+)\s*(?:-\s*(\d+)\s*)?', part)
        if not match:
            raise ValueError('Enter page numbers or ranges, for example 1,3-5.')
        start, end = int(match[1]), int(match[2] or match[1])
        if start < 1 or end < start or end > page_count:
            raise ValueError(f'Page numbers must be between 1 and {page_count}.')
        selected.update(range(start - 1, end))
    return selected


def _format_page_number(value, style):
    if style == 'arabic':
        return str(value)
    if style in ('alpha_upper', 'alpha_lower'):
        result = ''
        while value > 0:
            value, remainder = divmod(value - 1, 26)
            result = chr(65 + remainder) + result
        return result.lower() if style == 'alpha_lower' else result
    pairs = ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'),
             (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'),
             (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I'))
    result = ''
    for amount, numeral in pairs:
        repeat, value = divmod(value, amount)
        result += numeral * repeat
    return result.lower() if style == 'roman_lower' else result


def _text_overlay(width, height, text, x, y, font_size, rotation=0,
                  color=(0, 0, 0), opacity=1.0):
    import math
    writer = PdfWriter()
    page = writer.add_blank_page(width=width, height=height)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'),
                             NameObject('/Subtype'): NameObject('/Type1'),
                             NameObject('/BaseFont'): NameObject('/Helvetica')})
    graphics = DictionaryObject({NameObject('/Type'): NameObject('/ExtGState'),
                                 NameObject('/ca'): FloatObject(opacity),
                                 NameObject('/CA'): FloatObject(opacity)})
    page[NameObject('/Resources')] = DictionaryObject({
        NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)}),
        NameObject('/ExtGState'): DictionaryObject({NameObject('/GS1'): writer._add_object(graphics)})
    })
    safe = text.encode('latin-1', 'replace').decode('latin-1')
    safe = safe.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
    angle = rotation * math.pi / 180
    c, s = round(math.cos(angle), 5), round(math.sin(angle), 5)
    r, g, b = color
    content = f'q /GS1 gs {r:.4f} {g:.4f} {b:.4f} rg BT /F1 {font_size} Tf {c} {s} {-s} {c} {x} {y} Tm ({safe}) Tj ET Q'.encode('latin-1')
    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return PdfReader(io.BytesIO(output.getvalue())).pages[0]


def _image_overlay(width, height, image_data, position, scale_percent, opacity):
    image = Image.open(io.BytesIO(image_data)).convert('RGBA')
    image.thumbnail((max(1, int(width * scale_percent / 100)),
                     max(1, int(height * scale_percent / 100))), Image.Resampling.LANCZOS)
    iw, ih = image.size
    alpha = image.getchannel('A').point(lambda value: round(value * opacity))
    rgb_stream, alpha_stream = StreamObject(), StreamObject()
    rgb_stream.set_data(zlib.compress(image.convert('RGB').tobytes()))
    rgb_stream.update({NameObject('/Type'): NameObject('/XObject'),
                       NameObject('/Subtype'): NameObject('/Image'),
                       NameObject('/Width'): NumberObject(iw), NameObject('/Height'): NumberObject(ih),
                       NameObject('/ColorSpace'): NameObject('/DeviceRGB'),
                       NameObject('/BitsPerComponent'): NumberObject(8),
                       NameObject('/Filter'): NameObject('/FlateDecode')})
    alpha_stream.set_data(zlib.compress(alpha.tobytes()))
    alpha_stream.update({NameObject('/Type'): NameObject('/XObject'),
                         NameObject('/Subtype'): NameObject('/Image'),
                         NameObject('/Width'): NumberObject(iw), NameObject('/Height'): NumberObject(ih),
                         NameObject('/ColorSpace'): NameObject('/DeviceGray'),
                         NameObject('/BitsPerComponent'): NumberObject(8),
                         NameObject('/Filter'): NameObject('/FlateDecode')})
    writer = PdfWriter()
    rgb_stream[NameObject('/SMask')] = writer._add_object(alpha_stream)
    image_ref = writer._add_object(rgb_stream)
    page = writer.add_blank_page(width=width, height=height)
    page[NameObject('/Resources')] = DictionaryObject({
        NameObject('/XObject'): DictionaryObject({NameObject('/Im1'): image_ref})
    })
    margin = 24
    x = {'left': margin, 'center': (width-iw)/2, 'right': width-iw-margin}.get(position.rsplit('-',1)[-1], (width-iw)/2)
    y = {'bottom': margin, 'middle': (height-ih)/2, 'top': height-ih-margin}.get(position.split('-')[0], (height-ih)/2)
    if position == 'center': x, y = (width-iw)/2, (height-ih)/2
    stream = DecodedStreamObject()
    stream.set_data(f'q {iw} 0 0 {ih} {x} {y} cm /Im1 Do Q'.encode('ascii'))
    page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO()
    writer.write(output)
    return PdfReader(io.BytesIO(output.getvalue())).pages[0]


def process(tool, upload, form, extra_files=None):
    if not upload or not upload.filename:
        raise ValueError('Choose a file first.')
    name = upload.filename.rsplit('/', 1)[-1].rsplit('\\', 1)[-1]
    data = upload.read(100 * 1024 * 1024 + 1)
    if len(data) > 100 * 1024 * 1024:
        raise ValueError('File exceeds 100 MB.')
    if tool == 'pdfeditor' and 'edits' in form:
        from services.pdfimage.pdf_editor import edit_pdf
        return io.BytesIO(edit_pdf(data, form['edits'], extra_files)), 'edited.pdf', 'application/pdf'
    out = io.BytesIO()
    pdf_tools = {'pdfrotate', 'pdfremovepages', 'pdforganize', 'pdfprotect',
                 'pdfwatermark', 'pdfpagenumber', 'pdfeditor',
                 'pdfmetadata', 'pdftextextractor'}
    if tool in pdf_tools:
        if not data.startswith(b'%PDF-'):
            raise ValueError('Choose a valid PDF file.')
        reader = _pdf_reader(data)
        count = len(reader.pages)
        if not count:
            raise ValueError('This PDF contains no pages.')
        if tool == 'pdfmetadata':
            metadata = reader.metadata
            details = {
                'filename': name,
                'file_size_bytes': len(data),
                'page_count': count,
                'pages': [{'page': i + 1,
                           'width_points': round(float(page.mediabox.width), 2),
                           'height_points': round(float(page.mediabox.height), 2),
                           'rotation_degrees': page.rotation}
                          for i, page in enumerate(reader.pages)],
                'document': {str(k).lstrip('/'): str(v) for k, v in metadata.items()} if metadata else {}
            }
            import json
            return io.BytesIO(json.dumps(details, indent=2).encode('utf-8')), 'metadata.json', 'application/json'
        if tool == 'pdftextextractor':
            text = '\n\n'.join(page.extract_text() or '' for page in reader.pages)
            return io.BytesIO(text.encode('utf-8')), f'{name.rsplit(".", 1)[0]}.txt', 'text/plain; charset=utf-8'
        if tool == 'pdforganize':
            source_values = [v.strip() for v in form.get('source_pages', '').split(',') if v.strip()]
            destination_values = [v.strip() for v in form.get('destination_pages', '').split(',') if v.strip()]
            try:
                sources = [int(v) - 1 for v in source_values]
                destinations = [int(v) - 1 for v in destination_values]
            except ValueError:
                raise ValueError('Enter valid source and destination page numbers.')
            if not sources or len(sources) != len(destinations):
                raise ValueError('Enter the same number of source and destination pages.')
            if len(set(sources)) != len(sources) or len(set(destinations)) != len(destinations):
                raise ValueError('Each source and destination page must be unique.')
            if len(set(sources + destinations)) != len(sources + destinations):
                raise ValueError('Use each page in only one source/destination pair.')
            if any(not 0 <= n < count for n in sources + destinations):
                raise ValueError(f'Page numbers must be between 1 and {count}.')
            order = list(range(count))
            for source, destination in zip(sources, destinations):
                order[source], order[destination] = order[destination], order[source]
            writer = PdfWriter()
            for index in order:
                writer.add_page(reader.pages[index])
        elif tool == 'pdfremovepages':
            remove = _page_indices(form.get('pages', ''), count)
            if not remove:
                raise ValueError('Choose at least one page to remove.')
            if len(remove) == count:
                raise ValueError('At least one page must remain in the PDF.')
            writer = PdfWriter()
            for index, page in enumerate(reader.pages):
                if index not in remove:
                    writer.add_page(page)
        else:
            writer = PdfWriter(clone_from=reader)
            if tool == 'pdfrotate':
                angle = int(form.get('angle', 90))
                if angle not in (90, 180, 270):
                    raise ValueError('Rotation must be 90, 180, or 270 degrees.')
                selected = _page_indices(form.get('pages', ''), count, empty_means_all=True)
                for index in selected:
                    writer.pages[index].rotate(angle)
            elif tool == 'pdfprotect':
                new_password = form.get('password', '')
                if len(new_password) < 1:
                    raise ValueError('Enter a password to protect the PDF.')
                writer.encrypt(user_password=new_password, owner_password=new_password, use_128bit=True)
            elif tool in ('pdfwatermark', 'pdfpagenumber', 'pdfeditor'):
                text = form.get('text', '').strip()
                watermark_type = form.get('watermark_type', 'text')
                watermark_image = (extra_files or {}).get('watermark_image')
                if tool == 'pdfwatermark' and watermark_type == 'image' and (not watermark_image or not watermark_image.filename):
                    raise ValueError('Choose a watermark image.')
                if tool == 'pdfwatermark' and watermark_type == 'image':
                    text = ''
                if tool in ('pdfwatermark', 'pdfeditor') and not text and not (tool == 'pdfwatermark' and watermark_type == 'image'):
                    raise ValueError('Enter the text to add to the PDF.')
                try:
                    size = max(6, min(100, int(form.get('font_size', 40 if tool == 'pdfwatermark' else 12))))
                except ValueError:
                    size = 40 if tool == 'pdfwatermark' else 12
                selected = set(range(count))
                if tool == 'pdfeditor':
                    try:
                        index = int(form.get('page', '1')) - 1
                        x, y = float(form.get('x', 72)), float(form.get('y', 72))
                    except ValueError:
                        raise ValueError('Enter a valid page and text position.')
                    if not 0 <= index < count:
                        raise ValueError(f'Page number must be between 1 and {count}.')
                    page = writer.pages[index]
                    if x < 0 or y < 0 or x > float(page.mediabox.width) or y > float(page.mediabox.height):
                        raise ValueError('Text position is outside the selected page.')
                    overlay = _text_overlay(float(page.mediabox.width), float(page.mediabox.height), text, x, y, size)
                    page.merge_page(overlay)
                    selected = set()
                elif tool == 'pdfwatermark':
                    try:
                        opacity = max(0.0, min(1.0, int(form.get('opacity', 35)) / 100))
                    except ValueError:
                        opacity = 0.35
                    position = form.get('position', 'center')
                    color_text = form.get('color', '#777777').lstrip('#')
                    if not re.fullmatch(r'[0-9a-fA-F]{6}', color_text):
                        color_text = '777777'
                    color = tuple(int(color_text[i:i+2], 16) / 255 for i in (0, 2, 4))
                    try:
                        image_scale = max(5, min(80, int(form.get('image_scale', 30))))
                    except ValueError:
                        image_scale = 30
                    image_data = watermark_image.read(20 * 1024 * 1024 + 1) if watermark_image and watermark_image.filename and watermark_type == 'image' else None
                    if image_data is not None and len(image_data) > 20 * 1024 * 1024:
                        raise ValueError('Watermark image must be 20 MB or smaller.')
                    for page in writer.pages:
                        page_width, page_height = float(page.mediabox.width), float(page.mediabox.height)
                        if image_data is not None:
                            overlay = _image_overlay(page_width, page_height, image_data, position, image_scale, opacity)
                        else:
                            text_width = min(page_width - 48, len(text) * size * 0.55)
                            x = {'left': 36, 'center': (page_width-text_width)/2, 'right': page_width-text_width-36}.get(position.rsplit('-', 1)[-1], (page_width-text_width)/2)
                            y = {'bottom': 36, 'middle': page_height/2, 'top': page_height-54}.get(position.split('-', 1)[0], page_height/2)
                            if position == 'center': x, y = (page_width-text_width)/2, page_height/2
                            overlay = _text_overlay(page_width, page_height, text, x, y, size,
                                                    rotation=45 if position == 'center' else 0,
                                                    color=color, opacity=opacity)
                        page.merge_page(overlay)
                else:
                    try:
                        start = max(1, int(form.get('start_number', '1')))
                    except ValueError:
                        start = 1
                    label_format = form.get('number_format', 'page')
                    if label_format not in ('page', 'page_total', 'number'):
                        label_format = 'page'
                    number_style = form.get('number_style', 'arabic')
                    if number_style not in ('arabic', 'roman_upper', 'roman_lower',
                                            'alpha_upper', 'alpha_lower'):
                        number_style = 'arabic'
                    pages_to_number = _page_indices(form.get('numbered_pages', ''), count,
                                                    empty_means_all=True)
                    position = form.get('number_position', 'bottom-center')
                    if position not in ('top-left', 'top-center', 'top-right',
                                        'middle-left', 'middle-center', 'middle-right',
                                        'bottom-left', 'bottom-center', 'bottom-right'):
                        position = 'bottom-center'
                    try:
                        margin = max(0, min(144, int(form.get('number_margin', '24'))))
                    except ValueError:
                        margin = 24
                    try:
                        color_hex = form.get('number_color', '#000000').lstrip('#')
                        if not re.fullmatch(r'[0-9a-fA-F]{6}', color_hex):
                            raise ValueError()
                        number_color = tuple(int(color_hex[i:i+2], 16) / 255 for i in (0, 2, 4))
                    except ValueError:
                        number_color = (0, 0, 0)
                    current_number = start
                    for index, page in enumerate(writer.pages):
                        if index not in pages_to_number:
                            continue
                        number = current_number
                        current_number += 1
                        formatted_number = _format_page_number(number, number_style)
                        formatted_total = _format_page_number(count, number_style)
                        text_number = (f'Page {formatted_number} of {formatted_total}' if label_format == 'page_total'
                                       else formatted_number if label_format == 'number'
                                       else f'Page {formatted_number}')
                        page_width, page_height = float(page.mediabox.width), float(page.mediabox.height)
                        font_size = size
                        text_width = len(text_number) * font_size * 0.55
                        vertical, horizontal = position.split('-', 1)
                        x = {'left': margin, 'center': (page_width-text_width)/2,
                             'right': page_width-text_width-margin}[horizontal]
                        y = {'bottom': margin, 'middle': (page_height-font_size)/2,
                             'top': page_height-margin-font_size}[vertical]
                        overlay = _text_overlay(page_width, page_height, text_number,
                                                max(0, x), max(0, y), font_size,
                                                color=number_color)
                        page.merge_page(overlay)
            else:
                raise ValueError('Tool is not available.')
        writer.write(out)
        output_name = {
            'pdfrotate': 'rotated.pdf', 'pdfremovepages': 'pages-removed.pdf',
            'pdforganize': 'organized.pdf', 'pdfprotect': 'protected.pdf',
            'pdfwatermark': 'watermarked.pdf',
            'pdfpagenumber': 'numbered.pdf', 'pdfeditor': 'edited.pdf'
        }.get(tool, 'processed.pdf')
        return out, output_name, 'application/pdf'
    if tool in ('pdfsplit', 'pdfcompress'):
        if not data.startswith(b'%PDF-'):
            raise ValueError('Choose a valid PDF file.')
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ValueError('Password-protected PDFs are not supported.')
        writer = PdfWriter()
        if tool == 'pdfsplit':
            ranges = form.get('pages', '1').split(',')
            selected = set()
            for part in ranges:
                match = re.fullmatch(r'\s*(\d+)\s*(?:-\s*(\d+)\s*)?', part)
                if not match:
                    raise ValueError('Enter pages like 1-3,5.')
                start, end = int(match[1]), int(match[2] or match[1])
                if start < 1 or end < start or end > len(reader.pages):
                    raise ValueError(f'Page range must be between 1 and {len(reader.pages)}.')
                selected.update(range(start - 1, end))
            for index in sorted(selected):
                writer.add_page(reader.pages[index])
        else:
            # Clone first so image XObjects can be safely replaced in the writer.
            writer = PdfWriter(clone_from=reader)
            for page in writer.pages:
                for image_file in page.images:
                    try:
                        image = image_file.image
                        if image is None or image_file.is_inline:
                            continue
                        image = image.copy()
                        image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
                        if image.mode in ('RGB', 'L'):
                            image_file.replace(image, quality=65, optimize=True)
                        elif image.mode in ('RGBA', 'LA'):
                            image_file.replace(image, optimize=True)
                    except Exception:
                        # Unsupported images are retained as-is.
                        continue
                try:
                    page.compress_content_streams()
                except Exception:
                    pass
            try:
                writer.compress_identical_objects(remove_identicals=True, remove_orphans=True)
            except Exception:
                pass
        writer.write(out)
        if tool == 'pdfcompress' and out.tell() >= len(data):
            # Rewriting PDFs can add structural overhead; never return a larger file.
            out = io.BytesIO(data)
        return out, 'split.pdf' if tool == 'pdfsplit' else 'compressed.pdf', 'application/pdf'
    if tool in ('imagecompress', 'imageresize', 'imagebackgroundremove'):
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        fmt = (form.get('format') or ('PNG' if tool == 'imagebackgroundremove' else image.format or 'JPEG')).upper()
        fmt = {'JPG': 'JPEG'}.get(fmt, fmt)
        if fmt not in ('JPEG', 'PNG', 'WEBP'):
            fmt = 'PNG'
        if tool == 'imageresize':
            try:
                width, height = int(form.get('width', 0)), int(form.get('height', 0))
            except ValueError:
                raise ValueError('Enter valid width and height in pixels.')
            if not (1 <= width <= 10000 and 1 <= height <= 10000):
                raise ValueError('Width and height must be from 1 to 10000 pixels.')
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
        if tool == 'imagebackgroundremove':
            image = image.convert('RGBA')
            px, width, height = image.load(), *image.size
            corners = [px[0, 0][:3], px[width-1, 0][:3], px[0, height-1][:3], px[width-1, height-1][:3]]
            background = tuple(sorted(c[i] for c in corners)[2] for i in range(3))
            tolerance = max(0, min(180, int(form.get('tolerance', 38))))
            queue, visited = deque(), bytearray(width * height)
            for x in range(width):
                queue.extend(((x, 0), (x, height-1)))
            for y in range(height):
                queue.extend(((0, y), (width-1, y)))
            while queue:
                x, y = queue.popleft()
                pos = y * width + x
                if visited[pos]:
                    continue
                visited[pos] = 1
                r, g, b, alpha = px[x, y]
                if sum((v - q) ** 2 for v, q in zip((r, g, b), background)) > tolerance ** 2 * 3:
                    continue
                px[x, y] = (r, g, b, 0)
                if x: queue.append((x-1, y))
                if x+1 < width: queue.append((x+1, y))
                if y: queue.append((x, y-1))
                if y+1 < height: queue.append((x, y+1))
            fmt = 'PNG'
        if fmt == 'JPEG' and image.mode not in ('RGB', 'L'):
            image = image.convert('RGB')
        try:
            quality = max(10, min(95, int(form.get('quality', 82))))
        except ValueError:
            quality = 82
        image.save(out, format=fmt, quality=quality, optimize=True)
        extension = fmt.lower().replace('jpeg', 'jpg')
        mime = {'JPEG': 'image/jpeg', 'PNG': 'image/png', 'WEBP': 'image/webp'}[fmt]
        return out, f'{name.rsplit(".", 1)[0]}.{extension}', mime
    if tool == 'pdftoword':
        if not data.startswith(b'%PDF-'):
            raise ValueError('Choose a valid PDF file.')
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ValueError('Password-protected PDFs are not supported.')
        page_contents = []
        for page in reader.pages:
            page_lines = (page.extract_text() or '').splitlines()
            page_images = []
            for image_file in page.images:
                try:
                    pil = image_file.image
                    if pil is None:
                        pil = PILImage.open(io.BytesIO(image_file.data))
                    pil = pil.copy()
                    ext = 'png' if pil.mode in ('RGBA', 'LA', 'P') else 'jpeg'
                    stream = io.BytesIO()
                    if ext == 'jpeg':
                        if pil.mode not in ('RGB', 'L'):
                            pil = pil.convert('RGB')
                        pil.save(stream, 'JPEG', quality=90, optimize=True)
                    else:
                        pil.save(stream, 'PNG', optimize=True)
                    page_images.append((ext, stream.getvalue(), pil.width, pil.height))
                except Exception:
                    continue
            page_contents.append((page_lines, page_images))
        body_parts = []
        rel_parts, media_parts = [], []
        image_no = 0
        for page_lines, page_images in page_contents:
            for line in page_lines:
                body_parts.append('<w:p><w:r><w:t xml:space="preserve">' + html.escape(line) + '</w:t></w:r></w:p>')
            for ext, image_data, width, height in page_images:
                image_no += 1
                rid = f'rId{image_no}'
                cx = min(5_500_000, max(1, width * 9525))
                cy = max(1, round(height * cx / max(1, width * 9525)))
                drawing = (
                    '<w:p><w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
                    f'distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{image_no}" name="Image {image_no}"/>'
                    '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                    '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name="image"/><pic:cNvPicPr/></pic:nvPicPr>'
                    '<pic:blipFill><a:blip r:embed="' + rid + '" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/>'
                    '<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="' + str(cx) + '" cy="' + str(cy) + '"/></a:xfrm>'
                    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
                )
                body_parts.append(drawing)
                rel_parts.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image{image_no}.{ext}"/>')
                media_parts.append((f'word/media/image{image_no}.{ext}', image_data))
        body = ''.join(body_parts)
        doc = f'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>{body}<w:sectPr/></w:body></w:document>'
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="jpeg" ContentType="image/jpeg"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            archive.writestr('_rels/.rels', '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
            archive.writestr('word/document.xml', doc)
            if rel_parts:
                archive.writestr('word/_rels/document.xml.rels', '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + ''.join(rel_parts) + '</Relationships>')
            for path, image_data in media_parts:
                archive.writestr(path, image_data)
        return out, 'converted.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    if tool == 'wordtopdf':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                root = ET.fromstring(archive.read('word/document.xml'))
        except (zipfile.BadZipFile, KeyError, ET.ParseError):
            raise ValueError('Choose a valid DOCX file.')
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        lines = [''.join(t.text or '' for t in p.findall('.//w:t', ns)) for p in root.findall('.//w:p', ns)]
        pages = [lines[i:i+48] for i in range(0, max(1, len(lines)), 48)]
        objects = ['<< /Type /Catalog /Pages 2 0 R >>', '']
        page_ids = []
        for group in pages:
            ops = []
            for line in group:
                safe = re.sub(r'[^\x20-\x7e]', '?', line).replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')
                ops.append(f'({safe}) Tj T*')
            content = 'BT /F1 11 Tf 50 790 Td 14 TL ' + ' '.join(ops) + ' ET'
            stream_id = len(objects) + 1
            objects.append(f'<< /Length {len(content)} >>\nstream\n{content}\nendstream')
            page_id = len(objects) + 1
            objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> /Contents {stream_id} 0 R >>')
            page_ids.append(page_id)
        objects[1] = f'<< /Type /Pages /Kids [{" ".join(f"{i} 0 R" for i in page_ids)}] /Count {len(page_ids)} >>'
        pdf, offsets = bytearray(b'%PDF-1.4\n'), [0]
        for i, obj in enumerate(objects, 1):
            offsets.append(len(pdf)); pdf.extend(f'{i} 0 obj\n{obj}\nendobj\n'.encode('latin-1'))
        xref = len(pdf)
        pdf.extend(f'xref\n0 {len(objects)+1}\n0000000000 65535 f \n'.encode())
        for off in offsets[1:]: pdf.extend(f'{off:010d} 00000 n \n'.encode())
        pdf.extend(f'trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF'.encode())
        return io.BytesIO(pdf), 'converted.pdf', 'application/pdf'
    raise ValueError('Tool is not available.')
