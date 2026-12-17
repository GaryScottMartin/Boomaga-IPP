#!/usr/bin/env python3
"""BIPP TeX Live downloader regression tests; loopback only."""
import contextlib
import http.server
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading

PAYLOAD = b'BIPP downloader qualification\n'
PREFIX = ['--disable', '--proto', '=https', '--proto-redir', '=https', '--show-error']

def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, **kwargs)

@contextlib.contextmanager
def server(handler, tls=None):
    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler) as srv:
        if tls:
            srv.socket = tls.wrap_socket(srv.socket, server_side=True)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            yield srv.server_port
        finally:
            srv.shutdown()
            thread.join()

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        if self.path in self.server_redirects:
            self.send_response(302)
            self.send_header('Location', self.server_redirects[self.path])
            self.send_header('Content-Length', '0')
            self.end_headers()
        else:
            self.send_response(200)
            self.send_header('Content-Length', str(len(PAYLOAD)))
            self.end_headers()
            self.wfile.write(PAYLOAD)
    server_redirects = {}

def main():
    if len(sys.argv) != 2:
        sys.exit('Usage: test-texlive-downloader.py INSTALLER_DIRECTORY')
    root = Path(sys.argv[1]).resolve()
    configs = json.loads(run('perl', '-I', str(root / 'tlpkg'), '-MTeXLive::TLConfig', '-MJSON::PP', '-e',
        'print encode_json({individual=>$TeXLive::TLConfig::FallbackDownloaderArgs{"curl"},batch=>$TeXLive::TLConfig::BatchDownloaderArgs{"curl"}{"args"},listfmt=>$TeXLive::TLConfig::BatchDownloaderArgs{"curl"}{"listfmt"}});').stdout)
    count = failures = 0
    def check(condition, name, detail=''):
        nonlocal count, failures
        count += 1
        failures += not condition
        print(f'{"ok" if condition else "not ok"} {count} - {name}', flush=True)
        if not condition and detail:
            print('# ' + detail.replace('\n', '\n# '))
    for mode in ('individual', 'batch'):
        args = configs[mode]
        check(args[:len(PREFIX)] == PREFIX, f'{mode}: security prefix')
        check(not set(args) & {'--insecure', '-k', '--proxy-insecure'}, f'{mode}: no insecure flags')
        check(args[-1] == ('--config' if mode == 'batch' else '--output'), f'{mode}: final argument')
    if failures:
        print(f'1..{count}')
        return 1
    with tempfile.TemporaryDirectory(prefix='bipp-curl-') as tmp:
        p = Path(tmp)
        def openssl(*args):
            run('openssl', *args, cwd=p)
        for name in ('ca', 'other'):
            openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2', '-subj', f'/CN=BIPP test {name}', '-addext', 'basicConstraints=critical,CA:TRUE', '-addext', 'keyUsage=critical,keyCertSign,cRLSign', '-keyout', name+'.key', '-out', name+'.pem')
        openssl('req', '-new', '-newkey', 'rsa:2048', '-nodes', '-subj', '/CN=localhost', '-keyout', 'server.key', '-out', 'server.csr')
        (p/'extensions').write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost\n')
        openssl('x509', '-req', '-in', 'server.csr', '-CA', 'ca.pem', '-CAkey', 'ca.key', '-CAcreateserial', '-days', '2', '-extfile', 'extensions', '-out', 'server.pem')
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(p/'server.pem', p/'server.key')
        env = {k:v for k,v in os.environ.items() if k.lower() not in {'http_proxy','https_proxy','all_proxy','no_proxy','curl_ca_bundle','ssl_cert_file','ssl_cert_dir','curl_home','xdg_config_home','sslkeylogfile'}}
        env.update(HOME=tmp, CURL_HOME=tmp, XDG_CONFIG_HOME=tmp, NO_PROXY='*')
        (p/'empty-ca-dir').mkdir()
        with server(Handler) as http_port, server(Handler, tls) as https_port:
            https = f'https://localhost:{https_port}'
            http = f'http://127.0.0.1:{http_port}'
            Handler.server_redirects = {'/secure': https+'/data', '/downgrade': http+'/data'}
            cases = [('trusted HTTPS', https+'/data', 'ca', 0, False), ('untrusted certificate', https+'/data', 'other', 60, False), ('hostname mismatch', f'https://127.0.0.1:{https_port}/data', 'ca', 60, False), ('HTTPS redirect', https+'/secure', 'ca', 0, False), ('HTTP redirect', https+'/downgrade', 'ca', 1, False), ('direct HTTP', http+'/data', 'ca', 1, False), ('ignore insecure curlrc', https+'/data', 'other', 60, True)]
            for mode in ('individual','batch'):
                for label, url, ca, expected, rc in cases:
                    (p/'.curlrc').write_text('insecure\n' if rc else '')
                    out = p/'payload'
                    out.unlink(missing_ok=True)
                    args = list(configs[mode])
                    # Keep --disable first; explicit temporary CA, no system trust changes.
                    args[1:1] = ['--cacert', str(p/(ca+'.pem')), '--capath', str(p/'empty-ca-dir'), '--resolve', f'localhost:{https_port}:127.0.0.1', '--max-time', '10']
                    if mode == 'batch':
                        cfg = p/'batch.conf'
                        cfg.write_text(configs['listfmt'].replace('%u', url).replace('%f', str(out)).replace('%b', out.name))
                        args.append(str(cfg))
                    else:
                        args.extend([str(out), url])
                    result = subprocess.run(['curl', *args], env=env, capture_output=True, timeout=30)
                    good = result.returncode == expected and ((out.exists() and out.read_bytes() == PAYLOAD) if expected == 0 else (not out.exists() or out.stat().st_size == 0))
                    check(good, f'{mode}: {label}', f'expected exit {expected}, got {result.returncode}; {result.stderr.decode(errors="replace")}')
    print(f'1..{count}')
    return int(bool(failures))

if __name__ == '__main__':
    sys.exit(main())
