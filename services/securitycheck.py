import requests
from urllib.parse import urlparse

SECURITY_HEADERS = [
    "X-Frame-Options",
    "X-Content-Type-Options",
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "Referrer-Policy",
    "Permissions-Policy",
    "Cross-Origin-Embedder-Policy",
    "Cross-Origin-Resource-Policy",
    "Cross-Origin-Opener-Policy"
]


def check_headers(url):

    url = url.strip()

    if not urlparse(url).scheme:
        url = "https://" + url

    if urlparse(url).scheme not in ("http", "https"):
        return {"error": "Invalid URL"}

    try:
        response = requests.get(
            url,
            timeout=15,
            allow_redirects=True,
            headers={
                "User-Agent": "SecurityHeadersChecker/1.0"
            }
        )

        present = []
        missing = []

        for header in SECURITY_HEADERS:

            if header in response.headers:

                present.append({
                    "name": header,
                    "value": response.headers[header]
                })

            else:
                missing.append(header)

        return {
            "url": response.url,
            "present": present,
            "missing": missing,
            "present_count": len(present),
            "missing_count": len(missing)
        }

    except requests.exceptions.RequestException:
        return {"error": "Unable to analyze the website."}