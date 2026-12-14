from flask import Blueprint, jsonify
from helpers.request_helper import get_request_data

from flask import jsonify, current_app
from services.developer.jsonformatter import format_json
from xml.parsers.expat import ExpatError
from defusedxml.common import DefusedXmlException
from services.developer.xmltojson import (
    convert_xml_to_json
)
from services.developer.base64converter import (
    convert_base64
)
from services.developer.passwordgenerator import (
    generate_password,
    check_password_strength
)
from services.developer.hashgenerator import (
    generate_text_hash,
    generate_file_hash,
    verify_hash
)
from services.developer.qrcodegenerator import (
    generate_qrcode
)
from services.developer.apitester import (
    send_api_request
)

developertool = Blueprint('developertool', __name__)


@developertool.route(
    '/json-formatter',
    methods=['POST']
)
def jsonformatter():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    json_text = data.get('json_text', '')

    action = data.get('action', 'format')

    indent = data.get('indent', 4)

    sort_keys = data.get('sort_keys', False)

    if not isinstance(json_text, str):

        return jsonify({
            'status': False,
            'message': 'JSON input must be a string'
        }), 400

    if action not in (
        'format', 'minify', 'validate'
    ):

        return jsonify({
            'status': False,
            'message': 'Invalid action'
        }), 400

    if indent not in (2, 4, '\t'):

        return jsonify({
            'status': False,
            'message': 'Invalid indentation'
        }), 400

    if not isinstance(sort_keys, bool):

        return jsonify({
            'status': False,
            'message': 'Invalid sort option'
        }), 400

    try:

        result = format_json(
            json_text=json_text,
            action=action,
            indent=indent,
            sort_keys=sort_keys
        )

        return jsonify({

            'status': True,

            'message': 'Valid JSON',

            'data': result

        }), 200

    except json.JSONDecodeError as e:

        return jsonify({

            'status': False,

            'message': e.msg,

            'error': {

                'line': e.lineno,

                'column': e.colno,

                'position': e.pos

            }

        }), 400

    except (ValueError, RecursionError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'JSON formatter processing failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to process JSON'

        }), 500

    # XML to JSON Conversion Endpoint
@developertool.route(
    '/xml-to-json',
    methods=['POST']
)

def xmltojson():
    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    xml_text = data.get('xml_text', '')

    indent = data.get('indent', 4)

    minify = data.get('minify', False)

    if not isinstance(xml_text, str):

        return jsonify({
            'status': False,
            'message': 'XML input must be a string'
        }), 400

    if indent not in (2, 4, '\t'):

        return jsonify({
            'status': False,
            'message': 'Invalid indentation'
        }), 400

    if not isinstance(minify, bool):

        return jsonify({
            'status': False,
            'message': 'Invalid minify option'
        }), 400

    try:

        result = convert_xml_to_json(
            xml_text=xml_text,
            indent=indent,
            minify=minify
        )

        return jsonify({
            'status': True,
            'message': 'XML converted successfully',
            'data': result
        }), 200

    except ExpatError as e:

        return jsonify({
            'status': False,
            'message': str(e),
            'error': {
                'line': e.lineno,
                'column': e.offset + 1
            }
        }), 400

    except DefusedXmlException:

        return jsonify({
            'status': False,
            'message': (
                'DTD and XML entity declarations '
                'are not allowed for security reasons'
            )
        }), 400

    except (ValueError, RecursionError) as e:

        return jsonify({
            'status': False,
            'message': str(e)
        }), 400

    except Exception:

        current_app.logger.error(
            'XML to JSON conversion failed'
        )

        return jsonify({
            'status': False,
            'message': 'Unable to convert XML'
        }), 500


@developertool.route(
    '/base64-converter',
    methods=['POST']
)
def base64converter():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    text = data.get('text', '')

    action = data.get('action', 'encode')

    variant = data.get('variant', 'standard')

    padding = data.get('padding', True)

    if not isinstance(text, str):

        return jsonify({
            'status': False,
            'message': 'Input must be a string'
        }), 400

    if action not in ('encode', 'decode'):

        return jsonify({
            'status': False,
            'message': 'Invalid action'
        }), 400

    if variant not in ('standard', 'urlsafe'):

        return jsonify({
            'status': False,
            'message': 'Invalid Base64 variant'
        }), 400

    if not isinstance(padding, bool):

        return jsonify({
            'status': False,
            'message': 'Invalid padding option'
        }), 400

    try:

        result = convert_base64(
            text=text,
            action=action,
            variant=variant,
            padding=padding
        )

        return jsonify({

            'status': True,

            'message': 'Conversion successful',

            'data': result

        }), 200

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'Base64 conversion failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to process input'

        }), 500

    # Password Generator Endpoint
@developertool.route(
    '/password-generator',
    methods=['POST']
)
def passwordgenerator():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    options = {

        'uppercase': data.get('uppercase', True),

        'lowercase': data.get('lowercase', True),

        'numbers': data.get('numbers', True),

        'symbols': data.get('symbols', True),

        'exclude_similar': data.get(
            'exclude_similar', True
        )

    }

    if not all(
        isinstance(value, bool)
        for value in options.values()
    ):

        return jsonify({
            'status': False,
            'message': 'Invalid password options'
        }), 400

    try:

        result = generate_password(

            length=data.get('length', 20),

            quantity=data.get('quantity', 1),

            **options

        )

        response = jsonify({

            'status': True,

            'message': 'Password generated successfully',

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'Password generation failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to generate password'

        }), 500

# Hash Generator
@developertool.route(
    '/hash-generator',
    methods=['POST']
)
def hashgenerator():

    try:

        data = get_request_data()

        if not isinstance(data, dict):

            raise ValueError('Invalid request data')

        text = data.get('text', '')

        algorithm = data.get('algorithm', 'all')

        result = generate_text_hash(
            text,
            algorithm
        )

        response = jsonify({

            'status': True,

            'message': 'Hash generated successfully',

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except (ValueError, TypeError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'Hash generation failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to generate hash'

        }), 500

# hase File Generator 
@developertool.route(
    '/file-hash-generator',
    methods=['POST']
)
def filehashgenerator():

    # Reject oversized requests before parsing files

    if (
        request.content_length is not None
        and request.content_length > 21 * 1024 * 1024
    ):

        return jsonify({

            'status': False,

            'message': 'Request size exceeds limit'

        }), 413

    try:

        file = request.files.get('file')

        algorithm = request.form.get(
            'algorithm',
            'all'
        )

        if file is None or not file.filename:

            raise ValueError('Please select a file')

        result = generate_file_hash(

            file,

            algorithm

        )

        response = jsonify({

            'status': True,

            'message': 'File hash generated successfully',

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except (ValueError, TypeError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'File hash generation failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to generate file hash'

        }), 500 
# Hase Verify api
@developertool.route(
    '/hash-checker',
    methods=['POST']
)
def hashchecker():

    try:

        data = get_request_data()

        if not isinstance(data, dict):

            raise ValueError('Invalid request data')

        result = verify_hash(

            text=data.get('text', ''),

            expected_hash=data.get('hash', ''),

            algorithm=data.get('algorithm', 'sha256')

        )

        response = jsonify({

            'status': True,

            'message': (

                'Hash matched successfully'

                if result['matched']

                else 'Hash does not match'

            ),

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except (ValueError, TypeError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'Hash verification failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to verify hash'

        }), 500

# QR Generate
@developertool.route(
    '/qr-code-generator',
    methods=['POST']
)
def qrcodegenerator():

    try:

        data = get_request_data()

        if not isinstance(data, dict):

            raise ValueError('Invalid request data')

        result = generate_qrcode(

            data=data.get('data', ''),

            size=data.get('size', 512),

            foreground=data.get(
                'foreground',
                '#000000'
            ),

            background=data.get(
                'background',
                '#ffffff'
            ),

            error_correction=data.get(
                'error_correction',
                'M'
            ),

            margin=data.get('margin', 4)

        )

        response = jsonify({

            'status': True,

            'message': 'QR Code generated successfully',

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except (ValueError, TypeError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'QR Code generation failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to generate QR Code'

        }), 500

# For API Testing 
@developertool.route(
    '/api-tester',
    methods=['POST']
)
def apitester():

    # JSON escaping can increase the request size

    if (
        request.content_length is not None
        and request.content_length > 8 * 1024 * 1024
    ):

        return jsonify({

            'status': False,

            'message': 'Request size exceeds limit'

        }), 413

    try:

        data = get_request_data()

        if not isinstance(data, dict):

            raise ValueError('Invalid request data')

        result = send_api_request(

            url=data.get('url', ''),

            method=data.get('method', 'GET'),

            headers=data.get('headers', {}),

            body=data.get('body')

        )

        response = jsonify({

            'status': True,

            'message': 'API response received',

            'data': result

        })

        response.headers['Cache-Control'] = 'no-store'

        return response, 200

    except (ValueError, TypeError) as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.error(
            'API testing request failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to process API request'

        }), 500 
    
# Html formator
