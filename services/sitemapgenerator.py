from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, urldefrag
from collections import deque
from xml.etree.ElementTree import Element, SubElement, tostring
import time

from services.metatag import fetch_html
from services.httpsredirect import validate_url

from urllib.robotparser import RobotFileParser
import urllib3
import certifi


MAX_PAGES = 20
MAX_ATTEMPTS = 30
MAX_SECONDS = 45

SKIP_EXTENSIONS = (
    '.jpg', '.jpeg', '.png', '.gif',
    '.webp', '.svg', '.ico',
    '.pdf', '.zip', '.rar',
    '.css', '.js', '.mp4', '.mp3',
    '.woff', '.woff2', '.xml'
)


def normalize_url(url):

    url = urldefrag(url)[0]

    parsed = urlparse(url)

    if parsed.scheme not in ('http', 'https'):
        return None

    if not parsed.hostname:
        return None

    if parsed.username or parsed.password:
        return None

    if len(url) > 2048:
        return None

    if parsed.path.lower().endswith(SKIP_EXTENSIONS):
        return None

    # Skip query parameter URLs in basic version
    if parsed.query:
        return None

    return parsed._replace(
        fragment='',
        path=parsed.path or '/'
    ).geturl()


def is_internal_url(url, hostname):

    return urlparse(url).hostname == hostname


def generate_xml(urls):

    root = Element(
        'urlset',
        xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'
    )

    for page_url in urls:

        url_element = SubElement(root, 'url')

        loc = SubElement(url_element, 'loc')

        loc.text = page_url

    return tostring(
        root,
        encoding='utf-8',
        xml_declaration=True
    ).decode('utf-8')


def generate_sitemap(url, max_pages=20, robots_allowed=None):

    if '://' not in url:
        url = 'https://' + url

    validate_url(url)

    max_pages = max(1, min(int(max_pages), MAX_PAGES))

    if robots_allowed is None:
        raise ValueError('Robots.txt policy is required')

    start_url = normalize_url(url)

    if not start_url:
        raise ValueError('Invalid website URL')

    hostname = urlparse(start_url).hostname

    queue = deque([start_url])

    discovered = {start_url}

    visited = set()

    valid_urls = set()

    skipped_urls = []

    failed_urls = []

    start_time = time.monotonic()

    while (
        queue
        and len(valid_urls) < max_pages
        and len(visited) < MAX_ATTEMPTS
        and time.monotonic() - start_time < MAX_SECONDS
    ):

        current_url = queue.popleft()

        if current_url in visited:
            continue

        visited.add(current_url)

        try:

            if not robots_allowed(current_url):

                skipped_urls.append({
                    'url': current_url,
                    'reason': 'Blocked by robots.txt'
                })

                continue

            response = fetch_html(current_url)

            final_url = normalize_url(
                response['final_url']
            )

            if not final_url:
                continue

            if not is_internal_url(final_url, hostname):
                continue

            if not robots_allowed(final_url):
                continue

            soup = BeautifulSoup(
                response['html'],
                'html.parser'
            )

            # Check robots meta tag
            noindex = False

            for meta in soup.find_all('meta'):

                name = meta.get('name', '').lower()

                if name in ('robots', 'googlebot'):

                    content = meta.get(
                        'content', ''
                    ).lower()

                    if 'noindex' in content or 'none' in content:
                        noindex = True

            # Check X-Robots-Tag HTTP header
            x_robots = response.get(
                'x_robots_tag', ''
            ) or ''

            if 'noindex' in x_robots.lower():
                noindex = True

            # Check canonical URL
            canonical = soup.find(
                'link',
                rel='canonical'
            )

            canonical_url = final_url

            if canonical and canonical.get('href'):

                canonical_url = normalize_url(
                    urljoin(final_url, canonical['href'])
                )

            if noindex:

                skipped_urls.append({
                    'url': final_url,
                    'reason': 'Noindex page'
                })

            elif canonical_url != final_url:

                skipped_urls.append({
                    'url': final_url,
                    'reason': 'Non-canonical page'
                })

            elif response['status_code'] == 200:

                valid_urls.add(final_url)

            # Extract internal links
            for anchor in soup.find_all('a', href=True):

                href = anchor.get('href', '').strip()

                if not href or href.startswith('#'):
                    continue

                link = normalize_url(
                    urljoin(final_url, href)
                )

                if not link:
                    continue

                if not is_internal_url(link, hostname):
                    continue

                if link in discovered:
                    continue

                if len(discovered) >= 5000:
                    break

                discovered.add(link)

                queue.append(link)

        except Exception:

            failed_urls.append({
                'url': current_url,
                'reason': 'Unable to fetch page'
            })

    urls = sorted(valid_urls)

    xml = generate_xml(urls)

    return {
        'website': start_url,
        'total_discovered': len(discovered),
        'total_crawled': len(visited),
        'total_urls': len(urls),
        'total_skipped': len(skipped_urls),
        'total_failed': len(failed_urls),
        'remaining_urls': len(queue),
        'complete': not bool(queue),
        'urls': urls,
        'skipped_urls': skipped_urls,
        'failed_urls': failed_urls,
        'xml': xml
    }




def get_robots_policy(url):

    parsed, hostname, public_ip, port = validate_url(url)

    origin = f'{parsed.scheme}://{parsed.netloc}'

    robots_url = origin + '/robots.txt'

    parser = RobotFileParser()

    parser.set_url(robots_url)

    if parsed.scheme == 'https':

        pool = urllib3.HTTPSConnectionPool(
            public_ip,
            port=port,
            server_hostname=hostname,
            assert_hostname=hostname,
            cert_reqs='CERT_REQUIRED',
            ca_certs=certifi.where()
        )

    else:

        pool = urllib3.HTTPConnectionPool(
            public_ip,
            port=port
        )

    response = None

    try:

        response = pool.request(
            'GET',
            '/robots.txt',
            headers={
                'Host': parsed.netloc,
                'User-Agent': 'RRInfoBot/1.0',
                'Accept-Encoding': 'identity'
            },
            redirect=False,
            retries=False,
            preload_content=False,
            timeout=urllib3.Timeout(
                connect=3,
                read=5
            )
        )

        if response.status in (404, 410):

            parser.parse([])

        elif response.status == 200:

            content = response.read(512001)

            if len(content) > 512000:
                raise ValueError('Robots.txt too large')

            parser.parse(
                content.decode(
                    'utf-8',
                    errors='replace'
                ).splitlines()
            )

        else:

            raise ValueError(
                'Unable to verify robots.txt'
            )

    finally:

        if response:
            response.close()

        pool.close()

    def allowed(page_url):

        page = urlparse(page_url)

        if (
            page.scheme != parsed.scheme
            or page.netloc != parsed.netloc
        ):
            return False

        return parser.can_fetch(
            '*',
            page_url
        ) and parser.can_fetch(
            'RRInfoBot',
            page_url
        )

    return allowed