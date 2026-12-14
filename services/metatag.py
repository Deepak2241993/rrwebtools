import time
import urllib3
import certifi
import socket

from bs4 import BeautifulSoup

from urllib.parse import (
    urlparse,
    urljoin,
    urlunparse
)

from services.httpsredirect import validate_url


MAX_REDIRECTS = 5

MAX_HTML_SIZE = 2 * 1024 * 1024

REDIRECT_CODES = [301, 302, 303, 307, 308]


# Fetch website HTML
def fetch_html(url):

    visited = set()

    for attempt in range(MAX_REDIRECTS + 1):

        if url in visited:

            raise ValueError("Redirect loop detected")

        visited.add(url)

        parsed, hostname, public_ip, port = validate_url(url)

        timeout = urllib3.Timeout(
            connect=5,
            read=8
        )

        if parsed.scheme == 'https':

            pool = urllib3.HTTPSConnectionPool(

                host=public_ip,

                port=port,

                server_hostname=hostname,

                assert_hostname=hostname,

                cert_reqs='CERT_REQUIRED',

                ca_certs=certifi.where(),

                timeout=timeout

            )

        else:

            pool = urllib3.HTTPConnectionPool(

                host=public_ip,

                port=port,

                timeout=timeout

            )

        path = urlunparse((

            '',

            '',

            parsed.path or '/',

            parsed.params,

            parsed.query,

            ''

        ))

        response = None

        try:

            response = pool.request(

                'GET',

                path,

                headers={

                    'Host': parsed.netloc,

                    'User-Agent': 'RRInfo-MetaTagChecker/1.0',

                    'Accept': 'text/html,application/xhtml+xml',

                    'Accept-Encoding': 'identity'

                },

                redirect=False,

                retries=False,

                preload_content=False

            )

            status_code = response.status

            # Handle redirects
            if status_code in REDIRECT_CODES:

                location = response.headers.get('Location')

                if not location:

                    raise ValueError(
                        "Invalid redirect response"
                    )

                url = urljoin(url, location)

                url = urlparse(url)._replace(
                    fragment=''
                ).geturl()

                continue

            # Check HTTP status
            if status_code >= 400:

                raise ValueError(
                    f"Website returned HTTP {status_code}"
                )

            content_type = response.headers.get(
                'Content-Type', ''
            ).lower()

            if (
                'text/html' not in content_type
                and 'application/xhtml+xml' not in content_type
            ):

                raise ValueError(
                    "URL does not return an HTML page"
                )

            # Reject unexpected compression
            encoding = response.headers.get(
                'Content-Encoding', 'identity'
            ).lower()

            if encoding not in ('', 'identity'):

                raise ValueError(
                    "Unsupported response compression"
                )

            # Limit downloaded HTML size
            html = response.read(
                MAX_HTML_SIZE + 1,
                decode_content=False
            )

            if len(html) > MAX_HTML_SIZE:

                raise ValueError(
                    "Website HTML exceeds the 2 MB limit"
                )

            return {

                "html": html,

                "final_url": url,

                "status_code": status_code,

                "content_type": content_type,

                "html_size_bytes": len(html),

                "x_robots_tag": response.headers.get(
                    'X-Robots-Tag'
                )

            }

        finally:

            if response is not None:

                response.close()

            pool.close()

    raise ValueError("Too many redirects")


# Get all meta tag values
def get_meta_values(soup, attribute, name):

    values = []

    for tag in soup.find_all('meta'):

        attribute_value = tag.get(attribute, '')

        if str(attribute_value).lower() == name.lower():

            content = tag.get('content', '')

            values.append(content.strip())

    return values


# Get first meta tag value
def get_meta(soup, name):

    values = get_meta_values(
        soup,
        'name',
        name
    )

    return values[0] if values else None


# Get Open Graph meta tag
def get_og(soup, name):

    values = get_meta_values(
        soup,
        'property',
        name
    )

    return values[0] if values else None


# Get Twitter meta tag
def get_twitter(soup, name):

    values = get_meta_values(
        soup,
        'name',
        name
    )

    if not values:

        values = get_meta_values(
            soup,
            'property',
            name
        )

    return values[0] if values else None


# Check recommended text length
def check_length(value, minimum, maximum):

    if not value:

        return "Missing"

    length = len(value)

    if length < minimum:

        return "Too Short"

    if length > maximum:

        return "Too Long"

    return "Good"


# Create meta tag result
def create_tag(name, value, important=False):

    return {

        "name": name,

        "value": value,

        "length": len(value) if value else 0,

        "important": important,

        "status": "Present" if value else "Missing"

    }


# Main Meta Tag Checker
def check_meta_tags(url):

    start_time = time.monotonic()

    try:

        if not isinstance(url, str) or not url.strip():

            return {
                "error": "Please enter a website URL"
            }

        url = url.strip()

        if len(url) > 2048:

            return {
                "error": "Website URL is too long"
            }

        if '://' not in url:

            url = 'https://' + url

        url = urlparse(url)._replace(
            fragment=''
        ).geturl()

        website = fetch_html(url)

        soup = BeautifulSoup(
            website["html"],
            'html.parser'
        )

        final_url = website["final_url"]

        # Title tag
        title = None

        if soup.title:

            title = soup.title.get_text(
                strip=True
            )

        # Basic meta tags
        description = get_meta(
            soup, 'description'
        )

        keywords = get_meta(
            soup, 'keywords'
        )

        robots = get_meta(
            soup, 'robots'
        )

        viewport = get_meta(
            soup, 'viewport'
        )

        author = get_meta(
            soup, 'author'
        )

        # Canonical URL
        canonical_tag = soup.find(
            'link',
            rel='canonical'
        )

        canonical = None

        if canonical_tag:

            canonical = canonical_tag.get('href')

            if canonical:

                canonical = urljoin(
                    final_url,
                    canonical
                )

        # Charset
        charset_tag = soup.find(
            'meta',
            charset=True
        )

        charset = None

        if charset_tag:

            charset = charset_tag.get('charset')

        # HTML language
        language = None

        if soup.html:

            language = soup.html.get('lang')

        # H1 headings
        h1_headings = [

            heading.get_text(
                ' ',
                strip=True
            )

            for heading in soup.find_all('h1')

        ]

        # Open Graph tags
        open_graph = {

            "og:title": get_og(
                soup, 'og:title'
            ),

            "og:description": get_og(
                soup, 'og:description'
            ),

            "og:image": get_og(
                soup, 'og:image'
            ),

            "og:url": get_og(
                soup, 'og:url'
            ),

            "og:type": get_og(
                soup, 'og:type'
            ),

            "og:site_name": get_og(
                soup, 'og:site_name'
            )

        }

        # Twitter tags
        twitter = {

            "twitter:card": get_twitter(
                soup, 'twitter:card'
            ),

            "twitter:title": get_twitter(
                soup, 'twitter:title'
            ),

            "twitter:description": get_twitter(
                soup, 'twitter:description'
            ),

            "twitter:image": get_twitter(
                soup, 'twitter:image'
            )

        }

        # Basic SEO tags
        meta_tags = [

            create_tag(
                "Title", title, True
            ),

            create_tag(
                "Meta Description", description, True
            ),

            create_tag(
                "Meta Keywords", keywords
            ),

            create_tag(
                "Meta Robots", robots
            ),

            create_tag(
                "Canonical URL", canonical, True
            ),

            create_tag(
                "Viewport", viewport, True
            ),

            create_tag(
                "Charset", charset
            ),

            create_tag(
                "Author", author
            ),

            create_tag(
                "HTML Language", language
            )

        ]

        # Open Graph results
        og_tags = [

            create_tag(name, value)

            for name, value in open_graph.items()

        ]

        # Twitter results
        twitter_tags = [

            create_tag(name, value)

            for name, value in twitter.items()

        ]

        # Title and description analysis
        title_status = check_length(
            title, 30, 60
        )

        description_status = check_length(
            description, 70, 160
        )

        # Detect duplicate tags
        duplicate_tags = []

        duplicate_checks = {

            "Title": len(
                soup.find_all('title')
            ),

            "Meta Description": len(
                get_meta_values(
                    soup, 'name', 'description'
                )
            ),

            "Meta Robots": len(
                get_meta_values(
                    soup, 'name', 'robots'
                )
            ),

            "Canonical URL": len(
                soup.find_all(
                    'link', rel='canonical'
                )
            ),

            "Viewport": len(
                get_meta_values(
                    soup, 'name', 'viewport'
                )
            )

        }

        for name, count in duplicate_checks.items():

            if count > 1:

                duplicate_tags.append({

                    "name": name,

                    "count": count

                })

        # SEO findings
        findings = []

        def add_finding(
            category,
            severity,
            message,
            recommendation
        ):

            findings.append({

                "category": category,

                "severity": severity,

                "message": message,

                "recommendation": recommendation

            })

        # Title analysis
        if title_status != 'Good':

            add_finding(

                "Title",

                "High" if not title else "Medium",

                f"Title status: {title_status}",

                "Use a descriptive title of approximately "
                "30 to 60 characters."

            )

        # Description analysis
        if description_status != 'Good':

            add_finding(

                "Meta Description",

                "Medium",

                f"Description status: {description_status}",

                "Write a unique description of approximately "
                "70 to 160 characters."

            )

        # Canonical check
        if not canonical:

            add_finding(

                "Canonical URL",

                "Medium",

                "Canonical URL is missing",

                "Add an appropriate canonical URL."

            )

        # Viewport check
        if not viewport:

            add_finding(

                "Viewport",

                "Medium",

                "Viewport meta tag is missing",

                "Configure the viewport for mobile devices."

            )

        # HTML language check
        if not language:

            add_finding(

                "HTML Language",

                "Low",

                "HTML language attribute is missing",

                "Add an appropriate lang attribute "
                "to the HTML element."

            )

        # H1 check
        if not h1_headings or not any(h1_headings):

            add_finding(

                "H1 Heading",

                "Medium",

                "Non-empty H1 heading is missing",

                "Add a descriptive main page heading."

            )

        elif len(h1_headings) > 1:

            add_finding(

                "H1 Heading",

                "Info",

                "Multiple H1 headings detected",

                "Review the page heading hierarchy."

            )

        # Robots indexing check
        robots_directives = ' '.join([

            robots or '',

            website["x_robots_tag"] or ''

        ]).lower()

        directives = robots_directives.replace(
            ',', ' '
        ).split()

        if (
            'noindex' in directives
            or 'none' in directives
        ):

            add_finding(

                "Meta Robots",

                "Info",

                "Noindex directive detected",

                "Verify whether this page should be "
                "excluded from search engine indexing."

            )

        # Open Graph checks
        for name in [

            'og:title',

            'og:description',

            'og:image'

        ]:

            if not open_graph[name]:

                add_finding(

                    "Open Graph",

                    "Low",

                    f"{name} is missing",

                    f"Add {name} for improved social sharing."

                )

        # Twitter card check
        if not twitter['twitter:card']:

            add_finding(

                "Twitter Card",

                "Low",

                "Twitter card is missing",

                "Configure a suitable twitter:card meta tag."

            )

        # Duplicate tag checks
        for duplicate in duplicate_tags:

            add_finding(

                duplicate["name"],

                "Medium",

                f'{duplicate["count"]} duplicate tags detected',

                "Review and remove conflicting duplicate tags."

            )

        # Custom meta tag score
        weights = {

            "High": 15,

            "Medium": 8,

            "Low": 3,

            "Info": 0

        }

        deduction = sum(

            weights[finding["severity"]]

            for finding in findings

        )

        seo_score = max(
            0,
            100 - deduction
        )

        all_tags = (
            meta_tags
            + og_tags
            + twitter_tags
        )

        present_tags = [

            tag for tag in all_tags

            if tag["status"] == "Present"

        ]

        missing_tags = [

            tag for tag in all_tags

            if tag["status"] == "Missing"

        ]

        recommendations = list(

            dict.fromkeys(

                finding["recommendation"]

                for finding in findings

            )

        )

        return {

            "url": url,

            "final_url": final_url,

            "status_code": website["status_code"],

            "seo_score": seo_score,

            "total_tags": len(all_tags),

            "present_count": len(present_tags),

            "missing_count": len(missing_tags),

            "title": {

                "value": title,

                "length": len(title) if title else 0,

                "recommended_length": "30-60",

                "status": title_status

            },

            "description": {

                "value": description,

                "length": len(description)
                    if description else 0,

                "recommended_length": "70-160",

                "status": description_status

            },

            "canonical": canonical,

            "robots": robots,

            "x_robots_tag": website["x_robots_tag"],

            "h1_count": len(h1_headings),

            "h1_headings": h1_headings,

            "meta_tags": meta_tags,

            "open_graph": og_tags,

            "twitter_tags": twitter_tags,

            "missing_tags": missing_tags,

            "duplicate_tags": duplicate_tags,

            "findings": findings,

            "recommendations": recommendations,

            "html_size_kb": round(
                website["html_size_bytes"] / 1024,
                2
            ),

            "response_time_ms": round(

                (time.monotonic() - start_time) * 1000,

                2

            )

        }

    except socket.gaierror:

        return {
            "error": "Domain not found"
        }

    except urllib3.exceptions.SSLError:

        return {
            "error": "SSL certificate verification failed"
        }

    except urllib3.exceptions.TimeoutError:

        return {
            "error": "Website connection timed out"
        }

    except ValueError as e:

        return {
            "error": str(e)
        }

    except (urllib3.exceptions.HTTPError, OSError):

        return {
            "error": "Unable to connect to website"
        }