import time
import socket
import urllib3
import certifi

from bs4 import BeautifulSoup

from collections import Counter

from concurrent.futures import ThreadPoolExecutor

from urllib.parse import (
    urlparse,
    urljoin,
    urlunparse
)

from services.metatag import fetch_html

from services.httpsredirect import validate_url

MAX_LINKS = 1000

MAX_WORKERS = 5

REDIRECT_CODES = [301, 302, 303, 307, 308]

# Send request to validated public website
def request_link(url, method='HEAD'):

    parsed, hostname, public_ip, port = validate_url(url)

    timeout = urllib3.Timeout(
        connect=3,
        read=5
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

            method,

            path,

            headers={

                'Host': parsed.netloc,

                'User-Agent': 'RRInfo-BrokenLinkChecker/1.0'

            },

            redirect=False,

            retries=False,

            preload_content=False

        )

        return {

            "status_code": response.status,

            "location": response.headers.get('Location')

        }

    finally:

        if response is not None:

            response.close()

        pool.close()

# Extract all unique links from HTML
def extract_links(soup, page_url):

    links = {}

    page_hostname = urlparse(page_url).hostname

    skipped_links = 0

    # Support HTML base URL
    base_tag = soup.find('base', href=True)

    base_url = page_url

    if base_tag:

        base_url = urljoin(
            page_url,
            base_tag.get('href')
        )

    for anchor in soup.find_all('a', href=True):

        href = anchor.get('href', '').strip()

        # Ignore unsupported links
        if not href or href.startswith('#'):

            skipped_links += 1

            continue

        if href.lower().startswith((

            'javascript:',

            'mailto:',

            'tel:',

            'sms:',

            'data:',

            'whatsapp:',

            'ftp:'

        )):

            skipped_links += 1

            continue

        try:

            absolute_url = urljoin(
                base_url,
                href
            )

            parsed = urlparse(absolute_url)

            if (
                parsed.scheme not in ('http', 'https')
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
            ):

                skipped_links += 1

                continue

            # Remove URL fragment
            absolute_url = parsed._replace(
                fragment=''
            ).geturl()

            if len(absolute_url) > 2048:

                skipped_links += 1

                continue

        except ValueError:

            skipped_links += 1

            continue

        # Get anchor text
        anchor_text = anchor.get_text(
            ' ',
            strip=True
        )

        # Image link alt text
        if not anchor_text:

            image = anchor.find('img')

            if image:

                anchor_text = image.get(
                    'alt', ''
                )

        rel = anchor.get('rel', [])

        if isinstance(rel, str):

            rel = rel.split()

        rel = [
            value.lower()
            for value in rel
        ]

        nofollow = 'nofollow' in rel

        # Internal or external link
        link_type = (

            "Internal"

            if parsed.hostname == page_hostname

            else "External"

        )

        # Avoid checking duplicate URLs
        if absolute_url in links:

            links[absolute_url]["occurrences"] += 1

            links[absolute_url]["nofollow"] = (

                links[absolute_url]["nofollow"]
                or nofollow

            )

            continue

        links[absolute_url] = {

            "url": absolute_url,

            "anchor_text": anchor_text,

            "type": link_type,

            "nofollow": nofollow,

            "occurrences": 1

        }

    return list(links.values()), skipped_links

# Check individual link
def check_single_link(link):

    start_time = time.monotonic()

    result = {

        **link,

        "status_code": None,

        "status": "Unknown",

        "redirect_url": None,

        "response_time_ms": 0,

        "error": None,

        "method": "HEAD"

    }

    try:

        response = request_link(
            link["url"],
            'HEAD'
        )

        status_code = response["status_code"]

        # Some websites do not support HEAD correctly
        # Confirm possible failures using GET
        if status_code in (

            400, 403, 404, 405, 410, 501

        ):

            response = request_link(
                link["url"],
                'GET'
            )

            result["method"] = "GET"

            status_code = response["status_code"]

        result["status_code"] = status_code

        # Working links
        if 200 <= status_code < 300:

            result["status"] = "Working"

        # Redirect links
        elif status_code in REDIRECT_CODES:

            location = response["location"]

            if location:

                result["status"] = "Redirect"

                result["redirect_url"] = urljoin(
                    link["url"],
                    location
                )

            else:

                result["status"] = "Unknown"

                result["error"] = (
                    "Redirect location is missing"
                )

        # Confirmed missing resources
        elif status_code in (404, 410):

            result["status"] = "Broken"

        # Authentication or access restrictions
        elif status_code in (401, 403, 429):

            result["status"] = "Restricted"

        # Other client errors
        elif 400 <= status_code < 500:

            result["status"] = "Client Error"

        # Server errors
        elif 500 <= status_code < 600:

            result["status"] = "Server Error"

    except socket.gaierror:

        result["status"] = "DNS Error"

        result["error"] = "Domain resolution failed"

    except urllib3.exceptions.SSLError:

        result["status"] = "SSL Error"

        result["error"] = (
            "SSL certificate verification failed"
        )

    except urllib3.exceptions.TimeoutError:

        result["status"] = "Timeout"

        result["error"] = "Connection timed out"

    except ValueError as e:

        result["status"] = "Blocked"

        result["error"] = str(e)

    except (urllib3.exceptions.HTTPError, OSError):

        result["status"] = "Connection Error"

        result["error"] = "Unable to connect to website"

    finally:

        result["response_time_ms"] = round(

            (time.monotonic() - start_time) * 1000,

            2

        )

    return result

# Main Broken Link Checker
def check_broken_links(url):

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

        # Fetch website HTML
        website = fetch_html(url)

        soup = BeautifulSoup(

            website["html"],

            'html.parser'

        )

        final_url = website["final_url"]

        # Extract links
        all_links, skipped_links = extract_links(

            soup,

            final_url

        )

        total_links = len(all_links)

        total_internal_links = sum(

            link["type"] == "Internal"

            for link in all_links

        )

        total_external_links = sum(

            link["type"] == "External"

            for link in all_links

        )

        # Limit number of checked links
        selected_links = all_links[:MAX_LINKS]

        # Check links concurrently
        with ThreadPoolExecutor(
            max_workers=MAX_WORKERS
        ) as executor:

            results = list(

                executor.map(

                    check_single_link,

                    selected_links

                )

            )

        # Count link statuses
        counts = Counter(

            link["status"]

            for link in results

        )

        checked_links = len(results)

        working_count = counts["Working"]

        broken_count = counts["Broken"]

        redirect_count = counts["Redirect"]

        restricted_count = counts["Restricted"]

        server_error_count = counts["Server Error"]

        timeout_count = counts["Timeout"]

        client_error_count = counts["Client Error"]

        dns_error_count = counts["DNS Error"]

        ssl_error_count = counts["SSL Error"]

        connection_error_count = counts["Connection Error"]

        blocked_count = counts["Blocked"]

        unknown_count = counts["Unknown"]

        # Separate link categories
        broken_links = [

            link for link in results

            if link["status"] == "Broken"

        ]

        working_links = [

            link for link in results

            if link["status"] == "Working"

        ]

        redirect_links = [

            link for link in results

            if link["status"] == "Redirect"

        ]

        internal_links = [

            link for link in results

            if link["type"] == "Internal"

        ]

        external_links = [

            link for link in results

            if link["type"] == "External"

        ]

        nofollow_links = [

            link for link in results

            if link["nofollow"]

        ]

        # Custom link health score
        health_score = None

        if checked_links > 0:

            health_score = round(

                working_count / checked_links * 100,

                2

            )

        # Findings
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

        if broken_count:

            add_finding(

                "Broken Links",

                "High",

                f"{broken_count} broken links detected",

                "Update or remove links returning "
                "HTTP 404 or 410."

            )

        if redirect_count:

            add_finding(

                "Redirect Links",

                "Low",

                f"{redirect_count} redirect links detected",

                "Verify redirect destinations and update "
                "links to the correct final URLs."

            )

        if server_error_count:

            add_finding(

                "Server Errors",

                "Medium",

                f"{server_error_count} server errors detected",

                "Check server logs or retry later to "
                "verify temporary server errors."

            )

        if restricted_count:

            add_finding(

                "Restricted Links",

                "Info",

                f"{restricted_count} restricted links detected",

                "Verify authentication, access restrictions "
                "or rate limiting manually."

            )

        if timeout_count:

            add_finding(

                "Timeout Links",

                "Medium",

                f"{timeout_count} links timed out",

                "Review server availability and retry "
                "the affected links."

            )

        if ssl_error_count:

            add_finding(

                "SSL Errors",

                "Medium",

                f"{ssl_error_count} SSL errors detected",

                "Verify SSL certificate configuration."

            )

        if dns_error_count:

            add_finding(

                "DNS Errors",

                "Medium",

                f"{dns_error_count} DNS errors detected",

                "Verify domain names and DNS records."

            )

        if client_error_count or connection_error_count:

            add_finding(

                "Connection and Client Errors",

                "Medium",

                "Some links could not be accessed",

                "Review the affected URLs manually."

            )

        if blocked_count or unknown_count:

            add_finding(

                "Unverified Links",

                "Info",

                "Some links could not be safely verified",

                "Review blocked or unknown links manually."

            )

        if total_links > MAX_LINKS:

            add_finding(

                "Scan Limit",

                "Info",

                f"Only {MAX_LINKS} of {total_links} "
                "unique links were checked",

                "Run additional authorized page-level "
                "checks for broader coverage."

            )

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

            "health_score": health_score,

            "total_links": total_links,

            "checked_links": checked_links,

            "unchecked_links": total_links - checked_links,

            "skipped_links": skipped_links,

            "scan_limit": MAX_LINKS,

            "scan_limited": total_links > MAX_LINKS,

            "total_internal_links": total_internal_links,

            "total_external_links": total_external_links,

            "internal_count": len(internal_links),

            "external_count": len(external_links),

            "working_count": working_count,

            "broken_count": broken_count,

            "redirect_count": redirect_count,

            "restricted_count": restricted_count,

            "server_error_count": server_error_count,

            "client_error_count": client_error_count,

            "timeout_count": timeout_count,

            "dns_error_count": dns_error_count,

            "ssl_error_count": ssl_error_count,

            "connection_error_count": connection_error_count,

            "blocked_count": blocked_count,

            "unknown_count": unknown_count,

            "nofollow_count": len(nofollow_links),

            "links": results,

            "broken_links": broken_links,

            "working_links": working_links,

            "redirect_links": redirect_links,

            "internal_links": internal_links,

            "external_links": external_links,

            "findings": findings,

            "total_findings": len(findings),

            "recommendations": recommendations,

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