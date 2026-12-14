import requests
import re

from datetime import datetime, timezone
from urllib.parse import urlparse
from functools import lru_cache


# Get RDAP server list from IANA
@lru_cache(maxsize=1)
def get_rdap_servers():

    response = requests.get(
        'https://data.iana.org/rdap/dns.json',
        timeout=10
    )

    response.raise_for_status()

    return response.json().get('services', [])


# Find RDAP server for domain extension
def get_rdap_server(domain):

    tld = domain.split('.')[-1]

    for extensions, servers in get_rdap_servers():

        if tld in extensions:

            for server in servers:

                if server.startswith('https://'):
                    return server.rstrip('/')

    return None


# Get domain event date
def get_event_date(events, action):

    for event in events:

        if event.get('eventAction') == action:

            return event.get('eventDate')

    return None


# Convert date string to datetime
def parse_date(value):

    if not value:
        return None

    try:

        date = datetime.fromisoformat(
            value.replace('Z', '+00:00')
        )

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date

    except ValueError:

        return None


# Get registrar name
def get_registrar(entities):

    for entity in entities:

        if 'registrar' in entity.get('roles', []):

            vcard = entity.get('vcardArray', [])

            if len(vcard) > 1:

                for field in vcard[1]:

                    if len(field) > 3 and field[0] == 'fn':

                        return field[3]

            return entity.get('handle', 'N/A')

    return 'N/A'


# Main Domain Expiry Checker
def check_domain_expiry(url):

    try:

        # Add scheme if missing
        if '://' not in url:
            url = 'https://' + url

        parsed_url = urlparse(url)

        domain = parsed_url.hostname

        if (
            not domain
            or parsed_url.scheme not in ('http', 'https')
            or parsed_url.username is not None
            or parsed_url.password is not None
        ):

            return {
                "error": "Invalid domain name"
            }

        domain = domain.rstrip('.').lower()

        # Remove www prefix
        if domain.startswith('www.'):
            domain = domain[4:]

        # Support international domain names
        domain = domain.encode('idna').decode('ascii')

        # Validate domain
        if not re.fullmatch(
            r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}',
            domain
        ):

            return {
                "error": "Invalid domain name"
            }

        # Find RDAP server
        rdap_server = get_rdap_server(domain)

        if not rdap_server:

            return {
                "error": "RDAP is not available for this domain extension"
            }

        # Call RDAP API
        response = requests.get(
            f'{rdap_server}/domain/{domain}',
            headers={
                'Accept': 'application/rdap+json'
            },
            timeout=15,
            allow_redirects=False
        )

        if response.status_code == 404:

            return {
                "error": "Domain registration record not found"
            }

        if response.status_code == 429:

            return {
                "error": "RDAP server rate limit exceeded. Try again later."
            }

        if response.status_code != 200:

            return {
                "error": "Unable to retrieve domain information"
            }

        data = response.json()

        events = data.get('events', [])

        # Domain dates
        registration_date = parse_date(
            get_event_date(events, 'registration')
        )

        expiry_date = parse_date(
            get_event_date(events, 'expiration')
        )

        updated_date = parse_date(
            get_event_date(events, 'last changed')
        )

        current_date = datetime.now(timezone.utc)

        remaining_days = None
        domain_age_days = None

        expiry_status = 'Unknown'

        # Calculate remaining days
        if expiry_date:

            remaining_days = (
                expiry_date - current_date
            ).days

            if expiry_date <= current_date:

                expiry_status = 'Expired'

            elif remaining_days < 30:

                expiry_status = 'Expiring Soon'

            else:

                expiry_status = 'Active'

        # Calculate domain age
        if registration_date:

            domain_age_days = (
                current_date - registration_date
            ).days

        # Get nameservers
        nameservers = [

            ns.get('ldhName')

            for ns in data.get('nameservers', [])

            if ns.get('ldhName')

        ]

        # Get DNSSEC information
        dnssec = data.get(
            'secureDNS', {}
        ).get('delegationSigned')

        return {

            "domain": data.get('ldhName', domain).lower(),

            "registrar": get_registrar(
                data.get('entities', [])
            ),

            "registration_date":
                registration_date.isoformat()
                if registration_date else None,

            "expiry_date":
                expiry_date.isoformat()
                if expiry_date else None,

            "updated_date":
                updated_date.isoformat()
                if updated_date else None,

            "remaining_days": remaining_days,

            "domain_age_days": domain_age_days,

            "domain_status": data.get('status', []),

            "nameservers": nameservers,

            "dnssec": dnssec,

            "expiry_status": expiry_status,

            "rdap_server": rdap_server

        }

    except requests.exceptions.Timeout:

        return {
            "error": "RDAP request timed out"
        }

    except requests.exceptions.RequestException:

        return {
            "error": "Unable to connect to RDAP server"
        }

    except (ValueError, UnicodeError):

        return {
            "error": "Invalid domain or RDAP response"
        }