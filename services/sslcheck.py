import ssl
import socket
import ipaddress

from datetime import datetime, timezone
from urllib.parse import urlparse


def check_ssl(url):

    try:

        # Add HTTPS if scheme is missing
        if '://' not in url:
            url = 'https://' + url

        parsed_url = urlparse(url)
        hostname = parsed_url.hostname

        if (
            parsed_url.scheme not in ('http', 'https')
            or not hostname
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.port not in (None, 443)
        ):
            return {
                "error": "Invalid website URL"
            }

        # SSL checker uses HTTPS port
        port = 443

        # Resolve hostname
        addresses = socket.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM
        )

        # Reject private and non-public IP addresses
        for address in addresses:

            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global or ip.is_multicast:
                return {
                    "error": "Only public websites are allowed"
                }

        # Connect to the validated IP
        family, socktype, proto, _, sockaddr = addresses[0]

        context = ssl.create_default_context()

        with socket.socket(family, socktype, proto) as sock:

            sock.settimeout(10)
            sock.connect(sockaddr)

            with context.wrap_socket(
                sock,
                server_hostname=hostname
            ) as secure_socket:

                certificate = secure_socket.getpeercert()

                tls_version = secure_socket.version()

        # Certificate issue date
        issued_date = datetime.fromtimestamp(
            ssl.cert_time_to_seconds(
                certificate['notBefore']
            ),
            tz=timezone.utc
        )

        # Certificate expiry date
        expiry_date = datetime.fromtimestamp(
            ssl.cert_time_to_seconds(
                certificate['notAfter']
            ),
            tz=timezone.utc
        )

        current_date = datetime.now(timezone.utc)

        remaining_days = (
            expiry_date - current_date
        ).days

        # Certificate issuer details
        issuer = dict(
            item
            for group in certificate.get('issuer', ())
            for item in group
        )

        # Certificate subject details
        subject = dict(
            item
            for group in certificate.get('subject', ())
            for item in group
        )

        # Certificate status
        if remaining_days < 30:
            status = "Expiring Soon"
        else:
            status = "Valid"

        return {
            "domain": hostname,
            "ssl_available": True,
            "ssl_valid": True,
            "hostname_verified": True,

            "issued_to": subject.get(
                'commonName', 'N/A'
            ),

            "issued_by": issuer.get(
                'commonName', 'N/A'
            ),

            "organization": issuer.get(
                'organizationName', 'N/A'
            ),

            "country": issuer.get(
                'countryName', 'N/A'
            ),

            "issued_date": issued_date.isoformat(),

            "expiry_date": expiry_date.isoformat(),

            "remaining_days": remaining_days,

            "tls_version": tls_version,

            "serial_number": certificate.get(
                'serialNumber', 'N/A'
            ),

            "alternative_names": [
                value
                for name_type, value in
                certificate.get('subjectAltName', ())
                if name_type == 'DNS'
            ],

            "status": status
        }

    except ssl.SSLCertVerificationError as e:

        return {
            "domain": hostname,
            "ssl_available": True,
            "ssl_valid": False,
            "hostname_verified": None,
            "status": "Invalid",
            "message": e.verify_message
        }

    except ssl.SSLError:

        return {
            "error": "SSL connection failed"
        }

    except socket.gaierror:

        return {
            "error": "Domain not found"
        }

    except socket.timeout:

        return {
            "error": "Connection timed out"
        }

    except (OSError, ValueError):

        return {
            "error": "Unable to connect to website"
        }