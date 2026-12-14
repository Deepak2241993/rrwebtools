import json
import uuid
import io
import zipfile

from flask import (
    request,
    jsonify,
    session,
    Response,
    send_file
)

from redis.exceptions import RedisError

from routes.api.seotoolapi import seotool

from services.httpsredirect import validate_url

from services.sitemapgenerator import normalize_url

from services.sitemap_scan import (
    r, key, create, owned,
    snapshot, lock, save,
    included_urls, generate_xml,
    generate_index,
    MAX_PAGES, MAX_DEPTH,
    BATCH, CHUNK_SIZE
)

from tasks.sitemap_task import run_sitemap


def owner():

    if 'sitemap_owner' not in session:

        session['sitemap_owner'] = uuid.uuid4().hex

    return session['sitemap_owner']


def reply(data):

    return jsonify(
        status=True,
        data=data
    )


def error(message, code=400):

    return jsonify(
        status=False,
        message=message
    ), code


def enqueue(sid, generation):

    try:

        run_sitemap.delay(sid, generation)

    except Exception:

        with lock(sid):

            state = owned(sid, owner())

            if state['generation'] == generation:

                state['status'] = 'failed'

                state['error'] = 'Celery queue unavailable'

                save(sid, state)

        raise


@seotool.route('/sitemap/scans', methods=['POST'])
def sitemap_scan_start():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return error('Invalid JSON')

    try:

        url = data.get('url', '')

        mode = data.get('mode', 'all')

        max_pages = int(
            data.get('max_pages', MAX_PAGES)
        )

        max_depth = int(
            data.get('max_depth', 3)
        )

        if not isinstance(url, str):

            return error('Invalid URL')

        url = url.strip()

        if not url:

            return error('Website URL is required')

        if '://' not in url:

            url = 'https://' + url

        url = normalize_url(url)

        if not url:

            return error('Invalid website URL')

        validate_url(url)

        if mode not in ('all', 'next'):

            return error('Invalid scan mode')

        if not 1 <= max_pages <= MAX_PAGES:

            return error('Invalid page limit')

        if not 0 <= max_depth <= MAX_DEPTH:

            return error('Invalid crawl depth')

        r.ping()

        sid, generation = create(
            owner(),
            url,
            max_pages,
            max_depth,
            mode
        )

        enqueue(sid, generation)

        return reply({
            'scan_id': sid
        }), 202

    except (ValueError, TypeError):

        return error('Invalid scan configuration')

    except RedisError:

        return error(
            'Redis server is unavailable',
            503
        )

    except Exception:

        return error(
            'Unable to start sitemap scan',
            503
        )


@seotool.route('/sitemap/scans/<sid>')
def sitemap_scan_status(sid):

    try:

        return reply(snapshot(sid, owner()))

    except LookupError:

        return error('Scan not found', 404)

    except RedisError:

        return error('Redis unavailable', 503)


@seotool.route(
    '/sitemap/scans/<sid>/resume',
    methods=['POST']
)
def sitemap_scan_resume(sid):

    data = request.get_json(silent=True) or {}

    if not isinstance(data, dict):

        return error('Invalid JSON')

    mode = data.get('mode', 'next')

    if mode not in ('all', 'next'):

        return error('Invalid mode')

    try:

        with lock(sid):

            state = owned(sid, owner())

            if state['status'] in (
                'queued', 'running', 'stopping'
            ):

                return error('Scan already running', 409)

            if state['checked'] >= state['max_pages']:

                return error('Maximum page limit reached', 409)

            if not r.llen(key(sid, 'queue')):

                return error('Scan completed', 409)

            generation = uuid.uuid4().hex

            state.update({
                'generation': generation,
                'status': 'queued',
                'mode': mode,
                'stop': False,
                'error': None,
                'target': (
                    state['max_pages']
                    if mode == 'all'
                    else min(
                        state['checked'] + BATCH,
                        state['max_pages']
                    )
                )
            })

            save(sid, state)

        enqueue(sid, generation)

        return reply({
            'scan_id': sid
        }), 202

    except LookupError:

        return error('Scan not found', 404)

    except Exception:

        return error('Unable to resume scan', 503)


@seotool.route(
    '/sitemap/scans/<sid>/stop',
    methods=['POST']
)
def sitemap_scan_stop(sid):

    try:

        with lock(sid):

            state = owned(sid, owner())

            if state['status'] in (
                'queued', 'running', 'stopping'
            ):

                state['stop'] = True

                state['status'] = 'stopping'

                save(sid, state)

        return reply({
            'scan_id': sid
        })

    except LookupError:

        return error('Scan not found', 404)

    except RedisError:

        return error('Redis unavailable', 503)


@seotool.route('/sitemap/scans/<sid>/results')
def sitemap_scan_results(sid):

    try:

        owned(sid, owner())

        offset = max(
            0,
            request.args.get('offset', 0, type=int)
        )

        rows = r.lrange(
            key(sid, 'results'),
            offset,
            offset + 99
        )

        return reply({
            'results': [
                json.loads(row) for row in rows
            ],
            'next_offset': offset + len(rows)
        })

    except LookupError:

        return error('Scan not found', 404)

    except RedisError:

        return error('Redis unavailable', 503)


@seotool.route('/sitemap/scans/<sid>/xml')
def sitemap_scan_xml(sid):

    try:

        owned(sid, owner())

        urls = included_urls(sid)

        return Response(
            generate_xml(urls),
            mimetype='application/xml',
            headers={
                'Content-Disposition':
                    'attachment; filename="sitemap.xml"',
                'Cache-Control': 'no-store'
            }
        )

    except LookupError:

        return error('Scan not found', 404)

    except RedisError:

        return error('Redis unavailable', 503)


@seotool.route('/sitemap/scans/<sid>/index')
def sitemap_scan_index(sid):

    try:

        state = owned(sid, owner())

        urls = included_urls(sid)

        if not urls:

            return error('No sitemap URLs available')

        # Assumes sitemap files will be uploaded
        # to the website root directory.

        from urllib.parse import urlparse

        parsed = urlparse(state['website'])

        origin = f'{parsed.scheme}://{parsed.netloc}'

        locations = []

        output = io.BytesIO()

        with zipfile.ZipFile(
            output,
            'w',
            zipfile.ZIP_DEFLATED
        ) as archive:

            for index in range(
                0, len(urls), CHUNK_SIZE
            ):

                number = index // CHUNK_SIZE + 1

                filename = f'sitemap-{number}.xml'

                chunk = urls[
                    index:index + CHUNK_SIZE
                ]

                archive.writestr(
                    filename,
                    generate_xml(chunk)
                )

                locations.append(
                    origin + '/' + filename
                )

            archive.writestr(
                'sitemap-index.xml',
                generate_index(locations)
            )

        output.seek(0)

        return send_file(
            output,
            mimetype='application/zip',
            as_attachment=True,
            download_name='sitemap-index.zip'
        )

    except LookupError:

        return error('Scan not found', 404)

    except RedisError:

        return error('Redis unavailable', 503)