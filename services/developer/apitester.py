import json
import time
import socket
import ipaddress
import re
import certifi
import urllib3

from urllib.parse import urlsplit
from urllib3.util import Timeout


ALLOWED_METHODS = {
    'GET',
    'POST',
    'PUT',
    'PATCH',
    'DELETE',
    'HEAD',
    'OPTIONS'
}

MAX_REQUEST_SIZE = 1024 * 1024

MAX_RESPONSE_SIZE = 2 * 1024 * 1024

MAX_URL_LENGTH = 8192

MAX_HEADERS = 30

REQUEST_TIMEOUT = 15


BLOCKED_HEADERS = {
    'host',
    'connection',
    'content-length',
    'transfer-encoding',
    'proxy-authorization',
    'proxy-connection',
    'upgrade',
    'te',
    'trailer',
    'expect',
    'accept-encoding',
    'forwarded',
    'x-forwarded-for',
    'x-forwarded-host',
    'x-forwarded-proto',
    'x-real-ip',
    'cookie'
}


# Validate URL and protect against SSRF

def validate_api_url(url):

    if not isinstance(url, str):

        raise ValueError('Invalid API URL')

    url = url.strip()

    if not url or len(url) > MAX_URL_LENGTH:

        raise ValueError('Invalid URL length')

    if any(ord(char) <= 32 or ord(char) == 127
           for char in url) or '\\' in url:

        raise ValueError('Invalid URL characters')

    parsed = urlsplit(url)

    if parsed.scheme not in ('http', 'https'):

        raise ValueError(
            'Only HTTP and HTTPS URLs are allowed'
        )

    if not parsed.hostname:

        raise ValueError('Invalid hostname')

    if parsed.username is not None or parsed.password is not None:

        raise ValueError(
            'Credentials inside URL are not allowed'
        )

    hostname = parsed.hostname.encode(
        'idna'
    ).decode('ascii')

    port = parsed.port or (
        443 if parsed.scheme == 'https' else 80
    )

    expected_port = (
        443 if parsed.scheme == 'https' else 80
    )

    if port != expected_port:

        raise ValueError(
            'Only standard HTTP and HTTPS ports are allowed'
        )

    # Resolve hostname

    try:

        addresses = socket.getaddrinfo(
            hostname,
            port,
            family=socket.AF_INET,
            type=socket.SOCK_STREAM
        )

    except socket.gaierror:

        raise ValueError(
            'Unable to resolve API hostname'
        )

    public_ips = []

    for address in addresses:

        ip = ipaddress.ip_address(
            address[4][0]
        )

        if (
            not ip.is_global
            or ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):

            raise ValueError(
                'Private and restricted IP addresses are blocked'
            )

        public_ips.append(str(ip))

    if not public_ips:

        raise ValueError('No public IP address found')

    return parsed, hostname, public_ips[0], port


# Validate request headers

def validate_headers(headers):

    if not isinstance(headers, dict):

        raise ValueError('Headers must be an object')

    if len(headers) > MAX_HEADERS:

        raise ValueError('Too many request headers')

    validated = {}

    seen = set()

    for key, value in headers.items():

        if not isinstance(key, str):

            raise ValueError('Invalid header name')

        if not isinstance(value, str):

            raise ValueError('Invalid header value')

        key = key.strip()

        if not re.fullmatch(
            r"[!#$%&'*+\-.^_`|~0-9A-Za-z]+",
            key
        ):

            raise ValueError('Invalid header name')

        if key.lower() in BLOCKED_HEADERS:

            raise ValueError(
                f'Header is not allowed: {key}'
            )

        if key.lower() in seen:

            raise ValueError('Duplicate request header')

        if len(key) > 128 or len(value) > 8192:

            raise ValueError('Header size exceeds limit')

        if any(
            ord(char) < 32 or ord(char) > 126
            for char in value
        ):

            raise ValueError('Invalid header characters')

        seen.add(key.lower())

        validated[key] = value

    return validated


# Send API Request

def send_api_request(
    url,
    method='GET',
    headers=None,
    body=None
):

    if not isinstance(method, str):

        raise ValueError('Invalid HTTP method')

    method = method.upper()

    if method not in ALLOWED_METHODS:

        raise ValueError('HTTP method is not allowed')

    headers = validate_headers(
        headers if headers is not None else {}
    )

    if body is not None:

        if not isinstance(body, str):

            raise ValueError('Request body must be text')

        body = body.encode('utf-8')

        if len(body) > MAX_REQUEST_SIZE:

            raise ValueError(
                'Maximum request body size is 1 MB'
            )

    if method in ('GET', 'HEAD') and body:

        raise ValueError(
            'Request body is not supported for this method'
        )

    start_time = time.perf_counter()

    parsed, hostname, public_ip, port = validate_api_url(url)

    # Connect to validated IP instead of resolving again

    if parsed.scheme == 'https':

        pool = urllib3.HTTPSConnectionPool(

            host=public_ip,

            port=port,

            server_hostname=hostname,

            assert_hostname=hostname,

            cert_reqs='CERT_REQUIRED',

            ca_certs=certifi.where()

        )

    else:

        pool = urllib3.HTTPConnectionPool(

            host=public_ip,

            port=port

        )

    headers['Host'] = hostname

    headers['Accept-Encoding'] = 'identity'

    request_path = parsed.path or '/'

    if parsed.query:

        request_path += '?' + parsed.query

    response = None

    try:

        response = pool.urlopen(

            method=method,

            url=request_path,

            headers=headers,

            body=body,

            timeout=Timeout(
                total=REQUEST_TIMEOUT,
                connect=5,
                read=5
            ),

            retries=False,

            redirect=False,

            preload_content=False,

            decode_content=False

        )

        # Read response in chunks

        chunks = []

        response_size = 0

        truncated = False

        for chunk in response.stream(
            16384,
            decode_content=False
        ):

            if time.perf_counter() - start_time > REQUEST_TIMEOUT:

                raise ValueError(
                    'API request time limit exceeded'
                )

            remaining = MAX_RESPONSE_SIZE - response_size

            if len(chunk) > remaining:

                chunks.append(chunk[:remaining])

                response_size += remaining

                truncated = True

                break

            chunks.append(chunk)

            response_size += len(chunk)

        raw_body = b''.join(chunks)

        content_type = response.headers.get(
            'Content-Type',
            ''
        )

        content_encoding = response.headers.get(
            'Content-Encoding',
            'identity'
        ).lower()

        is_json = False

        binary_response = False

        response_body = ''

        if content_encoding not in ('', 'identity'):

            binary_response = True

            response_body = (
                'Compressed response preview is not supported.'
            )

        else:

            try:

                response_body = raw_body.decode('utf-8')

            except UnicodeDecodeError:

                binary_response = True

                response_body = (
                    'Binary or non-UTF-8 response preview '
                    'is not supported.'
                )

        # Format JSON response

        if (
            not binary_response
            and not truncated
            and response_body
        ):

            try:

                json_data = json.loads(response_body)

                response_body = json.dumps(
                    json_data,
                    indent=4,
                    ensure_ascii=False
                )

                is_json = True

            except (ValueError, RecursionError):

                pass

        elapsed_time = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        response_headers = [

            {
                'key': key,
                'value': value
            }

            for key in response.headers

            for value in response.headers.getlist(key)

        ]

        return {

            'status_code': response.status,

            'status_text': str(response.reason or ''),

            'response_time': elapsed_time,

            'response_size': response_size,

            'content_type': content_type,

            'headers': response_headers,

            'body': response_body,

            'is_json': is_json,

            'truncated': truncated,

            'binary_response': binary_response,

            'redirect_blocked': (
                response.status in (301, 302, 303, 307, 308)
            )

        }

    except urllib3.exceptions.TimeoutError:

        raise ValueError('API request timed out')

    except urllib3.exceptions.SSLError:

        raise ValueError(
            'SSL certificate verification failed'
        )

    except urllib3.exceptions.HTTPError:

        raise ValueError(
            'Unable to connect to the target API'
        )

    finally:

        if response is not None:

            response.close()

        pool.close()