from flask import Blueprint, jsonify

from helpers.request_helper import get_request_data

from services.metatag import check_meta_tags
from services.headingchecker import check_headings
from services.brokenlink import check_broken_links
from services.sitemapgenerator import (
    generate_sitemap,
    get_robots_policy
)
from services.robotschecker import check_robots
from services.imagealtchecker import check_image_alt
from services.opengraphchecker import check_open_graph
from services.seoaudit import run_seo_audit


seotool = Blueprint('seotool', __name__)


# Meta Tag Checker API
@seotool.route('/meta-tag', methods=['POST'])
def metatag():

    data = get_request_data()

    if not isinstance(data, dict):
        return jsonify({
            "status": False,
            "message": "Invalid request"
        }), 400

    url = data.get('url', '')

    if not isinstance(url, str) or not url.strip():
        return jsonify({
            "status": False,
            "message": "Please enter a website URL"
        }), 400

    result = check_meta_tags(url.strip())

    if "error" in result:
        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "Meta tags checked successfully",
        "data": result
    }), 200


# Heading Checker API
@seotool.route('/heading-checker', methods=['POST'])
def headingchecker():

    data = get_request_data()

    if not isinstance(data, dict):
        return jsonify({
            "status": False,
            "message": "Invalid request"
        }), 400

    url = data.get('url', '')

    if not isinstance(url, str) or not url.strip():
        return jsonify({
            "status": False,
            "message": "Please enter a website URL"
        }), 400

    result = check_headings(url.strip())

    if "error" in result:
        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "Website headings checked successfully",
        "data": result
    }), 200


# Basic Broken Link Checker API
@seotool.route('/broken-link', methods=['POST'])
def brokenlink():

    data = get_request_data()

    if not isinstance(data, dict):
        return jsonify({
            "status": False,
            "message": "Invalid request"
        }), 400

    url = data.get('url', '')

    if not isinstance(url, str) or not url.strip():
        return jsonify({
            "status": False,
            "message": "Please enter a website URL"
        }), 400

    result = check_broken_links(url.strip())

    if "error" in result:
        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "Broken link analysis completed successfully",
        "data": result
    }), 200

# Site Map Generator API
@seotool.route('/sitemap-generator', methods=['POST'])
def sitemapgenerator():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    url = data.get('url', '')

    if not isinstance(url, str) or not url.strip():

        return jsonify({
            'status': False,
            'message': 'Website URL is required'
        }), 400

    url = url.strip()

    if '://' not in url:
        url = 'https://' + url

    try:

        max_pages = int(data.get('max_pages', 20))

        if not 1 <= max_pages <= 20:
            raise ValueError('Invalid page limit')

        robots_policy = get_robots_policy(url)

        result = generate_sitemap(
            url,
            max_pages,
            robots_policy
        )

        return jsonify({
            'status': True,
            'message': 'Sitemap generated successfully',
            'data': result
        }), 200

    except ValueError:

        return jsonify({
            'status': False,
            'message': 'Invalid URL, page limit or robots.txt unavailable'
        }), 400

    except Exception:

        return jsonify({
            'status': False,
            'message': 'Unable to generate sitemap'
        }), 502


    # For Robots.txt Checker API
@seotool.route('/robots-checker', methods=['POST'])
def robotschecker():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    url = data.get('url', '')

    test_path = data.get('test_path', '/')

    user_agent = data.get('user_agent', 'Googlebot')

    if (
        not isinstance(url, str)
        or not url.strip()
        or len(url) > 2048
    ):

        return jsonify({
            'status': False,
            'message': 'Valid website URL is required'
        }), 400

    if (
        not isinstance(test_path, str)
        or len(test_path) > 2048
        or not isinstance(user_agent, str)
        or not user_agent.strip()
        or len(user_agent) > 100
    ):

        return jsonify({
            'status': False,
            'message': 'Invalid test URL or User-agent'
        }), 400

    try:

        result = check_robots(
            url,
            test_path,
            user_agent.strip()
        )

        return jsonify({
            'status': True,
            'message': 'Robots.txt analysis completed',
            'data': result
        }), 200

    except ValueError as e:

        return jsonify({
            'status': False,
            'message': str(e)
        }), 400

    except Exception:

        current_app.logger.exception(
            'Robots.txt check failed'
        )

        return jsonify({
            'status': False,
            'message': 'Unable to fetch robots.txt'
        }), 502

# Image Alt Checker API
@seotool.route('/image-alt-checker', methods=['POST'])
def imagealtchecker():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({

            'status': False,

            'message': 'Invalid request data'

        }), 400

    url = data.get('url', '')

    target_keyword = data.get('target_keyword', '')

    if (

        not isinstance(url, str)

        or not url.strip()

        or len(url) > 2048

    ):

        return jsonify({

            'status': False,

            'message': 'Valid website URL is required'

        }), 400

    if (

        not isinstance(target_keyword, str)

        or len(target_keyword) > 200

    ):

        return jsonify({

            'status': False,

            'message': 'Invalid target keyword'

        }), 400

    try:

        result = check_image_alt(

            url=url,

            target_keyword=target_keyword.strip()

        )

        return jsonify({

            'status': True,

            'message': 'Image ALT analysis completed',

            'data': result

        }), 200

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.exception(

            'Image ALT analysis failed'

        )

        return jsonify({

            'status': False,

            'message': 'Unable to analyze website images'

        }), 502

    # Open Graph Checker API
@seotool.route('/open-graph-checker', methods=['POST'])
def opengraphchecker():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    url = data.get('url', '')

    if (
        not isinstance(url, str)
        or not url.strip()
        or len(url) > 2048
    ):

        return jsonify({
            'status': False,
            'message': 'Valid website URL is required'
        }), 400

    try:

        result = check_open_graph(url)

        return jsonify({

            'status': True,

            'message': 'Open Graph analysis completed',

            'data': result

        }), 200

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.exception(
            'Open Graph analysis failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to analyze website'

        }), 502

@seotool.route('/seo-audit', methods=['POST'])
def seoaudit():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            'status': False,
            'message': 'Invalid request data'
        }), 400

    url = data.get('url', '')

    target_keyword = data.get(
        'target_keyword', ''
    )

    check_links = data.get(
        'check_links', False
    )

    if (
        not isinstance(url, str)
        or not url.strip()
        or len(url) > 2048
    ):

        return jsonify({
            'status': False,
            'message': 'Valid website URL is required'
        }), 400

    if (
        not isinstance(target_keyword, str)
        or len(target_keyword) > 200
        or not isinstance(check_links, bool)
    ):

        return jsonify({
            'status': False,
            'message': 'Invalid audit parameters'
        }), 400

    try:

        result = run_seo_audit(
            url=url.strip(),
            target_keyword=target_keyword.strip(),
            check_links=check_links
        )

        return jsonify({

            'status': True,

            'message': 'SEO audit completed successfully',

            'data': result

        }), 200

    except ValueError as e:

        return jsonify({

            'status': False,

            'message': str(e)

        }), 400

    except Exception:

        current_app.logger.exception(
            'SEO audit failed'
        )

        return jsonify({

            'status': False,

            'message': 'Unable to complete SEO audit'

        }), 502