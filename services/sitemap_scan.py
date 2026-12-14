import os
import json
import uuid
import time

from dotenv import load_dotenv
from redis import Redis
from xml.etree.ElementTree import (
    Element, SubElement, tostring, indent
)

load_dotenv()

r = Redis.from_url(
    os.getenv(
        'REDIS_URL',
        'redis://127.0.0.1:6379/0'
    ),
    decode_responses=True,
    socket_connect_timeout=5,
    socket_timeout=5
)

MAX_PAGES = int(os.getenv('SITEMAP_MAX_PAGES', 5000))
BATCH = int(os.getenv('SITEMAP_BATCH_SIZE', 50))
TTL = int(os.getenv('SITEMAP_SCAN_TTL', 86400))
MAX_DEPTH = int(os.getenv('SITEMAP_MAX_DEPTH', 10))
MAX_DISCOVERED = int(os.getenv('SITEMAP_MAX_DISCOVERED', 20000))
CHUNK_SIZE = int(os.getenv('SITEMAP_INDEX_CHUNK_SIZE', 1000))

PARTS = ('state', 'queue', 'seen', 'results')


def key(sid, part):

    return f'sitemap:{sid}:{part}'


def lock(sid):

    return r.lock(
        key(sid, 'lock'),
        timeout=30,
        blocking_timeout=5
    )


def load(sid):

    raw = r.get(key(sid, 'state'))

    return json.loads(raw) if raw else None


def save(sid, state):

    state['updated'] = time.time()

    with r.pipeline() as pipe:

        pipe.set(
            key(sid, 'state'),
            json.dumps(state),
            ex=TTL
        )

        for part in PARTS:
            pipe.expire(key(sid, part), TTL)

        pipe.execute()


def create(owner, url, max_pages, max_depth, mode):

    sid = uuid.uuid4().hex

    state = {
        'owner': owner,
        'website': url,
        'status': 'queued',
        'generation': uuid.uuid4().hex,
        'mode': mode,
        'max_pages': max_pages,
        'max_depth': max_depth,
        'target': (
            max_pages if mode == 'all'
            else min(BATCH, max_pages)
        ),
        'checked': 0,
        'included': 0,
        'skipped': 0,
        'failed': 0,
        'stop': False,
        'error': None,
        'current_url': None
    }

    r.rpush(
        key(sid, 'queue'),
        json.dumps({
            'url': url,
            'depth': 0
        })
    )

    r.sadd(key(sid, 'seen'), url)

    save(sid, state)

    return sid, state['generation']


def owned(sid, owner):

    state = load(sid)

    if not state or state['owner'] != owner:

        raise LookupError('Scan not found')

    return state


def snapshot(sid, owner):

    state = owned(sid, owner)

    result = {
        k: v for k, v in state.items()
        if k not in ('owner', 'generation')
    }

    result['discovered'] = r.scard(
        key(sid, 'seen')
    )

    result['remaining'] = r.llen(
        key(sid, 'queue')
    )

    result['progress'] = round(
        min(
            100,
            state['checked'] /
            max(state['target'], 1) * 100
        ),
        2
    )

    if state['status'] == 'completed':

        result['progress'] = 100

    return result


def included_urls(sid):

    urls = []

    for raw in r.lrange(key(sid, 'results'), 0, -1):

        item = json.loads(raw)

        if item['status'] == 'Included':

            urls.append(item['url'])

    return sorted(set(urls))


def generate_xml(urls):

    root = Element(
        'urlset',
        xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'
    )

    for url in urls:

        item = SubElement(root, 'url')

        SubElement(item, 'loc').text = url

    indent(root, space='    ')

    return tostring(
        root,
        encoding='utf-8',
        xml_declaration=True
    ).decode('utf-8')


def generate_index(locations):

    root = Element(
        'sitemapindex',
        xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'
    )

    for location in locations:

        item = SubElement(root, 'sitemap')

        SubElement(item, 'loc').text = location

    indent(root, space='    ')

    return tostring(
        root,
        encoding='utf-8',
        xml_declaration=True
    ).decode('utf-8')