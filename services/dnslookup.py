import dns.resolver
import dns.exception
import re

from urllib.parse import urlparse


def check_dns(url):

    try:

        # Add scheme if missing
        if '://' not in url:
            url = 'https://' + url

        parsed_url = urlparse(url)
        domain = parsed_url.hostname

        if not domain or parsed_url.scheme not in ('http', 'https'):
            return {
                "error": "Invalid website URL"
            }

        # Convert international domain names
        domain = domain.rstrip('.').encode('idna').decode('ascii')

        # Validate public domain format
        if not re.fullmatch(
            r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}',
            domain
        ):
            return {
                "error": "Invalid domain name"
            }

        # DNS record types
        record_types = [
            'A',
            'AAAA',
            'MX',
            'CNAME',
            'NS',
            'TXT',
            'SOA',
            'CAA'
        ]

        records = []
        missing = []
        failed = []

        # Configure DNS resolver
        resolver = dns.resolver.Resolver()

        resolver.timeout = 2
        resolver.lifetime = 3

        for record_type in record_types:

            try:

                answers = resolver.resolve(
                    domain + '.',
                    record_type,
                    search=False
                )

                for answer in answers:

                    records.append({
                        "type": record_type,
                        "value": answer.to_text(),
                        "ttl": answers.rrset.ttl
                    })

            except dns.resolver.NoAnswer:

                missing.append(record_type)

            except dns.resolver.NXDOMAIN:

                return {
                    "error": "Domain does not exist"
                }

            except dns.exception.Timeout:

                failed.append({
                    "type": record_type,
                    "message": "DNS request timed out"
                })

            except dns.resolver.NoNameservers:

                failed.append({
                    "type": record_type,
                    "message": "DNS server unavailable"
                })

        found_types = set(
            record['type'] for record in records
        )

        return {
            "domain": domain,
            "total_records": len(records),
            "checked_types": len(record_types),
            "found_types": len(found_types),
            "missing_count": len(missing),
            "failed_count": len(failed),
            "records": records,
            "missing": missing,
            "failed": failed
        }

    except (ValueError, UnicodeError):

        return {
            "error": "Invalid domain name"
        }

    except dns.exception.DNSException:

        return {
            "error": "Unable to retrieve DNS records"
        }