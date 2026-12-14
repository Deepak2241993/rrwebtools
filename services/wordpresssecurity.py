import socket
import re
import json
import urllib3
import certifi

from bs4 import BeautifulSoup

from urllib.parse import (
    urlparse,
    urljoin,
    urlunparse
)

from services.httpsredirect import validate_url


MAX_REDIRECTS = 3

MAX_BODY_SIZE = 512 * 1024

REDIRECT_CODES = [301, 302, 303, 307, 308]


SECURITY_HEADERS = [
    'Strict-Transport-Security',
    'Content-Security-Policy',
    'X-Content-Type-Options',
    'X-Frame-Options',
    'Referrer-Policy',
    'Permissions-Policy'
]


# Send safe HTTP request
def fetch_page(url):

    visited_urls = set()

    for step in range(MAX_REDIRECTS + 1):

        if url in visited_urls:

            raise ValueError("Redirect loop detected")

        visited_urls.add(url)

        parsed, hostname, public_ip, port = validate_url(url)

        timeout = urllib3.Timeout(
            connect=5,
            read=5
        )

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

        else:

            pool = urllib3.HTTPConnectionPool(
                host=public_ip,
                port=port,
                timeout=timeout
            )

        path = urlunparse((
            '',
            '',
            parsed.path or '/',
            parsed.params,
            parsed.query,
            ''
        ))

        path = '/' + path.lstrip('/')

        response = None

        try:

            response = pool.request(
                'GET',
                path,
                headers={
                    'Host': hostname,
                    'User-Agent': 'RRInfo-WordPress-Checker/1.0',
                    'Accept-Encoding': 'identity'
                },
                redirect=False,
                retries=False,
                preload_content=False
            )

            status_code = response.status

            location = response.headers.get('Location')

            if status_code in REDIRECT_CODES and location:

                if step >= MAX_REDIRECTS:

                    raise ValueError(
                        "Maximum redirect limit exceeded"
                    )

                url = urljoin(url, location)

                url = urlparse(url)._replace(
                    fragment=''
                ).geturl()

                continue

            headers = {
                key.lower(): value
                for key, value in response.headers.items()
                if key.lower() != 'set-cookie'
            }

            cookies = response.headers.getlist('Set-Cookie')

            body = response.read(
                MAX_BODY_SIZE,
                decode_content=False
            )

            return {
                "url": url,
                "status_code": status_code,
                "headers": headers,
                "cookies": cookies,
                "body": body.decode(
                    'utf-8',
                    errors='replace'
                )
            }

        finally:

            if response is not None:

                response.close()

            pool.close()

    raise ValueError("Unable to complete request")


# Detect WordPress
def detect_wordpress(html, headers):

    soup = BeautifulSoup(html, 'html.parser')

    evidence = []

    version = None

    # Check WordPress resource paths
    if 'wp-content/' in html.lower():

        evidence.append("wp-content path found")

    if 'wp-includes/' in html.lower():

        evidence.append("wp-includes path found")

    # Check REST API discovery header
    if 'api.w.org' in headers.get('link', '').lower():

        evidence.append("WordPress REST API header found")

    # Check REST API discovery link
    api_link = soup.find(
        'link',
        rel='https://api.w.org/'
    )

    if api_link:

        evidence.append("WordPress REST API link found")

    # Check generator meta tag
    generator = soup.find(
        'meta',
        attrs={'name': 'generator'}
    )

    generator_value = None

    if generator:

        generator_value = generator.get('content', '')

        if 'wordpress' in generator_value.lower():

            evidence.append("WordPress generator tag found")

            match = re.search(
                r'WordPress\s+(\d+(?:\.\d+)+)',
                generator_value,
                re.IGNORECASE
            )

            if match:

                version = match.group(1)

    return {

        "detected": len(evidence) > 0,

        "version": version,

        "generator": generator_value,

        "evidence": evidence

    }


# Check security headers
def check_security_headers(headers):

    present = []

    missing = []

    for header in SECURITY_HEADERS:

        if headers.get(header.lower()):

            present.append({
                "name": header,
                "value": headers[header.lower()]
            })

        else:

            missing.append(header)

    return {

        "present": present,

        "missing": missing,

        "present_count": len(present),

        "missing_count": len(missing)

    }


# Check cookie attributes without exposing values
def check_cookies(cookies):

    result = []

    for cookie in cookies:

        parts = cookie.split(';')

        name, separator, value = (
            parts[0].strip().partition('=')
        )

        if not separator or not name:

            continue

        attributes = {}

        for part in parts[1:]:

            key, separator, value = (
                part.strip().partition('=')
            )

            attributes[key.lower()] = (
                value.strip() if separator else True
            )

        result.append({

            "name": name,

            "secure": 'secure' in attributes,

            "http_only": 'httponly' in attributes,

            "same_site": attributes.get(
                'samesite',
                'Not Set'
            )

        })

    return result


# Check publicly accessible WordPress endpoint
def check_endpoint(url, endpoint_type):

    try:

        response = fetch_page(url)

        status_code = response['status_code']

        body = response['body']

        body_lower = body.lower()

        detected = False

        # XML-RPC endpoint
        if endpoint_type == 'xmlrpc':

            detected = (
                status_code in (200, 405)
                and 'xml-rpc server accepts post requests only'
                in body_lower
            )

        # REST API endpoint
        elif endpoint_type == 'rest_api':

            if status_code == 200:

                try:

                    data = json.loads(body)

                    detected = (
                        isinstance(data, dict)
                        and 'namespaces' in data
                        and 'routes' in data
                    )

                except (ValueError, TypeError):

                    detected = False

        # WordPress readme file
        elif endpoint_type == 'readme':

            detected = (
                status_code == 200
                and 'wordpress' in body_lower
                and (
                    'installation' in body_lower
                    or 'first things first' in body_lower
                )
            )

        # Directory listing
        elif endpoint_type == 'directory_listing':

            soup = BeautifulSoup(
                body,
                'html.parser'
            )

            title = (
                soup.title.get_text(strip=True).lower()
                if soup.title
                else ''
            )

            detected = (
                status_code == 200
                and title.startswith('index of')
            )

        # Determine endpoint status
        if detected:

            status = "Detected"

        elif status_code in (401, 403):

            status = "Restricted"

        elif status_code in (404, 410):

            status = "Not Found"

        else:

            status = "Not Confirmed"

        return {

            "url": url,

            "final_url": response['url'],

            "status_code": status_code,

            "detected": detected,

            "status": status

        }

    except (
        ValueError,
        OSError,
        urllib3.exceptions.HTTPError
    ):

        return {

            "url": url,

            "final_url": None,

            "status_code": None,

            "detected": None,

            "status": "Unable to Check"

        }


# Main WordPress Security Checker
def check_wordpress_security(url):

    try:

        if not isinstance(url, str) or not url.strip():

            return {
                "error": "Please enter a website URL"
            }

        url = url.strip()

        if len(url) > 2048:

            return {
                "error": "Website URL is too long"
            }

        if '://' not in url:

            url = 'https://' + url

        # Fetch homepage
        homepage = fetch_page(url)

        final_url = homepage['url']

        html = homepage['body']

        headers = homepage['headers']

        parsed = urlparse(final_url)

        # Check HTTPS
        https_enabled = parsed.scheme == 'https'

        # Detect WordPress
        wordpress = detect_wordpress(
            html,
            headers
        )

        # Check security headers
        security_headers = check_security_headers(
            headers
        )

        # Check cookie security
        cookies = check_cookies(
            homepage['cookies']
        )

        recommendations = []

        checks = []

        # Add HTTPS check
        checks.append({

            "name": "HTTPS Security",

            "status": (
                "Passed"
                if https_enabled
                else "Warning"
            ),

            "message": (
                "Final response uses verified HTTPS"
                if https_enabled
                else "Final response uses HTTP"
            )

        })

        if not https_enabled:

            recommendations.append(
                "Enable HTTPS with a valid SSL certificate."
            )

        # Check important security headers
        for header in SECURITY_HEADERS:

            present = bool(
                headers.get(header.lower())
            )

            checks.append({

                "name": header,

                "status": (
                    "Passed"
                    if present
                    else "Warning"
                ),

                "message": (
                    "Header is present"
                    if present
                    else "Header is missing"
                )

            })

            if not present:

                recommendations.append(
                    f"Review and configure the {header} header."
                )

        # WordPress-specific checks
        endpoints = {}

        if wordpress['detected']:

            # Support root and subdirectory installations
            base_url = urlunparse((
                parsed.scheme,
                parsed.netloc,
                parsed.path.rstrip('/') + '/',
                '',
                '',
                ''
            ))

            endpoint_paths = {

                "xmlrpc": "xmlrpc.php",

                "rest_api": "wp-json/",

                "readme": "readme.html",

                "directory_listing": "wp-content/uploads/"

            }

            for name, path in endpoint_paths.items():

                endpoint_url = urljoin(
                    base_url,
                    path
                )

                endpoints[name] = check_endpoint(
                    endpoint_url,
                    name
                )

            # WordPress version disclosure
            checks.append({

                "name": "WordPress Version Disclosure",

                "status": (
                    "Warning"
                    if wordpress['version']
                    else "Passed"
                ),

                "message": (
                    "WordPress version is publicly disclosed"
                    if wordpress['version']
                    else "Version not detected in generator tag"
                )

            })

            if wordpress['version']:

                recommendations.append(
                    "Review WordPress core updates and unnecessary "
                    "version disclosure."
                )

            # XML-RPC
            if endpoints['xmlrpc']['detected']:

                recommendations.append(
                    "Restrict XML-RPC if it is not required "
                    "by your integrations."
                )

            # REST API
            if endpoints['rest_api']['detected']:

                recommendations.append(
                    "Review REST API permissions and ensure "
                    "private data requires authentication."
                )

            # Readme file
            if endpoints['readme']['detected']:

                recommendations.append(
                    "Consider restricting unnecessary public "
                    "WordPress readme files."
                )

            # Directory listing
            directory = endpoints['directory_listing']

            if directory['detected'] is True:

                directory_status = "Warning"

                recommendations.append(
                    "Disable directory listing on the web server."
                )

            elif directory['status'] == 'Restricted':

                directory_status = "Passed"

            else:

                directory_status = "Unknown"

            checks.append({

                "name": "Uploads Directory Listing",

                "status": directory_status,

                "message": directory['status']

            })

            recommendations.append(
                "Keep WordPress core, themes and plugins updated."
            )

            recommendations.append(
                "Enable administrator two-factor authentication "
                "and regular backups."
            )

        # Cookie recommendations
        for cookie in cookies:

            if not cookie['secure']:

                recommendations.append(
                    f"Review Secure attribute for cookie "
                    f"{cookie['name']}."
                )

            if not cookie['http_only']:

                recommendations.append(
                    f"Review whether cookie {cookie['name']} "
                    "requires HttpOnly."
                )

        # Calculate basic configuration score
        passed_checks = sum(
            1 for check in checks
            if check['status'] == 'Passed'
        )

        warning_checks = sum(
            1 for check in checks
            if check['status'] == 'Warning'
        )

        unknown_checks = sum(
            1 for check in checks
            if check['status'] == 'Unknown'
        )

        evaluated_checks = (
            passed_checks + warning_checks
        )

        security_score = (
            round(
                (passed_checks / evaluated_checks) * 100,
                2
            )
            if evaluated_checks
            else None
        )

        # Determine overall status
        if not wordpress['detected']:

            status = "WordPress Not Confirmed"

        elif warning_checks > 0:

            status = "Security Improvements Recommended"

        else:

            status = "Basic Checks Passed"

        return {

            "original_url": url,

            "final_url": final_url,

            "status_code": homepage['status_code'],

            "wordpress_detected": wordpress['detected'],

            "wordpress_version": wordpress['version'],

            "generator": wordpress['generator'],

            "detection_evidence": wordpress['evidence'],

            "https_enabled": https_enabled,

            "security_headers": security_headers,

            "endpoints": endpoints,

            "cookies": cookies,

            "total_checks": len(checks),

            "passed_checks": passed_checks,

            "warning_checks": warning_checks,

            "unknown_checks": unknown_checks,

            "security_score": security_score,

            "checks": checks,

            "recommendations": list(
                dict.fromkeys(recommendations)
            ),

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