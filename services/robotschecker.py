import time
import re
import urllib3
import certifi

from urllib.parse import urlparse, urljoin
from protego import Protego

from services.httpsredirect import validate_url


MAX_SIZE = 500 * 1024

MAX_REDIRECTS = 5

REDIRECT_CODES = (301, 302, 303, 307, 308)

USER_AGENTS = [
    'Googlebot',
    'Googlebot-Image',
    'Googlebot-News',
    'Bingbot',
    'DuckDuckBot',
    'YandexBot',
    'Baiduspider',
    'GPTBot',
    'OAI-SearchBot',
    'ClaudeBot',
    'PerplexityBot',
    'RRInfoBot'
]


def fetch_robots(url):

    started = time.monotonic()

    current_url = url

    redirects = []

    for attempt in range(MAX_REDIRECTS + 1):

        parsed, hostname, ip, port = validate_url(
            current_url
        )

        timeout = urllib3.Timeout(
            connect=5,
            read=5
        )

        if parsed.scheme == 'https':

            pool = urllib3.HTTPSConnectionPool(
                ip,
                port=port,
                server_hostname=hostname,
                assert_hostname=hostname,
                cert_reqs='CERT_REQUIRED',
                ca_certs=certifi.where(),
                timeout=timeout
            )

        else:

            pool = urllib3.HTTPConnectionPool(
                ip,
                port=port,
                timeout=timeout
            )

        response = None

        try:

            path = parsed.path or '/'

            if parsed.query:

                path += '?' + parsed.query

            response = pool.request(
                'GET',
                path,
                headers={
                    'Host': parsed.netloc,
                    'User-Agent': 'RRInfoBot/1.0',
                    'Accept': 'text/plain, */*',
                    'Accept-Encoding': 'identity'
                },
                redirect=False,
                retries=False,
                preload_content=False
            )

            status = response.status

            location = response.headers.get('Location')

            if status in REDIRECT_CODES and location:

                next_url = urljoin(
                    current_url,
                    location
                )

                redirects.append({
                    'from': current_url,
                    'to': next_url,
                    'status': status
                })

                current_url = next_url

                continue

            content_type = response.headers.get(
                'Content-Type', ''
            )

            body = response.read(
                MAX_SIZE + 1,
                decode_content=True
            )

            truncated = len(body) > MAX_SIZE

            body = body[:MAX_SIZE]

            return {
                'status_code': status,
                'final_url': current_url,
                'content_type': content_type,
                'content': body.decode(
                    'utf-8-sig',
                    errors='replace'
                ),
                'size_bytes': len(body),
                'truncated': truncated,
                'redirects': redirects,
                'response_time_ms': round(
                    (time.monotonic() - started) * 1000
                )
            }

        finally:

            if response is not None:

                response.close()

            pool.close()

    raise ValueError('Too many robots.txt redirects')


def parse_directives(content):

    directives = []

    warnings = []

    sitemaps = []

    agents = []

    allow_count = 0

    disallow_count = 0

    supported = {
        'user-agent',
        'allow',
        'disallow',
        'sitemap',
        'crawl-delay',
        'request-rate',
        'host'
    }

    for number, raw_line in enumerate(
        content.splitlines(), start=1
    ):

        line = raw_line.split('#', 1)[0].strip()

        if not line:

            continue

        if ':' not in line:

            warnings.append({
                'line': number,
                'message': 'Invalid directive syntax'
            })

            continue

        directive, value = line.split(':', 1)

        directive = directive.strip().lower()

        value = value.strip()

        directives.append({
            'line': number,
            'directive': directive,
            'value': value
        })

        if directive not in supported:

            warnings.append({
                'line': number,
                'message': (
                    'Unrecognized directive: ' + directive
                )
            })

        if directive == 'user-agent':

            if value:

                agents.append(value)

            else:

                warnings.append({
                    'line': number,
                    'message': 'Empty User-agent value'
                })

        elif directive == 'allow':

            allow_count += 1

        elif directive == 'disallow':

            disallow_count += 1

        elif directive == 'sitemap':

            parsed = urlparse(value)

            if (
                parsed.scheme in ('http', 'https')
                and parsed.hostname
            ):

                sitemaps.append(value)

            else:

                warnings.append({
                    'line': number,
                    'message': 'Invalid absolute sitemap URL'
                })

        elif directive == 'crawl-delay':

            try:

                if float(value) < 0:

                    raise ValueError()

            except ValueError:

                warnings.append({
                    'line': number,
                    'message': 'Invalid Crawl-delay value'
                })

        elif directive == 'host':

            warnings.append({
                'line': number,
                'message': 'Host is not a standard robots directive'
            })

    return {
        'directives': directives,
        'warnings': warnings,
        'sitemaps': list(dict.fromkeys(sitemaps)),
        'user_agents': list(dict.fromkeys(agents)),
        'allow_count': allow_count,
        'disallow_count': disallow_count
    }


def check_robots(
    url,
    test_path='/',
    user_agent='Googlebot'
):

    url = url.strip()

    if '://' not in url:

        url = 'https://' + url

    parsed, hostname, ip, port = validate_url(url)

    origin = f'{parsed.scheme}://{parsed.netloc}'

    robots_url = origin + '/robots.txt'

    test_url = urljoin(
        origin + '/',
        test_path
    )

    test_parsed = urlparse(test_url)

    if (
        test_parsed.scheme != parsed.scheme
        or test_parsed.netloc != parsed.netloc
    ):

        raise ValueError(
            'Test URL must belong to the same website'
        )

    fetched = fetch_robots(robots_url)

    status = fetched['status_code']

    content = fetched['content']

    recommendations = []

    checks = []

    details = {
        'directives': [],
        'warnings': [],
        'sitemaps': [],
        'user_agents': [],
        'allow_count': 0,
        'disallow_count': 0
    }

    is_html = bool(
        re.search(
            r'^\s*(?:<!doctype\s+html|<html\b)',
            content,
            re.IGNORECASE
        )
    )

    if status == 200 and not is_html:

        details = parse_directives(content)

        parser = Protego.parse(content)

        available = True

        for agent in dict.fromkeys(
            USER_AGENTS + [user_agent]
        ):

            allowed = parser.can_fetch(
                test_url,
                agent
            )

            checks.append({
                'user_agent': agent,
                'allowed': allowed,
                'crawl_delay': parser.crawl_delay(agent)
            })

        if not details['sitemaps']:

            recommendations.append(
                'Add an absolute Sitemap URL to robots.txt.'
            )

        if not parser.can_fetch(
            origin + '/',
            'Googlebot'
        ):

            recommendations.append(
                'Googlebot is blocked from crawling the homepage.'
            )

        if not details['user_agents']:

            recommendations.append(
                'No explicit User-agent groups found.'
            )

        if details['warnings']:

            recommendations.append(
                'Review the robots.txt syntax warnings.'
            )

        if 'text/plain' not in fetched['content_type'].lower():

            recommendations.append(
                'Serve robots.txt using text/plain content type.'
            )

    elif status == 200 and is_html:

        available = False

        recommendations.append(
            'The robots.txt URL returns HTML instead of robots rules.'
        )

    elif 400 <= status < 500 and status != 429:

        available = False

        recommendations.append(
            'Robots.txt is unavailable. Google generally treats '
            'this response as having no crawl restrictions.'
        )

        for agent in dict.fromkeys(
            USER_AGENTS + [user_agent]
        ):

            checks.append({
                'user_agent': agent,
                'allowed': (
                    True if agent.lower().startswith('googlebot')
                    else None
                ),
                'crawl_delay': None
            })

    else:

        available = False

        recommendations.append(
            'Robots.txt could not be evaluated reliably. '
            'Check server errors or rate limiting.'
        )

    if fetched['truncated']:

        recommendations.append(
            'Robots.txt exceeds 500 KiB. Only the first '
            '500 KiB were analyzed.'
        )

    selected = next(
        (
            item for item in checks
            if item['user_agent'] == user_agent
        ),
        None
    )

    return {
        'website': origin,
        'robots_url': robots_url,
        'test_url': test_url,
        'available': available,
        'selected_user_agent': user_agent,
        'test_result': (
            selected['allowed'] if selected else None
        ),
        'bot_checks': checks,
        'recommendations': recommendations,
        **fetched,
        **details
    }