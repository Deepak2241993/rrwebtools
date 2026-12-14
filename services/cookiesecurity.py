import socket
import urllib3
import certifi

from urllib.parse import urlparse, urljoin, urlunparse

from services.httpsredirect import validate_url


MAX_REDIRECTS = 5

REDIRECT_CODES = [301, 302, 303, 307, 308]


# Retrieve cookie headers from website
def get_cookie_headers(url):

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
                'User-Agent': 'RRInfo-Cookie-Checker/1.0'
            },
            redirect=False,
            retries=False,
            preload_content=False
        )

        return {
            "status_code": response.status,
            "location": response.headers.get('Location'),
            "cookies": response.headers.getlist('Set-Cookie')
        }

    finally:

        if response is not None:
            response.close()

        pool.close()


# Analyze individual cookie
def analyze_cookie(cookie_header, source_url):

    parts = cookie_header.split(';')

    cookie_name, separator, cookie_value = (
        parts[0].strip().partition('=')
    )

    if not separator or not cookie_name:
        return None

    attributes = {}

    for part in parts[1:]:

        key, separator, value = part.strip().partition('=')

        attributes[key.lower()] = (
            value.strip() if separator else True
        )

    # Security attributes
    secure = 'secure' in attributes

    http_only = 'httponly' in attributes

    same_site = attributes.get('samesite', 'Not Set')

    domain = attributes.get('domain')

    path = attributes.get('path')

    expires = attributes.get('expires')

    max_age = attributes.get('max-age')

    # Cookie type
    cookie_type = (
        'Persistent'
        if expires is not None or max_age is not None
        else 'Session'
    )

    issues = []

    score = 0

    # Secure attribute
    if secure:

        score += 1

    else:

        issues.append(
            "Secure attribute is missing"
        )

    # HttpOnly attribute
    if http_only:

        score += 1

    else:

        issues.append(
            "HttpOnly attribute is missing"
        )

    # SameSite attribute
    same_site_value = str(same_site).lower()

    if same_site_value in ('strict', 'lax'):

        score += 1

    elif same_site_value == 'none':

        if secure:

            score += 1

        else:

            issues.append(
                "SameSite=None requires Secure attribute"
            )

    elif same_site_value == 'not set':

        issues.append(
            "SameSite attribute is missing"
        )

    else:

        issues.append(
            "Invalid SameSite attribute"
        )

    # Cookie transmitted from HTTP
    if urlparse(source_url).scheme == 'http':

        issues.append(
            "Cookie was set over an unencrypted HTTP connection"
        )

    # Check __Secure- cookie prefix
    if cookie_name.startswith('__Secure-'):

        if (
            not secure
            or urlparse(source_url).scheme != 'https'
        ):

            issues.append(
                "__Secure- cookie requires HTTPS and Secure"
            )

    # Check __Host- cookie prefix
    if cookie_name.startswith('__Host-'):

        if (
            not secure
            or domain is not None
            or path != '/'
            or urlparse(source_url).scheme != 'https'
        ):

            issues.append(
                "__Host- cookie requires HTTPS, Secure, "
                "Path=/ and no Domain attribute"
            )

    # Determine cookie security status
    if not issues:

        status = "Passed"

    elif score == 0:

        status = "Needs Review"

    else:

        status = "Warning"

    return {
    "name": cookie_name,

    "value": cookie_value,

    "source_url": source_url,

    "secure": secure,

    "http_only": http_only,

    "same_site": same_site,

    "domain": domain,

    "path": path,

    "expires": expires,

    "max_age": max_age,

    "cookie_type": cookie_type,

    "security_score": round((score / 3) * 100, 2),

    "issues": issues,

    "status": status
    }   


# Main Cookie Security Checker
def check_cookie_security(url):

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

        # Default to HTTPS
        if '://' not in url:

            url = 'https://' + url

        current_url = urlparse(url)._replace(
            fragment=''
        ).geturl()

        original_url = current_url

        visited_urls = set()

        cookies = []

        redirect_count = 0

        final_status_code = None

        completed = False

        warnings = []

        while True:

            # Detect redirect loop
            if current_url in visited_urls:

                warnings.append("Redirect loop detected")
                break

            visited_urls.add(current_url)

            response = get_cookie_headers(current_url)

            final_status_code = response['status_code']

            # Analyze cookies from each response
            for cookie_header in response['cookies']:

                cookie = analyze_cookie(
                    cookie_header,
                    current_url
                )

                if cookie is not None:

                    cookies.append(cookie)

            # Check redirect
            if final_status_code not in REDIRECT_CODES:

                completed = True
                break

            location = response['location']

            if not location:

                warnings.append(
                    "Redirect location is missing"
                )

                break

            if redirect_count >= MAX_REDIRECTS:

                warnings.append(
                    "Maximum redirect limit exceeded"
                )

                break

            next_url = urljoin(current_url, location)

            next_url = urlparse(next_url)._replace(
                fragment=''
            ).geturl()

            current_url = next_url

            redirect_count += 1

        # Calculate summary
        total_cookies = len(cookies)

        secure_cookies = sum(
            1 for cookie in cookies
            if cookie['secure']
        )

        http_only_cookies = sum(
            1 for cookie in cookies
            if cookie['http_only']
        )

        same_site_cookies = sum(
            1 for cookie in cookies
            if str(cookie['same_site']).lower()
            in ('strict', 'lax', 'none')
        )

        passed_cookies = sum(
            1 for cookie in cookies
            if cookie['status'] == 'Passed'
        )

        warning_cookies = total_cookies - passed_cookies

        overall_score = None

        if total_cookies > 0:

            overall_score = round(
                sum(
                    cookie['security_score']
                    for cookie in cookies
                ) / total_cookies,
                2
            )

        # Overall status
        if not completed:

            status = "Incomplete Check"

        elif total_cookies == 0:

            status = "No Cookies Found"

        elif warning_cookies == 0:

            status = "All Basic Checks Passed"

        else:

            status = "Cookie Security Improvements Required"

        return {

            "original_url": original_url,

            "final_url": current_url,

            "status_code": final_status_code,

            "total_cookies": total_cookies,

            "secure_cookies": secure_cookies,

            "http_only_cookies": http_only_cookies,

            "same_site_cookies": same_site_cookies,

            "passed_cookies": passed_cookies,

            "warning_cookies": warning_cookies,

            "security_score": overall_score,

            "redirect_count": redirect_count,

            "completed": completed,

            "cookies": cookies,

            "warnings": warnings,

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