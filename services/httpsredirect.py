import socket
import ipaddress
import time
import urllib3
import certifi

from urllib.parse import urlparse, urljoin, urlunparse


MAX_REDIRECTS = 10

REDIRECT_CODES = [301, 302, 303, 307, 308]


# Validate URL and resolve public IPv4 address
def validate_url(url):

    parsed = urlparse(url)

    if (
        parsed.scheme not in ('http', 'https')
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("Invalid website URL")

    port = 443 if parsed.scheme == 'https' else 80

    if parsed.port not in (None, port):
        raise ValueError(
            "Only standard HTTP/HTTPS ports are allowed"
        )

    hostname = parsed.hostname.encode('idna').decode('ascii')

    # Resolve IPv4 addresses only
    addresses = socket.getaddrinfo(
        hostname,
        port,
        family=socket.AF_INET,
        type=socket.SOCK_STREAM
    )

    if not addresses:
        raise ValueError("No IPv4 address found")

    # Validate all resolved IPv4 addresses
    for address in addresses:

        ip = ipaddress.ip_address(address[4][0])

        print("Hostname:", hostname)
        print("Resolved IP:", ip)

        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
        ):
            raise ValueError(
                "Only public websites are allowed"
            )

    public_ip = addresses[0][4][0]

    return parsed, hostname, public_ip, port


# Send request to validated public IP
def send_request(url):

    parsed, hostname, public_ip, port = validate_url(url)

    timeout = urllib3.Timeout(
        connect=5,
        read=5
    )

    # Create HTTPS connection
    if parsed.scheme == 'https':

        pool = urllib3.HTTPSConnectionPool(
            host=public_ip,
            port=port,
            server_hostname=hostname,
            assert_hostname=hostname,
            cert_reqs='CERT_REQUIRED',
            ca_certs=certifi.where(),
            timeout=timeout
        )

    # Create HTTP connection
    else:

        pool = urllib3.HTTPConnectionPool(
            host=public_ip,
            port=port,
            timeout=timeout
        )

    # Prepare request path
    path = urlunparse((
        '',
        '',
        parsed.path or '/',
        parsed.params,
        parsed.query,
        ''
    ))

    # Ensure origin-form request path
    path = '/' + path.lstrip('/')

    response = None

    try:

        response = pool.request(
            'GET',
            path,
            headers={
                'Host': hostname,
                'User-Agent': 'RRInfo-HTTPS-Checker/1.0'
            },
            redirect=False,
            retries=False,
            preload_content=False
        )

        return {
            "status_code": response.status,
            "location": response.headers.get('Location')
        }

    finally:

        if response is not None:
            response.close()

        pool.close()


# Main HTTPS Redirect Checker
def check_https_redirect(url):

    start_time = time.monotonic()

    try:

        # Validate input
        if not isinstance(url, str) or not url.strip():

            return {
                "error": "Please enter a website URL"
            }

        url = url.strip()

        if len(url) > 2048:

            return {
                "error": "Website URL is too long"
            }

        # Add HTTP if scheme is missing
        if '://' not in url:

            url = 'http://' + url

        parsed = urlparse(url)

        if (
            parsed.scheme not in ('http', 'https')
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):

            return {
                "error": "Invalid website URL"
            }

        # Validate port
        if parsed.port not in (
            None,
            443 if parsed.scheme == 'https' else 80
        ):

            return {
                "error": "Invalid website port"
            }

        # Convert hostname to ASCII
        hostname = parsed.hostname.encode('idna').decode('ascii')

        # Always start checking with HTTP
        original_url = urlunparse((
            'http',
            hostname if ':' not in hostname else f'[{hostname}]',
            parsed.path or '/',
            parsed.params,
            parsed.query,
            ''
        ))

        current_url = original_url

        redirect_chain = []
        visited_urls = set()

        redirect_count = 0
        redirect_loop = False
        redirect_limit_exceeded = False
        https_downgrade = False

        final_status_code = None
        completed = False

        while True:

            # Detect redirect loop
            if current_url in visited_urls:

                redirect_loop = True
                break

            visited_urls.add(current_url)

            # Start request timer
            request_start = time.monotonic()

            # Send request
            response = send_request(current_url)

            # Calculate request response time
            response_time = round(
                (time.monotonic() - request_start) * 1000,
                2
            )

            status_code = response['status_code']
            location = response['location']

            final_status_code = status_code

            # Save redirect information
            redirect_chain.append({
                "url": current_url,
                "status_code": status_code,
                "location": location,
                "response_time_ms": response_time
            })

            # Check whether response is a redirect
            if status_code not in REDIRECT_CODES:

                completed = True
                break

            # Check redirect location
            if not location:

                break

            # Check maximum redirects
            if redirect_count >= MAX_REDIRECTS:

                redirect_limit_exceeded = True
                break

            # Generate next redirect URL
            next_url = urljoin(
                current_url,
                location
            )

            # Remove URL fragment
            next_url = urlparse(next_url)._replace(
                fragment=''
            ).geturl()

            # Detect HTTPS to HTTP downgrade
            if (
                urlparse(current_url).scheme == 'https'
                and urlparse(next_url).scheme == 'http'
            ):

                https_downgrade = True

            # Update current URL
            current_url = next_url

            redirect_count += 1

        # Check final HTTPS redirect status
        https_redirect = (
            completed
            and redirect_count > 0
            and urlparse(current_url).scheme == 'https'
        )

        # Determine final result status
        if redirect_loop:

            status = "Redirect Loop Detected"

        elif redirect_limit_exceeded:

            status = "Too Many Redirects"

        elif https_downgrade:

            status = "HTTPS Downgrade Detected"

        elif not completed:

            status = "Incomplete Redirect"

        elif https_redirect:

            status = "HTTPS Redirect Enabled"

        else:

            status = "HTTPS Redirect Not Enabled"

        # Calculate total response time
        total_response_time = round(
            (time.monotonic() - start_time) * 1000,
            2
        )

        # Return final response
        return {

            "original_url": original_url,

            "final_url": current_url,

            "https_redirect": https_redirect,

            "redirect_count": redirect_count,

            "final_status_code": final_status_code,

            "redirect_loop": redirect_loop,

            "redirect_limit_exceeded":
                redirect_limit_exceeded,

            "https_downgrade": https_downgrade,

            "completed": completed,

            "response_time_ms": total_response_time,

            "redirect_chain": redirect_chain,

            "status": status

        }

    except urllib3.exceptions.SSLError:

        return {
            "error": "SSL certificate verification failed"
        }

    except socket.gaierror:

        return {
            "error": "Domain not found or IPv4 address unavailable"
        }

    except urllib3.exceptions.TimeoutError:

        return {
            "error": "Website connection timed out"
        }

    except ValueError as e:

        return {
            "error": str(e)
        }

    except (urllib3.exceptions.HTTPError, OSError):

        return {
            "error": "Unable to connect to website"
        }