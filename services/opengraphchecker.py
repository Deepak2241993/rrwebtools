import io
import time
import html
import base64
import warnings
import certifi
import urllib3

from collections import defaultdict
from urllib.parse import urlparse, urljoin

from bs4 import BeautifulSoup
from PIL import Image

from services.metatag import fetch_html
from services.httpsredirect import validate_url


MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_REDIRECTS = 5
MAX_IMAGE_PIXELS = 20000000

REQUIRED_TAGS = [
    'og:title',
    'og:type',
    'og:image',
    'og:url'
]

RECOMMENDED_TAGS = [
    'og:description',
    'og:site_name',
    'og:locale',
    'og:image:width',
    'og:image:height',
    'og:image:alt',
    'og:image:secure_url',
    'og:image:type'
]

TWITTER_TAGS = [
    'twitter:card',
    'twitter:title',
    'twitter:description',
    'twitter:image',
    'twitter:image:alt',
    'twitter:site',
    'twitter:creator'
]


def check_image(image_url):

    result = {
        'url': image_url,
        'available': False,
        'http_status': None,
        'content_type': '',
        'format': '',
        'width': None,
        'height': None,
        'size_bytes': None,
        'size_kb': None,
        'https': False,
        'response_time_ms': None,
        'preview': None,
        'issues': []
    }

    if not image_url:

        result['issues'].append(
            'Image URL is missing'
        )

        return result

    current_url = image_url
    start = time.monotonic()

    try:

        for attempt in range(MAX_REDIRECTS + 1):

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
                    'GET',
                    path,
                    headers={
                        'Host': parsed.netloc,
                        'User-Agent': 'RRInfoBot/1.0',
                        'Accept': 'image/*',
                        'Accept-Encoding': 'identity'
                    },
                    timeout=urllib3.Timeout(
                        connect=5,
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

                        raise ValueError(
                            'Invalid image redirect'
                        )

                    current_url = urljoin(
                        current_url,
                        location
                    )

                    continue

                result['url'] = current_url

                result['http_status'] = response.status

                result['https'] = (
                    parsed.scheme == 'https'
                )

                result['content_type'] = (
                    response.headers.get(
                        'Content-Type', ''
                    ).split(';')[0].lower()
                )

                if response.status != 200:

                    result['issues'].append(
                        f'Image returned HTTP {response.status}'
                    )

                    return result

                if not result['content_type'].startswith(
                    'image/'
                ):

                    result['issues'].append(
                        'Response is not an image MIME type'
                    )

                    return result

                encoding = response.headers.get(
                    'Content-Encoding', 'identity'
                ).lower()

                if encoding not in ('', 'identity'):

                    result['issues'].append(
                        'Unsupported content encoding'
                    )

                    return result

                image_data = response.read(
                    MAX_IMAGE_SIZE + 1,
                    decode_content=False
                )

                if len(image_data) > MAX_IMAGE_SIZE:

                    result['issues'].append(
                        'Image exceeds 5 MB analysis limit'
                    )

                    return result

                result['size_bytes'] = len(image_data)

                result['size_kb'] = round(
                    len(image_data) / 1024, 2
                )

                with warnings.catch_warnings():

                    warnings.simplefilter(
                        'error',
                        Image.DecompressionBombWarning
                    )

                    with Image.open(
                        io.BytesIO(image_data)
                    ) as image:

                        width, height = image.size

                        if width * height > MAX_IMAGE_PIXELS:

                            raise ValueError(
                                'Image pixel limit exceeded'
                            )

                        result['width'] = width
                        result['height'] = height
                        result['format'] = image.format

                        image.load()

                        result['available'] = True

                        image.thumbnail((600, 315))

                        preview = io.BytesIO()

                        image.convert('RGB').save(
                            preview,
                            format='JPEG',
                            quality=80
                        )

                        result['preview'] = (
                            'data:image/jpeg;base64,'
                            + base64.b64encode(
                                preview.getvalue()
                            ).decode('ascii')
                        )

                if result['width'] < 1200:

                    result['issues'].append(
                        'Recommended image width is 1200px'
                    )

                if result['height'] < 630:

                    result['issues'].append(
                        'Recommended image height is 630px'
                    )

                if result['size_kb'] > 300:

                    result['issues'].append(
                        'Consider optimizing image file size'
                    )

                if not result['https']:

                    result['issues'].append(
                        'Image is not served over HTTPS'
                    )

                if result['format'] not in ('JPEG', 'PNG'):

                    result['issues'].append(
                        'JPEG or PNG is recommended for compatibility'
                    )

                return result

            finally:

                if response is not None:

                    response.close()

                pool.close()

        result['issues'].append(
            'Too many image redirects'
        )

    except Exception:

        result['available'] = False

        result['issues'].append(
            'Unable to fetch or decode image safely'
        )

    finally:

        result['response_time_ms'] = round(
            (time.monotonic() - start) * 1000
        )

    return result


def extract_tags(soup):

    tags = defaultdict(list)

    for meta in soup.find_all('meta'):

        name = (
            meta.get('property')
            or meta.get('name')
            or ''
        ).strip().lower()

        content = meta.get(
            'content', ''
        ).strip()

        if name.startswith(('og:', 'twitter:')):

            tags[name].append(content)

    return dict(tags)


def first_value(tags, name, default=''):

    values = tags.get(name, [])

    return values[0] if values else default


def analyze_tags(tags, expected_tags):

    results = []

    for name in expected_tags:

        values = tags.get(name, [])

        issues = []

        if not values:

            status = 'Missing'

        elif not values[0]:

            status = 'Empty'

        else:

            status = 'Present'

        if len(values) > 1:

            if name.startswith('og:image'):

                issues.append(
                    'Multiple values — review image grouping'
                )

            else:

                issues.append(
                    'Multiple tag values found'
                )

        if name in ('og:title', 'twitter:title'):

            if values and len(values[0]) > 70:

                issues.append(
                    'Title may be truncated'
                )

        if name in (
            'og:description',
            'twitter:description'
        ):

            if values and len(values[0]) > 200:

                issues.append(
                    'Description may be truncated'
                )

        results.append({
            'tag': name,
            'value': values[0] if values else '',
            'values': values,
            'status': status,
            'count': len(values),
            'length': len(values[0]) if values else 0,
            'required': name in REQUIRED_TAGS,
            'issues': issues
        })

    return results


def generate_meta_tags(values):

    lines = []

    for name, value in values.items():

        if not value:

            continue

        safe_name = html.escape(
            name, quote=True
        )

        safe_value = html.escape(
            str(value), quote=True
        )

        attribute = (
            'property'
            if name.startswith('og:')
            else 'name'
        )

        lines.append(
            f'<meta {attribute}="{safe_name}" '
            f'content="{safe_value}">'
        )

    return '\n'.join(lines)


def check_open_graph(url):

    url = url.strip()

    if '://' not in url:

        url = 'https://' + url

    response = fetch_html(url)

    final_url = response['final_url']

    soup = BeautifulSoup(
        response['html'],
        'html.parser'
    )

    head = soup.head or soup

    tags = extract_tags(head)

    page_title = (
        soup.title.get_text(' ', strip=True)
        if soup.title else ''
    )

    description_tag = head.find(
        'meta',
        attrs={'name': 'description'}
    )

    page_description = (
        description_tag.get('content', '')
        if description_tag else ''
    )

    canonical_tag = head.find(
        'link',
        rel='canonical'
    )

    canonical = (

        urljoin(
            final_url,
            canonical_tag.get('href', '')
        )

        if canonical_tag and canonical_tag.get('href')

        else ''

    )

    og_title = first_value(
        tags, 'og:title'
    )

    og_description = first_value(
        tags, 'og:description'
    )

    og_url = first_value(
        tags, 'og:url'
    )

    og_image = first_value(
        tags, 'og:image'
    )

    if not og_image:

        og_image = first_value(
            tags, 'og:image:url'
        )

    og_image_absolute = (
        urljoin(final_url, og_image)
        if og_image else ''
    )

    image_result = check_image(
        og_image_absolute
    )

    twitter_image = first_value(
        tags, 'twitter:image'
    )

    twitter_image_absolute = (
        urljoin(final_url, twitter_image)
        if twitter_image else og_image_absolute
    )

    if twitter_image_absolute == og_image_absolute:

        twitter_image_result = image_result

    else:

        twitter_image_result = check_image(
            twitter_image_absolute
        )

    expected_og_tags = list(dict.fromkeys(

        REQUIRED_TAGS
        + RECOMMENDED_TAGS
        + [
            name for name in tags
            if name.startswith('og:')
        ]

    ))

    expected_twitter_tags = list(dict.fromkeys(

        TWITTER_TAGS
        + [
            name for name in tags
            if name.startswith('twitter:')
        ]

    ))

    og_results = analyze_tags(
        tags, expected_og_tags
    )

    twitter_results = analyze_tags(
        tags, expected_twitter_tags
    )

    required_present = sum(

        bool(first_value(tags, name))

        for name in REQUIRED_TAGS

    )

    coverage_score = round(
        required_present / len(REQUIRED_TAGS) * 100,
        2
    )

    recommendations = []

    for name in REQUIRED_TAGS:

        if not first_value(tags, name):

            recommendations.append(
                f'Add required Open Graph tag: {name}'
            )

    if not og_description:

        recommendations.append(
            'Add og:description for social sharing'
        )

    if not first_value(tags, 'og:image:alt'):

        recommendations.append(
            'Add a descriptive og:image:alt value'
        )

    if og_image and not urlparse(og_image).scheme:

        recommendations.append(
            'Use an absolute URL for og:image'
        )

    if canonical and og_url:

        if canonical != urljoin(final_url, og_url):

            recommendations.append(
                'Canonical URL and og:url are different'
            )

    if og_url and not urlparse(og_url).scheme:

        recommendations.append(
            'Use an absolute URL for og:url'
        )

    if not first_value(tags, 'twitter:card'):

        recommendations.append(
            'Consider adding twitter:card'
        )

    if first_value(tags, 'twitter:card') not in (
        '',
        'summary',
        'summary_large_image',
        'app',
        'player'
    ):

        recommendations.append(
            'Review unsupported Twitter Card type'
        )

    for dimension in ('width', 'height'):

        declared = first_value(
            tags,
            f'og:image:{dimension}'
        )

        actual = image_result.get(dimension)

        if declared and actual:

            if declared != str(actual):

                recommendations.append(
                    f'Declared image {dimension} '
                    f'does not match actual {dimension}'
                )

    recommendations.extend(
        image_result['issues']
    )

    if twitter_image_absolute != og_image_absolute:

        recommendations.extend(
            'Twitter image: ' + issue
            for issue in twitter_image_result['issues']
        )

    for item in og_results + twitter_results:

        for issue in item['issues']:

            recommendations.append(
                f"{item['tag']}: {issue}"
            )

    hostname = urlparse(final_url).hostname or ''

    preview = {
        'title': og_title or page_title,
        'description': og_description or page_description,
        'domain': hostname,
        'site_name': first_value(
            tags, 'og:site_name', hostname
        ),
        'image': image_result['preview']
    }

    twitter_preview = {
        'title': first_value(
            tags, 'twitter:title'
        ) or preview['title'],

        'description': first_value(
            tags, 'twitter:description'
        ) or preview['description'],

        'domain': hostname,

        'site_name': preview['site_name'],

        'image': twitter_image_result['preview']
    }

    generated_values = {

        'og:title': preview['title'],

        'og:description': preview['description'],

        'og:type': first_value(
            tags, 'og:type', 'website'
        ),

        'og:url': canonical or final_url,

        'og:site_name': preview['site_name'],

        'og:image': (
            og_image_absolute
            or 'https://example.com/your-social-image.jpg'
        ),

        'og:image:width': image_result['width'],

        'og:image:height': image_result['height'],

        'og:image:alt': first_value(
            tags, 'og:image:alt'
        ),

        'og:locale': first_value(
            tags, 'og:locale'
        ),

        'twitter:card': first_value(
            tags,
            'twitter:card',
            'summary_large_image'
        ),

        'twitter:title': twitter_preview['title'],

        'twitter:description':
            twitter_preview['description'],

        'twitter:image': (
            twitter_image_absolute
            or 'https://example.com/your-social-image.jpg'
        )

    }

    generated_html = generate_meta_tags(
        generated_values
    )

    all_results = og_results + twitter_results

    return {

        'url': final_url,

        'http_status': response['status_code'],

        'canonical': canonical,

        'og_url': og_url,

        'page_title': page_title,

        'page_description': page_description,

        'total_tags': len(all_results),

        'present_tags': sum(
            item['status'] == 'Present'
            for item in all_results
        ),

        'missing_tags': sum(
            item['status'] == 'Missing'
            for item in all_results
        ),

        'empty_tags': sum(
            item['status'] == 'Empty'
            for item in all_results
        ),

        'duplicate_tags': sum(
            item['count'] > 1
            for item in all_results
        ),

        'required_present': required_present,

        'required_total': len(REQUIRED_TAGS),

        'coverage_score': coverage_score,

        'og_tags': og_results,

        'twitter_tags': twitter_results,

        'image_analysis': image_result,

        'twitter_image_analysis': twitter_image_result,

        'preview': preview,

        'twitter_preview': twitter_preview,

        'generated_html': generated_html,

        'recommendations': list(
            dict.fromkeys(recommendations)
        )

    }