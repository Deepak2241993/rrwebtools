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