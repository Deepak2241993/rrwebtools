import json
import time
import os

from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

from celery_app import celery

from services.metatag import fetch_html

from services.sitemapgenerator import (
    normalize_url,
    get_robots_policy
)

from services.sitemap_scan import (
    r, key, load, save, lock,
    MAX_DISCOVERED
)

REQUEST_DELAY = float(
    os.getenv('SITEMAP_REQUEST_DELAY', 0.5)
)


def same_origin(first, second):

    a = urlparse(first)
    b = urlparse(second)

    return (
        a.scheme == b.scheme
        and a.netloc == b.netloc
    )


def inspect_page(url, website, robots_allowed):

    result = {
        'url': url,
        'status': 'Skipped',
        'reason': '',
        'canonical': '',
        'http_status': None
    }

    links = []

    if not robots_allowed(url):

        result['reason'] = 'Blocked by robots.txt'

        return result, links

    response = fetch_html(url)

    final_url = normalize_url(
        response['final_url']
    )

    result['http_status'] = response['status_code']

    if not final_url:

        result['reason'] = 'Invalid final URL'

        return result, links

    if not same_origin(final_url, website):

        result['reason'] = 'External or cross-origin redirect'

        return result, links

    if not robots_allowed(final_url):

        result['reason'] = 'Redirect blocked by robots.txt'

        return result, links

    soup = BeautifulSoup(
        response['html'],
        'html.parser'
    )

    noindex = False

    for meta in soup.find_all('meta'):

        name = meta.get('name', '').lower()

        if name in ('robots', 'googlebot'):

            content = meta.get(
                'content', ''
            ).lower()

            directives = content.replace(',', ' ').split()

            if 'noindex' in directives or 'none' in directives:

                noindex = True

    xrobots = (
        response.get('x_robots_tag') or ''
    ).lower()

    if 'noindex' in xrobots or 'none' in xrobots:

        noindex = True

    canonical = soup.find(
        'link',
        rel='canonical'
    )

    canonical_url = final_url

    if canonical and canonical.get('href'):

        canonical_url = normalize_url(
            urljoin(
                final_url,
                canonical['href']
            )
        )

    result['canonical'] = canonical_url or ''

    if noindex:

        result['reason'] = 'Noindex directive'

    elif canonical_url != final_url:

        result['reason'] = (
            'Non-canonical page: ' +
            str(canonical_url)
        )

    elif final_url != url:

        result['reason'] = 'Redirected URL'

        links.append(final_url)

    elif response['status_code'] != 200:

        result['reason'] = 'Non-200 HTTP response'

    else:

        result['status'] = 'Included'

        result['reason'] = 'Valid indexable candidate'

    base = soup.find('base', href=True)

    base_url = (
        urljoin(final_url, base['href'])
        if base else final_url
    )

    for anchor in soup.find_all('a', href=True):

        href = anchor.get('href', '').strip()

        if not href or href.startswith('#'):

            continue

        link = normalize_url(
            urljoin(base_url, href)
        )

        if link and same_origin(link, website):

            links.append(link)

    return result, list(dict.fromkeys(links))


@celery.task(name='tasks.sitemap_task.run_sitemap')
def run_sitemap(sid, generation):

    try:

        with lock(sid):

            state = load(sid)

            if not state:

                return

            if state['generation'] != generation:

                return

            if state['status'] not in ('queued', 'stopping'):

                return

            if state['stop']:

                state['status'] = 'paused'

                save(sid, state)

                return

            state['status'] = 'running'

            save(sid, state)

        robots_allowed = get_robots_policy(
            state['website']
        )

        while True:

            with lock(sid):

                state = load(sid)

                if not state:

                    return

                if state['generation'] != generation:

                    return

                remaining = r.llen(
                    key(sid, 'queue')
                )

                if state['stop']:

                    state['status'] = 'paused'

                elif remaining == 0:

                    state['status'] = 'completed'

                elif state['checked'] >= state['max_pages']:

                    state['status'] = 'limit_reached'

                elif state['checked'] >= state['target']:

                    state['status'] = 'paused'

                else:

                    state['status'] = 'running'

                if state['status'] != 'running':

                    state['current_url'] = None

                    save(sid, state)

                    return

                raw = r.lindex(
                    key(sid, 'queue'), 0
                )

                item = json.loads(raw)

                url = item['url']

                depth = item['depth']

                state['current_url'] = url

                save(sid, state)

            try:

                result, links = inspect_page(
                    url,
                    state['website'],
                    robots_allowed
                )

            except Exception as exc:

                result = {
                    'url': url,
                    'status': 'Failed',
                    'reason': type(exc).__name__,
                    'canonical': '',
                    'http_status': None
                }

                links = []

            result['depth'] = depth

            with lock(sid):

                state = load(sid)

                if not state:

                    return

                if state['generation'] != generation:

                    return

                new_items = []

                if depth < state['max_depth']:

                    discovered = r.scard(
                        key(sid, 'seen')
                    )

                    for link in links:

                        if discovered >= MAX_DISCOVERED:

                            break

                        if r.sismember(
                            key(sid, 'seen'), link
                        ):

                            continue

                        new_items.append(link)

                        discovered += 1

                state['checked'] += 1

                status = result['status'].lower()

                state[status] += 1

                state['updated'] = time.time()

                # Save result and queue changes atomically
                with r.pipeline() as pipe:

                    pipe.lpop(key(sid, 'queue'))

                    pipe.rpush(
                        key(sid, 'results'),
                        json.dumps(result)
                    )

                    for link in new_items:

                        pipe.sadd(
                            key(sid, 'seen'), link
                        )

                        pipe.rpush(
                            key(sid, 'queue'),
                            json.dumps({
                                'url': link,
                                'depth': depth + 1
                            })
                        )

                    pipe.set(
                        key(sid, 'state'),
                        json.dumps(state),
                        ex=86400
                    )

                    for part in (
                        'queue', 'seen', 'results'
                    ):

                        pipe.expire(
                            key(sid, part), 86400
                        )

                    pipe.execute()

            time.sleep(REQUEST_DELAY)

    except Exception:

        with lock(sid):

            state = load(sid)

            if state and state['generation'] == generation:

                state['status'] = 'failed'

                state['error'] = 'Background crawling failed'

                save(sid, state)

        raise