"""PDF compression with a lossless default and optional image reduction."""
import pymupdf as fitz


def compress_pdf(data, mode='lossless'):
    if mode not in ('lossless', 'balanced', 'small'):
        raise ValueError('Choose a valid compression mode.')
    if not data.startswith(b'%PDF-'):
        raise ValueError('Choose a valid PDF file.')
    try:
        with fitz.open(stream=data, filetype='pdf') as document:
            if document.needs_pass:
                raise ValueError('Password-protected PDFs are not supported.')
            lossless = document.tobytes(garbage=4, deflate=True, deflate_images=True,
                                        deflate_fonts=True, compression_effort=100, use_objstms=1)
        best, applied = min(((data, 'original'), (lossless, 'lossless')), key=lambda item: len(item[0]))
        if mode != 'lossless':
            settings = {'balanced': (85, 220, 180), 'small': (65, 160, 120)}
            quality, threshold, target = settings[mode]
            with fitz.open(stream=data, filetype='pdf') as document:
                document.rewrite_images(dpi_threshold=threshold, dpi_target=target, quality=quality,
                                        lossy=True, lossless=True, bitonal=False, color=True, gray=True)
                candidate = document.tobytes(garbage=4, deflate=True, deflate_images=True,
                                              deflate_fonts=True, compression_effort=100, use_objstms=1)
            if len(candidate) < len(best):
                best, applied = candidate, mode
        return best, applied
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError('Could not compress this PDF.') from exc
