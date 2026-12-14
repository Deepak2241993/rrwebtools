import time

from datetime import datetime, timezone
from urllib.parse import urlparse

from services.securitycheck import check_headers
from services.sslcheck import check_ssl
from services.dnslookup import check_dns
from services.domainexpiry import check_domain_expiry
from services.httpsredirect import (
    check_https_redirect,
    validate_url
)
from services.cookiesecurity import check_cookie_security
from services.wordpresssecurity import check_wordpress_security


RISK_WEIGHTS = {
    "Critical": 25,
    "High": 15,
    "Medium": 8,
    "Low": 3,
    "Info": 0
}


# Execute individual service
def run_service(function, url):

    start_time = time.monotonic()

    try:

        result = function(url)

        if not isinstance(result, dict):

            return {
                "status": False,
                "error": "Invalid service response"
            }

        if "error" in result:

            return {
                "status": False,
                "error": result["error"]
            }

        return {
            "status": True,
            "data": result,
            "response_time_ms": round(
                (time.monotonic() - start_time) * 1000,
                2
            )
        }

    except Exception:

        return {
            "status": False,
            "error": "Service execution failed"
        }


# Add consolidated security finding
def add_finding(
    findings,
    finding_id,
    category,
    title,
    severity,
    evidence,
    recommendation
):

    # Prevent duplicate findings
    for finding in findings:

        if finding["id"] == finding_id:

            return

    findings.append({

        "id": finding_id,

        "category": category,

        "title": title,

        "severity": severity,

        "evidence": evidence,

        "recommendation": recommendation

    })


# Analyze security headers
def analyze_headers(result, findings):

    if not result["status"]:

        return

    data = result["data"]

    header_rules = {

        "strict-transport-security": (
            "Medium",
            "Configure HTTP Strict Transport Security."
        ),

        "content-security-policy": (
            "Medium",
            "Configure a suitable Content Security Policy."
        ),

        "x-frame-options": (
            "Low",
            "Review X-Frame-Options or CSP frame-ancestors."
        ),

        "x-content-type-options": (
            "Low",
            "Configure X-Content-Type-Options: nosniff."
        ),

        "referrer-policy": (
            "Low",
            "Configure an appropriate Referrer-Policy."
        ),

        "permissions-policy": (
            "Low",
            "Restrict unnecessary browser permissions."
        )

    }

    for header in data.get("missing", []):

        if isinstance(header, dict):

            header = header.get("name", "")

        if not isinstance(header, str):

            continue

        key = header.lower()

        if key not in header_rules:

            continue

        severity, recommendation = header_rules[key]

        add_finding(

            findings,

            f"header-{key}",

            "Security Headers",

            f"{header} header is missing",

            severity,

            f"{header} was not present in the HTTP response.",

            recommendation

        )


# Analyze SSL certificate
def analyze_ssl(result, findings):

    if not result["status"]:

        error = str(result.get("error", ""))

        if "certificate verification failed" in error.lower():

            add_finding(

                findings,

                "ssl-invalid",

                "SSL Certificate",

                "SSL certificate verification failed",

                "High",

                error,

                "Install or renew a trusted SSL certificate."

            )

        return

    data = result["data"]

    # Support common SSL response field names
    remaining_days = data.get("remaining_days")

    if remaining_days is None:

        remaining_days = data.get("days_remaining")

    if isinstance(remaining_days, (int, float)):

        if remaining_days < 0:

            add_finding(

                findings,

                "ssl-expired",

                "SSL Certificate",

                "SSL certificate has expired",

                "High",

                f"Remaining days: {remaining_days}",

                "Renew the SSL certificate immediately."

            )

        elif remaining_days <= 30:

            add_finding(

                findings,

                "ssl-expiring",

                "SSL Certificate",

                "SSL certificate is expiring soon",

                "Medium",

                f"Remaining days: {remaining_days}",

                "Renew the certificate before its expiry date."

            )


# Analyze DNS records
def analyze_dns(result, findings):

    if not result["status"]:

        return

    data = result["data"]

    records = data.get("records", [])

    add_finding(

        findings,

        "dns-information",

        "DNS",

        "DNS lookup completed",

        "Info",

        {
            "records": records
        },

        "Periodically review DNS records and remove obsolete entries."

    )


# Analyze domain expiry
def analyze_domain(result, findings):

    if not result["status"]:

        return

    data = result["data"]

    status = str(

        data.get(
            "expiry_status",
            data.get("status", "")
        )

    ).lower()

    if status == "expired":

        add_finding(

            findings,

            "domain-expired",

            "Domain",

            "Domain registration has expired",

            "High",

            data.get("expiry_date", status),

            "Contact the domain registrar and renew the domain."

        )

    elif status == "expiring soon":

        add_finding(

            findings,

            "domain-expiring",

            "Domain",

            "Domain registration is expiring soon",

            "Medium",

            data.get("expiry_date", status),

            "Renew the domain and enable automatic renewal."

        )


# Analyze HTTPS redirect
def analyze_redirect(result, findings):

    if not result["status"]:

        return

    data = result["data"]

    if data.get("https_downgrade"):

        add_finding(

            findings,

            "https-downgrade",

            "HTTPS Redirect",

            "HTTPS to HTTP downgrade detected",

            "High",

            data.get("redirect_chain", []),

            "Remove insecure redirects and enforce HTTPS."

        )

    if data.get("redirect_loop"):

        add_finding(

            findings,

            "redirect-loop",

            "HTTPS Redirect",

            "Redirect loop detected",

            "Medium",

            data.get("redirect_chain", []),

            "Review web server and application redirect rules."

        )

    if (
        data.get("completed") is True
        and data.get("https_redirect") is False
    ):

        add_finding(

            findings,

            "https-not-enforced",

            "HTTPS Redirect",

            "HTTP to HTTPS redirect is not enabled",

            "Medium",

            {
                "original_url": data.get("original_url"),
                "final_url": data.get("final_url"),
                "redirect_chain": data.get("redirect_chain")
            },

            "Configure HTTP requests to redirect to HTTPS."

        )


# Analyze cookie security
def analyze_cookies(result, findings):

    if not result["status"]:

        return

    cookies = result["data"].get("cookies", [])

    for cookie in cookies:

        name = cookie.get("name", "Unknown")

        source_url = cookie.get("source_url", "")

        evidence = {

            "cookie_name": name,

            "source_url": source_url,

            "secure": cookie.get("secure"),

            "http_only": cookie.get("http_only"),

            "same_site": cookie.get("same_site")

        }

        cookie_id = f"{source_url}-{name}"

        if cookie.get("secure") is False:

            add_finding(

                findings,

                f"cookie-secure-{cookie_id}",

                "Cookie Security",

                f"{name}: Secure attribute missing",

                "Medium",

                evidence,

                "Enable Secure for cookies that require HTTPS."

            )

        if cookie.get("http_only") is False:

            add_finding(

                findings,

                f"cookie-httponly-{cookie_id}",

                "Cookie Security",

                f"{name}: HttpOnly attribute missing",

                "Low",

                evidence,

                "Enable HttpOnly for session and sensitive cookies "
                "that do not require JavaScript access."

            )

        same_site = str(
            cookie.get("same_site", "Not Set")
        ).lower()

        if same_site not in ("strict", "lax", "none"):

            add_finding(

                findings,

                f"cookie-samesite-{cookie_id}",

                "Cookie Security",

                f"{name}: SameSite configuration needs review",

                "Low",

                evidence,

                "Configure an appropriate SameSite policy."

            )

        if (
            same_site == "none"
            and cookie.get("secure") is False
        ):

            add_finding(

                findings,

                f"cookie-none-{cookie_id}",

                "Cookie Security",

                f"{name}: SameSite=None without Secure",

                "Medium",

                evidence,

                "SameSite=None cookies must also use Secure."

            )


# Analyze WordPress security
def analyze_wordpress(result, findings):

    if not result["status"]:

        return

    data = result["data"]

    if not data.get("wordpress_detected"):

        return

    version = data.get("wordpress_version")

    if version:

        add_finding(

            findings,

            "wordpress-version",

            "WordPress",

            "WordPress version publicly disclosed",

            "Low",

            {
                "version": version,
                "generator": data.get("generator")
            },

            "Keep WordPress updated and review unnecessary "
            "version disclosure."

        )

    endpoints = data.get("endpoints", {})

    xmlrpc = endpoints.get("xmlrpc", {})

    if xmlrpc.get("detected"):

        add_finding(

            findings,

            "wordpress-xmlrpc",

            "WordPress",

            "XML-RPC endpoint is accessible",

            "Info",

            xmlrpc,

            "Restrict XML-RPC if it is not required."

        )

    rest_api = endpoints.get("rest_api", {})

    if rest_api.get("detected"):

        add_finding(

            findings,

            "wordpress-rest-api",

            "WordPress",

            "WordPress REST API is accessible",

            "Info",

            rest_api,

            "Review REST API permissions and authentication."

        )

    readme = endpoints.get("readme", {})

    if readme.get("detected"):

        add_finding(

            findings,

            "wordpress-readme",

            "WordPress",

            "WordPress readme file is publicly accessible",

            "Low",

            readme,

            "Restrict unnecessary public readme files."

        )

    directory = endpoints.get("directory_listing", {})

    if directory.get("detected"):

        add_finding(

            findings,

            "wordpress-directory-listing",

            "WordPress",

            "Uploads directory listing detected",

            "Medium",

            directory,

            "Disable directory listing on the web server."

        )


# Remove sensitive cookie values from consolidated report
def sanitize_results(services):

    cookie_service = services.get("cookie_security", {})

    if cookie_service.get("status"):

        cookies = cookie_service["data"].get("cookies", [])

        for cookie in cookies:

            cookie.pop("value", None)

    return services


# Main Website Security Audit
def check_website_security_audit(url):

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

        if "://" not in url:

            url = "https://" + url

        url = urlparse(url)._replace(
            fragment=""
        ).geturl()

        # Validate public website
        validate_url(url)

        findings = []

        service_functions = {

            "security_headers": check_headers,

            "ssl_certificate": check_ssl,

            "dns_lookup": check_dns,

            "domain_expiry": check_domain_expiry,

            "https_redirect": check_https_redirect,

            "cookie_security": check_cookie_security,

            "wordpress_security": check_wordpress_security

        }

        services = {}

        # Execute all existing services
        for name, function in service_functions.items():

            services[name] = run_service(
                function,
                url
            )

        # Remove raw cookie values
        services = sanitize_results(services)

        # Generate consolidated findings
        analyze_headers(
            services["security_headers"],
            findings
        )

        analyze_ssl(
            services["ssl_certificate"],
            findings
        )

        analyze_dns(
            services["dns_lookup"],
            findings
        )

        analyze_domain(
            services["domain_expiry"],
            findings
        )

        analyze_redirect(
            services["https_redirect"],
            findings
        )

        analyze_cookies(
            services["cookie_security"],
            findings
        )

        analyze_wordpress(
            services["wordpress_security"],
            findings
        )

        # Count findings by severity
        summary = {

            "critical": 0,

            "high": 0,

            "medium": 0,

            "low": 0,

            "info": 0

        }

        for finding in findings:

            severity = finding["severity"].lower()

            summary[severity] += 1

        # Sort findings by severity
        findings.sort(

            key=lambda finding: RISK_WEIGHTS[
                finding["severity"]
            ],

            reverse=True

        )

        # Calculate score deduction
        deduction = sum(

            RISK_WEIGHTS[finding["severity"]]

            for finding in findings

        )

        successful_services = sum(

            1 for service in services.values()

            if service["status"]

        )

        failed_services = (
            len(services) - successful_services
        )

        incomplete_services = [

            name

            for name, service in services.items()

            if service["status"]
            and service["data"].get("completed") is False

        ]

        audit_complete = (
            failed_services == 0
            and not incomplete_services
        )

        # Do not assign a full score to an incomplete audit
        security_score = (

            max(0, 100 - deduction)

            if audit_complete

            else None

        )

        # Determine highest observed risk
        if summary["critical"] > 0:

            risk_level = "Critical"

        elif summary["high"] > 0:

            risk_level = "High"

        elif summary["medium"] > 0:

            risk_level = "Medium"

        elif summary["low"] > 0:

            risk_level = "Low"

        elif not audit_complete:

            risk_level = "Unknown"

        else:

            risk_level = "No Findings"

        # Generate unique recommendations
        recommendations = list(

            dict.fromkeys(

                finding["recommendation"]

                for finding in findings

            )

        )

        # Record unavailable checks
        unavailable_services = [

            {
                "service": name,
                "error": service.get("error")
            }

            for name, service in services.items()

            if not service["status"]

        ]

        # Overall audit status
        if not audit_complete:

            status = "Partial Audit Completed"

        elif deduction > 0:

            status = "Security Improvements Recommended"

        else:

            status = "No Issues Found in Basic Checks"

        return {

            "url": url,

            "hostname": urlparse(url).hostname,

            "audit_date": datetime.now(
                timezone.utc
            ).isoformat(),

            "security_score": security_score,

            "risk_level": risk_level,

            "total_services": len(services),

            "successful_services": successful_services,

            "failed_services": failed_services,

            "incomplete_services": incomplete_services,

            "audit_complete": audit_complete,

            "total_findings": len(findings),

            "summary": summary,

            "findings": findings,

            "recommendations": recommendations,

            "unavailable_services": unavailable_services,

            "services": services,

            "response_time_ms": round(
                (time.monotonic() - start_time) * 1000,
                2
            ),

            "status": status

        }

    except ValueError as e:

        return {
            "error": str(e)
        }

    except OSError:

        return {
            "error": "Unable to resolve website"
        }