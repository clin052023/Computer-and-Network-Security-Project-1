'''
 ---------------------------
|         certs.py          |
|           ---             |
|   Certificate Generation  |
 ---------------------------

Helper file to generate self-signed SSL certificates for HTTPS connection.
Using RSA + SHA256 for certificate generation and signatures.
'''

import datetime, os, ipaddress, socket
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import hashes, serialization


# Gets the host machine's LAN IP address for the certificate's SAN (Subject Alternative Name) field.
def get_LAN_IP():

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    try:
        # Connect to an external server to determine the LAN IP address.
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    
    except Exception:
        return "127.0.0.1"  # Fallback to localhost if unable to determine LAN IP.
    
    finally:
        s.close()


def is_cert_valid_and_not_expired(cert_path, lan_ip):

    try:

        with open(cert_path, "rb") as f:
            cert = x509.load_pem_x509_certificate(f.read())

        # Retrieves the SAN extension from the certificate.
        # Finds and returns IP address from SAN extension of the certificate.
        # Checks if the certificate expiration timestamp is still in the future.

        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        ip = san.get_values_for_type(x509.IPAddress)
        not_expired = cert.not_valid_after_utc > datetime.datetime.now(datetime.timezone.utc)

        return ipaddress.ip_address(lan_ip) in ip and not_expired
    
    except (OSError, ValueError, x509.ExtensionNotFound):
        return False  # If there's an error reading the certificate, treat it as expired.


# Function to generate a self-signed SSL certificate and private key.
# Stores the results in cert.pem and key.pem files in the project root directory.
def make_certificate():

    cert_path = "cert.pem"
    key_path = "key.pem"
    lan_ip = get_LAN_IP()

    # If these exist already and the certificate is still valid, then just return the existing files.
    if os.path.exists(key_path) and is_cert_valid_and_not_expired(cert_path, lan_ip):
        return cert_path, key_path

    print(f"Generating new certificate for {lan_ip}... clients will need the new cert.pem.")

    # Private key
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    # Certificate details
    subject = issuer = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])

    # Present time in UTC
    now = datetime.datetime.now(datetime.timezone.utc)

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=365))    # Gives a solid year for a certificate to be valid.

        # Add Subject Alternative Name (SAN) extension so that HTTPS works with localhost and LAN IP address.
        .add_extension(x509.SubjectAlternativeName([
            x509.DNSName("localhost"),
            x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
            x509.IPAddress(ipaddress.ip_address(lan_ip))
        ]), critical=False)

        .sign(key, hashes.SHA256())
    )

    with open(key_path, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()
        ))

    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    
    return cert_path, key_path
