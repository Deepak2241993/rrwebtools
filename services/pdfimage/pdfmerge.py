import io
import re

from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError


MAX_FILES = 20

MAX_FILE_SIZE = 25 * 1024 * 1024

MAX_TOTAL_SIZE = 100 * 1024 * 1024

MAX_TOTAL_PAGES = 500

MAX_OUTPUT_SIZE = 150 * 1024 * 1024


# Validate Output Filename

def get_output_filename(filename):

    if not isinstance(filename, str):

        filename = 'merged'

    filename = filename.strip()

    filename = re.sub(
        r'\.pdf$',
        '',
        filename,
        flags=re.IGNORECASE
    )

    filename = re.sub(
        r'[^a-zA-Z0-9_-]',
        '_',
        filename
    )

    filename = filename[:100]

    return f'{filename or "merged"}.pdf'


# Merge PDF Files

def merge_pdf_files(files):

    if len(files) < 2:

        raise ValueError(
            'Please select at least two PDF files'
        )

    if len(files) > MAX_FILES:

        raise ValueError(
            'Maximum 20 PDF files are allowed'
        )

    writer = PdfWriter()

    total_size = 0

    total_pages = 0

    file_details = []

    input_streams = []

    output = io.BytesIO()

    try:

        for file in files:

            filename = file.filename or 'document.pdf'

            if not filename.lower().endswith('.pdf'):

                raise ValueError(
                    f'{filename} is not a PDF file'
                )

            # Read PDF with size limit

            content = file.stream.read(
                MAX_FILE_SIZE + 1
            )

            file_size = len(content)

            if file_size == 0:

                raise ValueError(
                    f'{filename} is empty'
                )

            if file_size > MAX_FILE_SIZE:

                raise ValueError(
                    f'{filename} exceeds 25 MB'
                )

            total_size += file_size

            if total_size > MAX_TOTAL_SIZE:

                raise ValueError(
                    'Total PDF size exceeds 100 MB'
                )

            # Check PDF Signature

            if not content.startswith(b'%PDF-'):

                raise ValueError(
                    f'{filename} is not a valid PDF file'
                )

            pdf_stream = io.BytesIO(content)

            input_streams.append(pdf_stream)

            try:

                reader = PdfReader(
                    pdf_stream,
                    strict=False
                )

                if reader.is_encrypted:

                    raise ValueError(
                        f'{filename} is password protected'
                    )

                page_count = len(reader.pages)

                if page_count == 0:

                    raise ValueError(
                        f'{filename} has no pages'
                    )

                total_pages += page_count

                if total_pages > MAX_TOTAL_PAGES:

                    raise ValueError(
                        'Maximum 500 pages are allowed'
                    )

                # Append PDF Pages

                writer.append(
                    reader,
                    import_outline=False
                )

                file_details.append({

                    'filename': filename,

                    'size': file_size,

                    'pages': page_count

                })

            except PdfReadError:

                raise ValueError(
                    f'Unable to read {filename}'
                )

        # Generate Merged PDF

        writer.write(output)

        output_size = output.tell()

        if output_size > MAX_OUTPUT_SIZE:

            raise ValueError(
                'Merged PDF exceeds output size limit'
            )

        output.seek(0)

        return {

            'file': output,

            'total_files': len(files),

            'total_pages': total_pages,

            'original_size': total_size,

            'output_size': output_size,

            'files': file_details

        }

    except Exception:

        output.close()

        raise

    finally:

        writer.close()

        for stream in input_streams:

            stream.close()