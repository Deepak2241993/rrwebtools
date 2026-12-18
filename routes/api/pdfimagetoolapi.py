from flask import Blueprint, jsonify, request

from helpers.request_helper import get_request_data

from flask import (
    send_file,
    current_app
)

from services.pdfimage.pdfmerge import (
    merge_pdf_files,
    get_output_filename
)

pdfimagetool = Blueprint('pdfimagetool', __name__)


@pdfimagetool.route('/process/<tool>', methods=['POST'])
def process_tool(tool):
    from services.pdfimage.utility_tools import process
    try:
        result, filename, mimetype = process(tool, request.files.get('file'), request.form,
                                             request.files)
        result.seek(0)
        response = send_file(result, mimetype=mimetype, as_attachment=True,
                             download_name=filename, max_age=0)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        if tool == 'pdfcompress':
            upload = request.files.get('file')
            upload.stream.seek(0, 2)
            response.headers['X-Original-Size'] = str(upload.stream.tell())
            response.headers['X-Output-Size'] = str(result.getbuffer().nbytes)
        return response
    except ValueError as exc:
        return jsonify(status=False, message=str(exc)), 400
    except Exception:
        current_app.logger.exception('PDF/image tool failed')
        return jsonify(status=False, message='Could not process this file. Check its format and try again.'), 400


for _api_path, _api_name, _api_endpoint in (
    ('pdf-split', 'Split PDF', 'pdfsplit'),
    ('pdf-compress', 'Compress PDF', 'pdfcompress'),
    ('pdf-to-word', 'PDF to Word', 'pdftoword'),
    ('pdf-to-image', 'PDF to Image', 'pdftoimage'),
    ('image-to-pdf', 'Image to PDF', 'imagetopdf'),
    ('word-to-pdf', 'Word to PDF', 'wordtopdf'),
    ('image-compress', 'Image Compressor', 'imagecompress'),
    ('image-resize', 'Image Resizer', 'imageresize'),
    ('image-background-remove', 'Background Remover', 'imagebackgroundremove'),
    ('pdf-rotate', 'Rotate PDF', 'pdfrotate'),
    ('pdf-remove-pages', 'Remove PDF Pages', 'pdfremovepages'),
    ('pdf-organize', 'Organize PDF', 'pdforganize'),
    ('pdf-protect', 'Protect PDF', 'pdfprotect'),
    ('pdf-watermark', 'PDF Watermark', 'pdfwatermark'),
    ('pdf-page-numbers', 'Add Page Numbers', 'pdfpagenumber'),
    ('pdf-editor', 'PDF Editor', 'pdfeditor'),
    ('pdf-metadata', 'PDF Metadata Viewer', 'pdfmetadata'),
    ('pdf-text-extract', 'PDF Text Extractor', 'pdftextextractor'),
):
    pdfimagetool.add_url_rule('/' + _api_path, endpoint=_api_endpoint,
                              view_func=process_tool, defaults={'tool': _api_endpoint},
                              methods=['POST'])


@pdfimagetool.route('/pdf-merge', methods=['POST'])
def pdfmerge():

    try:

        if (
            request.content_length is not None
            and request.content_length > 105 * 1024 * 1024
        ):

            return jsonify({

                'status': False,

                'message': 'Maximum upload size exceeded'

            }), 413

        files = request.files.getlist('files')

        filename = request.form.get(
            'filename',
            'merged.pdf'
        )

        filename = get_output_filename(filename)

        result = merge_pdf_files(files)

        response = send_file(

            result['file'],

            mimetype='application/pdf',

            as_attachment=True,

            download_name=filename,

            max_age=0

        )

        response.headers['Cache-Control'] = 'no-store'

        response.headers['X-Content-Type-Options'] = 'nosniff'

        response.headers['X-Total-Files'] = str(
            result['total_files']
        )

        response.headers['X-Total-Pages'] = str(
            result['total_pages']
        )

        response.headers['X-Original-Size'] = str(
            result['original_size']
        )

        response.headers['X-Output-Size'] = str(
            result['output_size']
        )

        return response

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'PDF merging failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to merge PDF files'

        }), 500
