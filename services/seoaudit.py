import json
import time
import regex
import urllib3
import certifi

from collections import Counter
from urllib.parse import urlparse, urljoin, urldefrag
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from protego import Protego

from services.metatag import fetch_html
from services.httpsredirect import validate_url


CATEGORY_WEIGHTS = {
    'Meta Tags': 15,
    'Technical SEO': 15,
    'Heading Analysis': 10,
    'Image SEO': 10,
    'Content SEO': 10,
    'Crawlability': 10,
    'Social Media': 5,
    'Link Analysis': 5,
    'Sitemap': 5,
    'Mobile SEO': 5,
    'Structured Data': 5,
    'Performance': 5
}

MAX_LINK_CHECKS = 10
MAX_DOWNLOAD_SIZE = 1024 * 1024

STOP_WORDS = set("""
a an the is are was were be been being
and or but of in on at to for from with
by as it its you your we our they their
this that these those can will have has
not all more about into
है हैं और या का की के को से में पर यह
एक भी लिए नहीं आप हम
""".split())


def get_meta(soup, name):

    tag = soup.find(
        'meta',
        attrs={'name': name}
    )

    return tag.get('content', '').strip() if tag else ''


def get_og(soup, name):

    tag = soup.find(
        'meta',
        attrs={'property': name}
    )

    return tag.get('content', '').strip() if tag else ''


def tokenize(text):

    return regex.findall(
        r'\p{L}[\p{L}\p{M}\p{N}]*',
        text.casefold()
    )


def safe_request(url, method='GET', max_size=MAX_DOWNLOAD_SIZE):

    current_url = url

    for attempt in range(4):

        parsed, hostname, ip, port = validate_url(
            current_url
        )

        if parsed.scheme == 'https':

            pool = urllib3.HTTPSConnectionPool(
                ip,
                port=port,
                server_hostname=hostname,
                assert_hostname=hostname,
                cert_reqs='CERT_REQUIRED',
                ca_certs=certifi.where()
            )

        else:

            pool = urllib3.HTTPConnectionPool(
                ip,
                port=port
            )

        path = parsed.path or '/'

        if parsed.query:
            path += '?' + parsed.query

        response = None

        try:

            response = pool.request(
                method,
                path,
                headers={
                    'Host': parsed.netloc,
                    'User-Agent': 'RRInfoBot/1.0',
                    'Accept-Encoding': 'identity'
                },
                timeout=urllib3.Timeout(
                    connect=3,
                    read=5
                ),
                redirect=False,
                retries=False,
                preload_content=False
            )

            if response.status in (
                301, 302, 303, 307, 308
            ):

                location = response.headers.get(
                    'Location'
                )

                if not location:
                    raise ValueError('Invalid redirect')

                current_url = urljoin(
                    current_url,
                    location
                )

                continue

            body = b''

            if method == 'GET':

                encoding = response.headers.get(
                    'Content-Encoding', 'identity'
                ).lower()

                if encoding not in ('', 'identity'):
                    raise ValueError(
                        'Unsupported content encoding'
                    )

                body = response.read(
                    max_size + 1,
                    decode_content=False
                )

                if len(body) > max_size:
                    raise ValueError(
                        'Response size limit exceeded'
                    )

            return {
                'status': response.status,
                'url': current_url,
                'body': body
            }

        finally:

            if response is not None:
                response.close()

            pool.close()

    raise ValueError('Too many redirects')


def calculate_score(checks):

    category_scores = []

    total_score = 0
    total_weight = 0

    points = {
        'Passed': 1,
        'Warning': 0.5,
        'Critical': 0
    }

    for category, weight in CATEGORY_WEIGHTS.items():

        items = [
            item for item in checks
            if item['category'] == category
            and item['status'] in points
        ]

        if not items:

            category_scores.append({
                'category': category,
                'score': None,
                'weight': weight
            })

            continue

        score = (
            sum(points[item['status']] for item in items)
            / len(items)
        ) * 100

        category_scores.append({
            'category': category,
            'score': round(score, 2),
            'weight': weight
        })

        total_score += score * weight
        total_weight += weight

    return {
        'score': round(
            total_score / total_weight, 2
        ) if total_weight else None,

        'evaluated_weight': total_weight,

        'categories': category_scores
    }


def run_seo_audit(
    url,
    target_keyword='',
    check_links=False
):

    audit_start = time.monotonic()

    if '://' not in url:
        url = 'https://' + url

    checks = []

    def add(category, name, status, value, recommendation=''):

        checks.append({
            'category': category,
            'name': name,
            'status': status,
            'value': value,
            'recommendation': recommendation
        })

    # Fetch webpage once

    start = time.monotonic()

    response = fetch_html(url)

    fetch_time = round(
        (time.monotonic() - start) * 1000
    )

    final_url = response['final_url']

    soup = BeautifulSoup(
        response['html'],
        'html.parser'
    )

    parsed = urlparse(final_url)

    origin = f'{parsed.scheme}://{parsed.netloc}'

    base_tag = soup.find('base', href=True)

    base_url = (
        urljoin(final_url, base_tag['href'])
        if base_tag else final_url
    )

    # ====================================
    # META TAGS
    # ====================================

    title = (
        soup.title.get_text(' ', strip=True)
        if soup.title else ''
    )

    description = get_meta(
        soup, 'description'
    )

    add(
        'Meta Tags',
        'Page Title',
        'Passed' if title else 'Critical',
        title or 'Missing',
        '' if title else 'Add a descriptive page title.'
    )

    add(
        'Meta Tags',
        'Title Length',
        'Not Checked' if not title else
        'Passed' if 30 <= len(title) <= 60 else 'Warning',
        f'{len(title)} characters',
        'Review title length. 30–60 is a practical guideline.'
    )

    add(
        'Meta Tags',
        'Meta Description',
        'Passed' if description else 'Warning',
        description or 'Missing',
        'Add a unique and relevant meta description.'
    )

    add(
        'Meta Tags',
        'Description Length',
        'Not Checked' if not description else
        'Passed' if 70 <= len(description) <= 160 else 'Warning',
        f'{len(description)} characters',
        'Review description length and relevance.'
    )

    # ====================================
    # TECHNICAL SEO
    # ====================================

    add(
        'Technical SEO',
        'HTTPS',
        'Passed' if parsed.scheme == 'https' else 'Critical',
        parsed.scheme.upper(),
        'Use HTTPS for the website.'
    )

    add(
        'Technical SEO',
        'HTTP Status',
        'Passed' if response['status_code'] == 200 else 'Critical',
        response['status_code'],
        'Ensure the preferred page returns HTTP 200.'
    )

    canonical_tag = soup.find(
        'link', rel='canonical'
    )

    canonical = (
        urljoin(
            base_url,
            canonical_tag.get('href', '')
        )
        if canonical_tag and canonical_tag.get('href')
        else ''
    )

    add(
        'Technical SEO',
        'Canonical URL',
        'Warning' if not canonical else
        'Passed' if canonical == final_url else 'Warning',
        canonical or 'Missing',
        'Verify that the canonical points to the intended preferred URL.'
    )

    add(
        'Technical SEO',
        'Canonical Count',
        'Passed' if len(
            soup.find_all('link', rel='canonical')
        ) <= 1 else 'Warning',
        len(soup.find_all('link', rel='canonical')),
        'Avoid conflicting canonical tags.'
    )

    language = (
        soup.html.get('lang', '')
        if soup.html else ''
    )

    add(
        'Technical SEO',
        'HTML Language',
        'Passed' if language else 'Warning',
        language or 'Missing',
        'Add the appropriate lang attribute to the HTML element.'
    )

    # ====================================
    # HEADING ANALYSIS
    # ====================================

    headings = {
        f'h{i}': len(soup.find_all(f'h{i}'))
        for i in range(1, 7)
    }

    add(
        'Heading Analysis',
        'H1 Heading',
        'Passed' if headings['h1'] == 1 else 'Warning',
        f"{headings['h1']} H1 headings",
        'Use a clear primary heading for the page.'
    )

    add(
        'Heading Analysis',
        'H2 Headings',
        'Passed' if headings['h2'] else 'Warning',
        f"{headings['h2']} H2 headings",
        'Use meaningful section headings where appropriate.'
    )

    heading_levels = [
        int(tag.name[1])
        for tag in soup.find_all(
            ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']
        )
    ]

    skipped_levels = sum(
        current > previous + 1
        for previous, current in zip(
            heading_levels,
            heading_levels[1:]
        )
    )

    add(
        'Heading Analysis',
        'Heading Hierarchy',
        'Passed' if not skipped_levels else 'Warning',
        f'{skipped_levels} skipped heading levels',
        'Review heading structure for accessibility.'
    )

    # ====================================
    # IMAGE SEO
    # ====================================

    images = soup.find_all('img')

    missing_alt = sum(
        not image.has_attr('alt')
        for image in images
    )

    empty_alt = sum(
        image.has_attr('alt')
        and not image.get('alt', '').strip()
        for image in images
    )

    add(
        'Image SEO',
        'Missing ALT Attributes',
        'Not Checked' if not images else
        'Critical' if missing_alt else 'Passed',
        f'{missing_alt} of {len(images)} images',
        'Add appropriate ALT attributes to images.'
    )

    add(
        'Image SEO',
        'Empty ALT Attributes',
        'Not Checked' if not images else
        'Warning' if empty_alt else 'Passed',
        f'{empty_alt} images',
        'Review empty ALT attributes. Decorative images may correctly use empty ALT.'
    )

    # ====================================
    # SOCIAL MEDIA
    # ====================================

    for tag_name in (
        'og:title',
        'og:description',
        'og:image',
        'og:url',
        'og:type'
    ):

        value = get_og(soup, tag_name)

        add(
            'Social Media',
            tag_name,
            'Passed' if value else 'Warning',
            value or 'Missing',
            f'Add or review the {tag_name} tag.'
        )

    twitter_card = get_meta(
        soup, 'twitter:card'
    )

    add(
        'Social Media',
        'Twitter Card',
        'Passed' if twitter_card else 'Warning',
        twitter_card or 'Missing',
        'Configure Twitter Card metadata.'
    )

    # ====================================
    # MOBILE SEO
    # ====================================

    viewport = get_meta(soup, 'viewport')

    add(
        'Mobile SEO',
        'Viewport Meta Tag',
        'Passed' if viewport else 'Warning',
        viewport or 'Missing',
        'Add a responsive viewport meta tag.'
    )

    # ====================================
    # STRUCTURED DATA
    # ====================================

    schemas = soup.find_all(
        'script',
        attrs={'type': 'application/ld+json'}
    )

    valid_schemas = 0
    invalid_schemas = 0
    schema_types = []

    def collect_schema_types(data):

        if isinstance(data, list):

            for item in data:
                collect_schema_types(item)

        elif isinstance(data, dict):

            schema_type = data.get('@type')

            if isinstance(schema_type, str):
                schema_types.append(schema_type)

            elif isinstance(schema_type, list):

                schema_types.extend(
                    item for item in schema_type
                    if isinstance(item, str)
                )

            if '@graph' in data:
                collect_schema_types(data['@graph'])

    for schema in schemas:

        try:

            data = json.loads(
                schema.get_text()
            )

            if not isinstance(data, (dict, list)):
                raise ValueError('Invalid JSON-LD structure')

            valid_schemas += 1

            collect_schema_types(data)

        except (ValueError, TypeError, RecursionError):

            invalid_schemas += 1

    add(
        'Structured Data',
        'JSON-LD Detection',
        'Passed' if schemas else 'Warning',
        f'{len(schemas)} JSON-LD blocks',
        'Add relevant structured data where applicable.'
    )

    add(
        'Structured Data',
        'JSON-LD Syntax',
        'Not Checked' if not schemas else
        'Warning' if invalid_schemas else 'Passed',
        f'{valid_schemas} parsed, {invalid_schemas} invalid',
        'Fix invalid JSON-LD syntax and validate schema properties.'
    )

    # ====================================
    # LINK ANALYSIS
    # ====================================

    internal_links = set()
    external_links = set()

    for anchor in soup.find_all('a', href=True):

        href = anchor['href'].strip()

        if not href or href.startswith('#'):
            continue

        try:

            link = urldefrag(
                urljoin(base_url, href)
            )[0]

            link_parsed = urlparse(link)

            if link_parsed.scheme not in ('http', 'https'):
                continue

            if link_parsed.hostname == parsed.hostname:

                internal_links.add(link)

            else:

                external_links.add(link)

        except ValueError:

            continue

    add(
        'Link Analysis',
        'Internal Links',
        'Passed' if internal_links else 'Warning',
        f'{len(internal_links)} unique internal links',
        'Add relevant internal links where appropriate.'
    )

    broken_links = []
    unchecked_links = []
    tested_links = 0

    if check_links:

        candidates = sorted(
            internal_links - {final_url}
        )[:MAX_LINK_CHECKS]

        for link in candidates:

            try:

                result = safe_request(
                    link,
                    method='HEAD'
                )

                status = result['status']

                if status in (405, 501):

                    unchecked_links.append({
                        'url': link,
                        'reason': 'HEAD method unsupported'
                    })

                    continue

                tested_links += 1

                if status in (404, 410):

                    broken_links.append({
                        'url': link,
                        'status': status
                    })

                elif status >= 400:

                    unchecked_links.append({
                        'url': link,
                        'reason': f'HTTP {status}'
                    })

            except Exception:

                unchecked_links.append({
                    'url': link,
                    'reason': 'Request failed'
                })

        add(
            'Link Analysis',
            'Sample Broken Link Check',
            'Critical' if broken_links else
            'Warning' if unchecked_links else
            'Passed' if tested_links else 'Not Checked',
            f'{len(broken_links)} broken links in sampled URLs',
            'Run the full Broken Link Checker for complete coverage.'
        )

    else:

        add(
            'Link Analysis',
            'Broken Links',
            'Not Checked',
            'Network link testing disabled',
            'Enable sample testing or use the Broken Link Checker.'
        )

    # ====================================
    # CRAWLABILITY
    # ====================================

    robots_meta = ' '.join(
        meta.get('content', '')
        for meta in soup.find_all('meta')
        if meta.get('name', '').lower()
        in ('robots', 'googlebot')
    )

    x_robots = str(
        response.get('x_robots_tag', '') or ''
    )

    robots_directives = (
        robots_meta + ' ' + x_robots
    ).lower()

    noindex = bool(
        regex.search(
            r'\b(noindex|none)\b',
            robots_directives
        )
    )

    add(
        'Crawlability',
        'Indexing Directives',
        'Critical' if noindex else 'Passed',
        robots_directives.strip() or 'No noindex detected',
        'Remove noindex only if this page should be indexed.'
    )

    robots_url = origin + '/robots.txt'

    sitemap_urls = []

    robots_status = None

    try:

        robots = safe_request(
            robots_url,
            max_size=500 * 1024
        )

        robots_status = robots['status']

        if robots_status == 200:

            content = robots['body'].decode(
                'utf-8-sig',
                errors='replace'
            )

            if regex.match(
                r'\s*<(?:!doctype|html)',
                content,
                flags=regex.I
            ):
                raise ValueError(
                    'HTML returned instead of robots.txt'
                )

            parser = Protego.parse(content)

            allowed = parser.can_fetch(
                final_url, 'Googlebot'
            )

            add(
                'Crawlability',
                'Robots.txt Availability',
                'Passed',
                'HTTP 200'
            )

            add(
                'Crawlability',
                'Googlebot Access',
                'Passed' if allowed else 'Critical',
                'Allowed' if allowed else 'Blocked',
                'Review robots.txt rules for pages intended for crawling.'
            )

            for line in content.splitlines():

                if line.lower().strip().startswith('sitemap:'):

                    sitemap_url = line.split(':', 1)[1].strip()

                    if sitemap_url:
                        sitemap_urls.append(sitemap_url)

        elif robots_status in (404, 410):

            add(
                'Crawlability',
                'Robots.txt Availability',
                'Warning',
                f'HTTP {robots_status}',
                'Robots.txt is optional but useful for crawl management.'
            )

            add(
                'Crawlability',
                'Googlebot Access',
                'Passed',
                'No robots.txt restrictions found'
            )

        else:

            add(
                'Crawlability',
                'Robots.txt Availability',
                'Warning',
                f'HTTP {robots_status}',
                'Review robots.txt availability.'
            )

    except Exception:

        add(
            'Crawlability',
            'Robots.txt Availability',
            'Not Checked',
            'Unable to verify robots.txt',
            'Run the dedicated Robots.txt Checker.'
        )

    # ====================================
    # SITEMAP ANALYSIS
    # ====================================

    sitemap_candidates = list(dict.fromkeys(
        sitemap_urls + [origin + '/sitemap.xml']
    ))

    valid_sitemap = None

    sitemap_entries = 0

    for sitemap_url in sitemap_candidates[:3]:

        try:

            result = safe_request(sitemap_url)

            if result['status'] != 200:
                continue

            # Reject XML entity declarations

            if (
                b'<!DOCTYPE' in result['body'].upper()
                or b'<!ENTITY' in result['body'].upper()
            ):
                continue

            root = ElementTree.fromstring(
                result['body']
            )

            root_name = root.tag.split('}')[-1]

            if root_name not in (
                'urlset', 'sitemapindex'
            ):
                continue

            valid_sitemap = result['url']

            sitemap_entries = sum(
                element.tag.split('}')[-1]
                in ('url', 'sitemap')
                for element in root
            )

            break

        except Exception:

            continue

    add(
        'Sitemap',
        'XML Sitemap',
        'Passed' if valid_sitemap else 'Warning',
        valid_sitemap or 'No valid sitemap verified',
        'Create or verify the XML sitemap and its availability.'
    )

    # ====================================
    # CONTENT SEO
    # ====================================

    for element in soup.select(
        'script, style, noscript, nav, footer, '
        'aside, iframe, template, svg, [hidden]'
    ):

        element.decompose()

    main = (
        soup.find('main')
        or soup.find('article')
        or soup.body
        or soup
    )

    content = main.get_text(
        ' ', strip=True
    )

    words = tokenize(content[:500000])[:100000]

    total_words = len(words)

    add(
        'Content SEO',
        'Readable Content',
        'Passed' if total_words else 'Warning',
        f'{total_words} words analyzed',
        'Provide useful content appropriate to the page purpose.'
    )

    counter = Counter(
        word for word in words
        if word not in STOP_WORDS
    )

    top_keywords = [
        {
            'keyword': word,
            'count': count,
            'density': round(
                count / total_words * 100, 2
            ) if total_words else 0
        }
        for word, count in counter.most_common(20)
    ]

    keyword_result = None

    keyword_words = tokenize(target_keyword)

    if keyword_words:

        size = len(keyword_words)

        count = sum(
            words[i:i + size] == keyword_words
            for i in range(
                total_words - size + 1
            )
        )

        keyword_result = {
            'keyword': target_keyword,
            'count': count,
            'density': round(
                count / total_words * 100, 2
            ) if total_words else 0
        }

        add(
            'Content SEO',
            'Target Keyword',
            'Passed' if count else 'Warning',
            f'{count} occurrences',
            'Use relevant keywords naturally where appropriate.'
        )

    # ====================================
    # PERFORMANCE
    # ====================================

    html_size = response.get(
        'html_size_bytes',
        len(response['html'])
    )

    add(
        'Performance',
        'HTML Fetch Time',
        'Passed' if fetch_time <= 1500 else 'Warning',
        f'{fetch_time} ms',
        'Review server response and network performance.'
    )

    add(
        'Performance',
        'HTML Document Size',
        'Passed' if html_size <= 200 * 1024 else 'Warning',
        f'{round(html_size / 1024, 2)} KB',
        'Review unnecessary HTML markup and inline resources.'
    )

    # ====================================
    # FINAL REPORT
    # ====================================

    scoring = calculate_score(checks)

    return {

        'url': final_url,

        'title': title,

        'description': description,

        'canonical': canonical,

        'seo_score': scoring['score'],

        'evaluated_weight': scoring['evaluated_weight'],

        'category_scores': scoring['categories'],

        'total_checks': len(checks),

        'passed': sum(
            item['status'] == 'Passed'
            for item in checks
        ),

        'warnings': sum(
            item['status'] == 'Warning'
            for item in checks
        ),

        'critical': sum(
            item['status'] == 'Critical'
            for item in checks
        ),

        'not_checked': sum(
            item['status'] == 'Not Checked'
            for item in checks
        ),

        'checks': checks,

        'headings': headings,

        'total_images': len(images),

        'missing_alt': missing_alt,

        'empty_alt': empty_alt,

        'total_words': total_words,

        'unique_words': len(set(words)),

        'top_keywords': top_keywords,

        'target_keyword': keyword_result,

        'internal_links': len(internal_links),

        'external_links': len(external_links),

        'tested_links': tested_links,

        'broken_links': broken_links,

        'unchecked_links': unchecked_links,

        'robots_url': robots_url,

        'robots_status': robots_status,

        'sitemap_url': valid_sitemap,

        'sitemap_entries': sitemap_entries,

        'schema_types': sorted(set(schema_types)),

        'fetch_time_ms': fetch_time,

        'html_size_kb': round(html_size / 1024, 2),

        'audit_time_ms': round(
            (time.monotonic() - audit_start) * 1000
        )

    }