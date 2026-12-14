from flask import Blueprint, request, jsonify  # type: ignore
from helpers.request_helper import get_request_data
from services.securitycheck import check_headers
from services.sslcheck import check_ssl
from services.dnslookup import check_dns
from services.domainexpiry import check_domain_expiry
from services.httpsredirect import check_https_redirect
from services.cookiesecurity import check_cookie_security
from services.wordpresssecurity import check_wordpress_security
from services.securityaudit import check_website_security_audit

securitytool = Blueprint('securitytool', __name__)

@securitytool.route('/headers', methods=['POST'])
def securitycheck():

    data = get_request_data()

    if not isinstance(data, dict):

        return jsonify({
            "status": False,
            "message": "Invalid JSON request"
        }), 400

    url = data.get('url', '')

    if not isinstance(url, str) or not url.strip():

        return jsonify({
            "status": False,
            "message": "Please enter a URL"
        }), 400

    result = check_headers(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "Security headers checked successfully",
        "data": result
    }), 200


# For SSL check, you can create a separate route in the same blueprint or a different blueprint. Here's an example of how you might implement an SSL check route:

@securitytool.route('/ssl', methods=['POST'])
def sslcheck():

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
            "message": "Please enter a URL"
        }), 400

    result = check_ssl(url.strip())

    if "error" in result:
        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "SSL certificate checked successfully",
        "data": result
    }), 200

# For DNS lookup, you can create a separate route in the same blueprint or a different blueprint. Here's an example of how you might implement a DNS lookup route:
@securitytool.route('/dns', methods=['POST'])
def dnslookup():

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
            "message": "Please enter a domain name"
        }), 400

    result = check_dns(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "DNS records checked successfully",
        "data": result
    }), 200

# For Domain Expiry check, you can create a separate route in the same blueprint or a different blueprint. Here's an example of how you might implement a Domain Expiry check route:
@securitytool.route('/domain-expiry', methods=['POST'])
def domainexpiry():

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
            "message": "Please enter a domain name"
        }), 400

    result = check_domain_expiry(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "Domain information checked successfully",
        "data": result
    }), 200

# For HTTPS Redirect check, you can create a separate route in the same blueprint or a different blueprint. Here's an example of how you might implement an HTTPS Redirect check route:
@securitytool.route('/https-redirect', methods=['POST'])
def httpsredirect():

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

    result = check_https_redirect(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    return jsonify({
        "status": True,
        "message": "HTTPS redirect checked successfully",
        "data": result
    }), 200

# Cookie check route can be implemented similarly, but since the original code does not provide a specific function for cookie checking, you would need to implement that functionality in the services layer and then create a corresponding route here.
@securitytool.route('/cookie-security', methods=['POST'])
def cookiesecurity():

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

    result = check_cookie_security(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    response = jsonify({
        "status": True,
        "message": "Cookie security checked successfully",
        "data": result
    })

    # Prevent caching of sensitive cookie values
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Pragma'] = 'no-cache'
    return response, 200

# For WordPress security check, you can create a separate route in the same blueprint or a different blueprint. Here's an example of how you might implement a WordPress security check route:
@securitytool.route('/wordpress-security', methods=['POST'])
def wordpresssecurity():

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

    result = check_wordpress_security(url.strip())

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    response = jsonify({

        "status": True,

        "message": "WordPress security checked successfully",

        "data": result

    })

    response.headers['Cache-Control'] = 'no-store'

    return response, 200


# website security Audit
from services.securityaudit import check_website_security_audit
from helpers.request_helper import get_request_data


@securitytool.route('/security-audit', methods=['POST'])
def securityaudit():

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

    result = check_website_security_audit(
        url.strip()
    )

    if "error" in result:

        return jsonify({
            "status": False,
            "message": result["error"]
        }), 400

    response = jsonify({

        "status": True,

        "message": "Website security audit completed",

        "data": result

    })

    response.headers['Cache-Control'] = 'no-store'

    return response, 200