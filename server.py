"""Local HTTPS server for the coursework."""
import os,sys,ssl,ipaddress
from datetime import datetime,UTC,timedelta
from wsgiref.simple_server import make_server,WSGIRequestHandler,WSGIServer
from socketserver import ThreadingMixIn
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
os.environ.setdefault('DJANGO_SETTINGS_MODULE','app.settings')
from django.core.wsgi import get_wsgi_application
from django.conf import settings
from django.core.management import call_command
application=get_wsgi_application()

def certificate():
    dest=settings.DATA/'localhost.pem'
    if not dest.exists():
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'localhost')])
        now=datetime.now(UTC)
        san=x509.SubjectAlternativeName([x509.DNSName('localhost'),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))])
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name)
              .public_key(key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=365))
              .add_extension(san,False).sign(key,hashes.SHA256()))
        dest.write_bytes(cert.public_bytes(serialization.Encoding.PEM)+key.private_bytes(
            serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    return dest

class Server(ThreadingMixIn,WSGIServer):
    daemon_threads=True

class Handler(WSGIRequestHandler):
    def get_environ(self):
        return dict(super().get_environ(),HTTPS='on')
    def log_message(self,*args):
        pass

if __name__=='__main__':
    call_command('migrate',interactive=False,verbosity=0)
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8443
    with make_server(os.getenv('DIARY_BIND','127.0.0.1'),port,application,Server,Handler) as server:
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certificate())
        server.socket=ctx.wrap_socket(server.socket,server_side=True)
        print(f'https://127.0.0.1:{port}/',flush=True)
        server.serve_forever()

