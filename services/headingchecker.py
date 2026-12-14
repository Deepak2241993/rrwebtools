import time
import socket
import urllib3

from collections import Counter

from bs4 import BeautifulSoup

from urllib.parse import urlparse

from services.metatag import fetch_html


HEADING_TAGS = [
    'h1', 'h2', 'h3',
    'h4', 'h5', 'h6'
]


# Main Heading Checker
def check_headings(url):

    start_time = time.monotonic()

    try:

        # Validate input
        if not isinstance(url, str) or not url.strip():

            return {
                "error": "Please enter a website URL"
            }

        url = url.strip()

        if len(url) > 2048:

            return {
                "error": "Website URL is too long"
            }

        # Add HTTPS if missing
        if '://' not in url:

            url = 'https://' + url

        # Remove URL fragment
        url = urlparse(url)._replace(
            fragment=''
        ).geturl()

        # Fetch website HTML
        website = fetch_html(url)

        soup = BeautifulSoup(
            website["html"],
            'html.parser'
        )

        # Find all headings in document order
        heading_elements = soup.find_all(
            HEADING_TAGS
        )

        headings = []

        findings = []

        hierarchy_issues = []

        empty_headings = []

        duplicate_headings = []

        heading_counts = {
            tag: 0 for tag in HEADING_TAGS
        }

        heading_groups = {
            tag: [] for tag in HEADING_TAGS
        }

        previous_level = None

        # Common finding function
        def add_finding(
            category,
            severity,
            message,
            evidence,
            recommendation
        ):

            findings.append({

                "category": category,

                "severity": severity,

                "message": message,

                "evidence": evidence,

                "recommendation": recommendation

            })

        # Analyze every heading
        for index, element in enumerate(
            heading_elements, start=1
        ):

            tag = element.name.lower()

            level = int(tag[1])

            text = ' '.join(
                element.get_text(
                    ' ',
                    strip=True
                ).split()
            )

            heading_counts[tag] += 1

            heading = {

                "position": index,

                "tag": tag.upper(),

                "level": level,

                "text": text,

                "length": len(text),

                "word_count": len(text.split()),

                "id": element.get('id'),

                "status": "Valid" if text else "Empty",

                "hierarchy_status": "Valid"

            }

            # Empty heading check
            if not text:

                empty_headings.append({

                    "position": index,

                    "tag": tag.upper()

                })

            # Check first heading
            if previous_level is None and level != 1:

                heading["hierarchy_status"] = (
                    "Review Required"
                )

                hierarchy_issues.append({

                    "position": index,

                    "previous_tag": None,

                    "current_tag": tag.upper(),

                    "text": text,

                    "message":
                        "First heading is not H1"

                })

            # Detect skipped heading levels
            elif (
                previous_level is not None
                and level > previous_level + 1
            ):

                heading["hierarchy_status"] = (
                    "Level Skipped"
                )

                hierarchy_issues.append({

                    "position": index,

                    "previous_tag":
                        f"H{previous_level}",

                    "current_tag": tag.upper(),

                    "text": text,

                    "message":
                        f"Heading level skipped from "
                        f"H{previous_level} to {tag.upper()}"

                })

            previous_level = level

            headings.append(heading)

            heading_groups[tag].append(heading)

        # Total headings
        total_headings = len(headings)

        # Valid H1 headings
        valid_h1 = [

            heading

            for heading in heading_groups['h1']

            if heading["text"]

        ]

        # Missing H1 check
        if heading_counts['h1'] == 0:

            add_finding(

                "H1 Heading",

                "High",

                "H1 heading is missing",

                "No H1 element found",

                "Add a descriptive main H1 heading."

            )

        # Empty H1 check
        elif not valid_h1:

            add_finding(

                "H1 Heading",

                "High",

                "Non-empty H1 heading is missing",

                "All detected H1 headings are empty",

                "Add meaningful text to the main H1."

            )

        # Multiple H1 check
        if heading_counts['h1'] > 1:

            add_finding(

                "H1 Heading",

                "Info",

                "Multiple H1 headings detected",

                f"{heading_counts['h1']} H1 headings found",

                "Review the page structure and ensure "
                "the main topic is clearly identified."

            )

        # Empty headings finding
        if empty_headings:

            add_finding(

                "Empty Headings",

                "Medium",

                f"{len(empty_headings)} empty headings found",

                empty_headings,

                "Remove empty headings or add "
                "meaningful heading text."

            )

        # Hierarchy findings
        if hierarchy_issues:

            add_finding(

                "Heading Hierarchy",

                "Medium",

                f"{len(hierarchy_issues)} hierarchy issues found",

                hierarchy_issues,

                "Use a logical heading hierarchy and "
                "avoid unnecessarily skipping levels."

            )

        # Detect duplicate heading text
        heading_texts = [

            heading["text"].casefold()

            for heading in headings

            if heading["text"]

        ]

        text_counts = Counter(heading_texts)

        for text, count in text_counts.items():

            if count > 1:

                matched_headings = [

                    heading

                    for heading in headings

                    if heading["text"].casefold() == text

                ]

                duplicate_headings.append({

                    "text": matched_headings[0]["text"],

                    "count": count,

                    "tags": [

                        heading["tag"]

                        for heading in matched_headings

                    ],

                    "positions": [

                        heading["position"]

                        for heading in matched_headings

                    ]

                })

        if duplicate_headings:

            add_finding(

                "Duplicate Headings",

                "Low",

                f"{len(duplicate_headings)} repeated "
                "heading texts detected",

                duplicate_headings,

                "Review repeated headings and make "
                "them descriptive where appropriate."

            )

        # Long heading check
        long_headings = [

            heading

            for heading in headings

            if heading["length"] > 100

        ]

        if long_headings:

            add_finding(

                "Heading Length",

                "Info",

                f"{len(long_headings)} long headings detected",

                long_headings,

                "Consider shorter headings where "
                "this improves readability."

            )

        # Custom score weights
        weights = {

            "High": 20,

            "Medium": 8,

            "Low": 3,

            "Info": 0

        }

        deduction = sum(

            weights[finding["severity"]]

            for finding in findings

        )

        heading_score = max(
            0,
            100 - deduction
        )

        # Overall status
        if heading_score >= 90:

            status = "Good"

        elif heading_score >= 70:

            status = "Needs Improvement"

        else:

            status = "Poor"

        # Severity summary
        summary = {

            "high": 0,

            "medium": 0,

            "low": 0,

            "info": 0

        }

        for finding in findings:

            severity = finding["severity"].lower()

            summary[severity] += 1

        # Unique recommendations
        recommendations = list(

            dict.fromkeys(

                finding["recommendation"]

                for finding in findings

            )

        )

        # Final response
        return {

            "url": url,

            "final_url": website["final_url"],

            "status_code": website["status_code"],

            "heading_score": heading_score,

            "status": status,

            "total_headings": total_headings,

            "heading_counts": heading_counts,

            "heading_groups": heading_groups,

            "h1_exists": heading_counts['h1'] > 0,

            "valid_h1_exists": bool(valid_h1),

            "multiple_h1": heading_counts['h1'] > 1,

            "empty_heading_count": len(empty_headings),

            "duplicate_heading_count":
                len(duplicate_headings),

            "hierarchy_issue_count":
                len(hierarchy_issues),

            "long_heading_count": len(long_headings),

            "headings": headings,

            "empty_headings": empty_headings,

            "duplicate_headings": duplicate_headings,

            "hierarchy_issues": hierarchy_issues,

            "long_headings": long_headings,

            "total_findings": len(findings),

            "summary": summary,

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