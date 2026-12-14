import re

from collections import Counter
from urllib.parse import urljoin, urlparse, unquote
from pathlib import PurePosixPath

from bs4 import BeautifulSoup

from services.metatag import fetch_html


MAX_IMAGES = 2000

GENERIC_ALT = {
    'image',
    'photo',
    'picture',
    'img',
    'icon',
    'banner',
    'logo',
    'placeholder',
    'default',
    'untitled'
}


def normalize_text(text):

    return ' '.join(text.casefold().split())


def get_filename(image_url):

    path = urlparse(image_url).path

    return unquote(
        PurePosixPath(path).name
    )


def suggest_alt(image_url):

    filename = get_filename(image_url)

    name = PurePosixPath(filename).stem

    name = re.sub(r'[-_]+', ' ', name)

    name = re.sub(r'\s+', ' ', name).strip()

    if not name or name.isdigit():

        return ''

    if normalize_text(name) in GENERIC_ALT:

        return ''

    return name.capitalize()


def contains_keyword(text, keyword):

    if not keyword.strip():

        return False

    pattern = (
        r'(?<!\w)'
        + re.escape(normalize_text(keyword))
        + r'(?!\w)'
    )

    return bool(
        re.search(pattern, normalize_text(text))
    )


def check_image_alt(url, target_keyword=''):

    url = url.strip()

    if '://' not in url:

        url = 'https://' + url

    response = fetch_html(url)

    final_url = response['final_url']

    soup = BeautifulSoup(
        response['html'],
        'html.parser'
    )

    page_host = urlparse(final_url).hostname

    base_tag = soup.find('base', href=True)

    base_url = (
        urljoin(final_url, base_tag['href'])
        if base_tag else final_url
    )

    images = soup.find_all('img')

    discovered = len(images)

    images = images[:MAX_IMAGES]

    alt_counter = Counter(

        normalize_text(img.get('alt', ''))

        for img in images

        if img.get('alt', '').strip()

    )

    results = []

    for index, img in enumerate(images, start=1):

        source = (

            img.get('data-src')
            or img.get('data-lazy-src')
            or img.get('data-original')
            or img.get('src')
            or ''

        ).strip()

        image_url = (
            urljoin(base_url, source)
            if source else ''
        )

        parsed_image = urlparse(image_url)

        filename = get_filename(image_url)

        alt_exists = img.has_attr('alt')

        alt = img.get('alt', '').strip()

        title = img.get('title', '')

        issues = []

        if not alt_exists:

            status = 'Missing'

            issues.append(
                'ALT attribute is missing'
            )

        elif not alt:

            status = 'Empty'

            issues.append(
                'Empty ALT — verify decorative purpose'
            )

        else:

            status = 'Present'

            if len(alt) > 125:

                issues.append(
                    'Long ALT text — review readability'
                )

            if normalize_text(alt) in GENERIC_ALT:

                issues.append(
                    'Generic ALT text'
                )

            if alt_counter[normalize_text(alt)] > 1:

                issues.append(
                    'Duplicate ALT text'
                )

            if filename:

                filename_stem = PurePosixPath(
                    filename
                ).stem

                if normalize_text(alt) in {

                    normalize_text(filename),

                    normalize_text(filename_stem)

                }:

                    issues.append(
                        'Filename-based ALT text'
                    )

        if not source:

            issues.append(
                'No standard image source found'
            )

        if parsed_image.scheme in ('http', 'https'):

            image_type = (

                'Internal'

                if parsed_image.hostname == page_host

                else 'External'

            )

        elif parsed_image.scheme == 'data':

            image_type = 'Embedded'

            image_url = '[Embedded data image]'

        else:

            image_type = 'Other'

        lazy_loaded = (

            img.get('loading', '').lower() == 'lazy'

            or img.has_attr('data-src')

            or img.has_attr('data-lazy-src')

            or img.has_attr('data-original')

            or img.has_attr('data-srcset')

        )

        keyword_found = (

            contains_keyword(alt, target_keyword)

            if target_keyword.strip()

            else None

        )

        results.append({

            'id': index,

            'image_url': image_url,

            'filename': filename,

            'alt': alt,

            'alt_length': len(alt),

            'status': status,

            'title': title,

            'width': img.get('width', ''),

            'height': img.get('height', ''),

            'type': image_type,

            'lazy_loaded': lazy_loaded,

            'keyword_found': keyword_found,

            'issues': issues,

            'suggested_alt': (

                suggest_alt(image_url)

                if status == 'Missing'
                and image_type in ('Internal', 'External')

                else ''

            )

        })

    total = len(results)

    present = sum(

        item['status'] == 'Present'

        for item in results

    )

    missing = sum(

        item['status'] == 'Missing'

        for item in results

    )

    empty = sum(

        item['status'] == 'Empty'

        for item in results

    )

    duplicates = sum(

        'Duplicate ALT text' in item['issues']

        for item in results

    )

    long_alt = sum(

        item['alt_length'] > 125

        for item in results

    )

    generic = sum(

        'Generic ALT text' in item['issues']

        for item in results

    )

    keyword_matches = sum(

        item['keyword_found'] is True

        for item in results

    )

    coverage_score = (

        round(((present + empty) / total) * 100, 2)

        if total else None

    )

    descriptive_coverage = (

        round((present / total) * 100, 2)

        if total else None

    )

    recommendations = []

    if missing:

        recommendations.append(

            f'{missing} images are missing ALT attributes.'

        )

    if empty:

        recommendations.append(

            f'Review {empty} empty ALT attributes. '
            'Empty ALT is valid for decorative images.'

        )

    if duplicates:

        recommendations.append(

            f'Review {duplicates} images with duplicate ALT text.'

        )

    if long_alt:

        recommendations.append(

            f'Review {long_alt} images with lengthy ALT text.'

        )

    if generic:

        recommendations.append(

            f'{generic} images contain generic ALT descriptions.'

        )

    if not total:

        recommendations.append(

            'No HTML img elements were found.'

        )

    if total and not recommendations:

        recommendations.append(

            'No basic ALT attribute issues detected. '
            'Manually verify description accuracy.'

        )

    return {

        'url': final_url,

        'http_status': response['status_code'],

        'discovered': discovered,

        'total_images': total,

        'present_alt': present,

        'missing_alt': missing,

        'empty_alt': empty,

        'duplicate_alt': duplicates,

        'long_alt': long_alt,

        'generic_alt': generic,

        'internal_images': sum(

            item['type'] == 'Internal'

            for item in results

        ),

        'external_images': sum(

            item['type'] == 'External'

            for item in results

        ),

        'lazy_images': sum(

            item['lazy_loaded']

            for item in results

        ),

        'target_keyword': target_keyword,

        'keyword_matches': keyword_matches,

        'coverage_score': coverage_score,

        'descriptive_coverage': descriptive_coverage,

        'truncated': discovered > MAX_IMAGES,

        'recommendations': recommendations,

        'images': results

    }