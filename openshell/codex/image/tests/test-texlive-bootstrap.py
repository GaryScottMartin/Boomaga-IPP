#!/usr/bin/env python3
"""RI-I07b: signed HTTPS regression of the seven-patch bootstrap.
The historical BS-Q03 through BS-Q08 cases are adapted for the expanded
source baseline. Only the fixture keyring pin is substituted in the script.
BI-Q02 through BI-Q07 add independent patch, source and invocation checks.
Explicit fault-injection wrappers operate exclusively in private test trees.
No production files are changed. Run from any directory.
"""
import argparse
import hashlib
import io
import json
import tarfile
import sys
import http.server
import os
from pathlib import Path
import re
import shutil
import ssl
import signal
import subprocess
import tempfile
import threading
import time

PIN = '2934667d7200f98d9fc5cd9555df639298ef86207b5225e2e842c90edc00e877'
ARCHIVE = 'install-tl-unx.tar.gz'
PATCHES = (
    ('texlive-enforce-installation-security.patch', 'ec184e66189474e17c506b94658dd61fd428765dcaf0c59617bb012e0c6c1b2f'),
    ('texlive-enforce-repository-release.patch', '698335346d31c70d61f1985bda69a90d789a17ef6d01e5649345c7dbcf1164ed'),
    ('texlive-enforce-package-checksums.patch', 'aa1a7d170db88b8dd63a062e228d469a4f180531bbef7e0869b994fc69de7252'),
    ('texlive-enforce-package-preflight.patch', '975d102b2f9978ac794d643701768de589c326db9ae81a2274f67f5c467431ec'),
    ('texlive-enforce-installation-gate.patch', '7185d77716e28e0e67059003918703552884099f1d15afc5bece0eb0a230c8fd'),
    ('texlive-enforce-installation-completion.patch', 'a2f318c82b6d2868e6c5f84339e73b4b088ecc7a76fffd54c723777c4095dcc7'),
    ('texlive-enforce-repository-policy.patch', 'e0a0a984dc796aa38459553bdc592394456a3c1187f92310904db4a843dbd32d'),
)
PRISTINE = {
    'install-tl': 'ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0',
    'tlpkg/TeXLive/TLCrypto.pm': '70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c',
    'tlpkg/TeXLive/TLConfig.pm': '78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b',
    'tlpkg/TeXLive/TLPDB.pm': '15f7327177356ee9c89e9f1969d6e5ad71dacf6c2f24602b5f95d8f578e9c1fd',
    'tlpkg/TeXLive/TLUtils.pm': 'd91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1',
}
FULL_PRISTINE = {
    'LICENSE.CTAN': ('380d83c62ec2ae91617b42739699676f23446039f2f88fa092da47e0c49f1eae', 0),
    'LICENSE.TL': ('8147ff504e6d7d89a7c42d5c3dfbaa8705ad17f72c82a5c1bce5f4f0ee8b2fb7', 0),
    'install-tl': ('ef45eadc5938c17c9eb22793a10019fe5c9f83d02e7bdd41eaf1a41b4b1509f0', 1),
    'release-texlive.txt': ('050b3b4866a2e72b927cd7d749998a378956032e899687467e2e7a522455444f', 0),
    'texmf-dist/scripts/texlive/mktexlsr': ('69ad33f540131258c479e2045ba875ca1bdf0f83932c6c5c3d0d99b262966ef3', 1),
    'texmf-dist/scripts/texlive/tl-errmess.ps1': ('1a0fdc2d943e070d8bef825f86e550c4417cd208da1bd86edb28e09d205a069a', 0),
    'texmf-dist/scripts/texlive/tlmgr.pl': ('c697bf9f001dd71d30133a2495bb97fcb7b09bfb0cf842d74669c004bdffa727', 1),
    'texmf-dist/scripts/texlive/tlmgrgui.pl': ('318c715466338b2cb3b1f97db5e7a50c783db030846c4f938e4da31940aceb43', 1),
    'texmf-dist/scripts/texlive/uninstall-windows.pl': ('320956b906aad43c3c01239481f2e372bfcf2fa8d3b50ab98b809104b3a05d0f', 1),
    'texmf-dist/scripts/texlive/uninstq.ps1': ('5c4a041679b5371c0419aa783f03f3e391b3c20177cb83abc044fd388719b66c', 0),
    'texmf-dist/web2c/fmtutil-hdr.cnf': ('06e496be117e8e7ce6a3b5d06ec6b59428122f8081fde94bdd79bff8974ae115', 0),
    'texmf-dist/web2c/updmap-hdr.cfg': ('cf0b8ed0b1659831eb8855645797af7434fb667449b569b6faa2b17b5b75db91', 0),
    'tlpkg/TeXLive/TLConfFile.pm': ('33af2b63741c654d815f256a73c24f5cd5d55c052c3852fb55c6e6eb123110f7', 0),
    'tlpkg/TeXLive/TLConfig.pm': ('78caa835d011939532a4a5faa6b185029b92d49ddb83a154a11ee241baf6144b', 0),
    'tlpkg/TeXLive/TLCrypto.pm': ('70e66670a9235d4636dca71bf7ed4c764fef866589bed79dbae7972961c21f2c', 0),
    'tlpkg/TeXLive/TLDownload.pm': ('f1db74b8bd6f2dceb8d2223a682bea02414ef7f806f337f4c92a69dc35efa530', 0),
    'tlpkg/TeXLive/TLPDB.pm': ('15f7327177356ee9c89e9f1969d6e5ad71dacf6c2f24602b5f95d8f578e9c1fd', 0),
    'tlpkg/TeXLive/TLPOBJ.pm': ('98848ce976be357eea09b6f5c4921de713e7da11b65de24ee7a76fa7e3955ade', 0),
    'tlpkg/TeXLive/TLPSRC.pm': ('f38c04fe7e58db79e903e5189132b085b21053ac47c60c47645652338d8a58f3', 0),
    'tlpkg/TeXLive/TLPaper.pm': ('93c0852780d1ccc5aa32efec993170a3efdda396a9934d15f82b04708e5009e5', 0),
    'tlpkg/TeXLive/TLTREE.pm': ('3f11218452489790f0a4be5362ef7b45460277e18844ceb5ce58d421e2803383', 0),
    'tlpkg/TeXLive/TLUtils.pm': ('d91c53bec1bafc5d76ab2bfa3f4799a29037ee0b900df618d2d075ceacd7bae1', 0),
    'tlpkg/TeXLive/TLWinGoo.pm': ('e4055cc603927f4691d11765f3be3a56e7c77487aa33c7f8c96a62d26a1b5f2a', 0),
    'tlpkg/TeXLive/TeXCatalogue.pm': ('94190c0fd81b87c0fc0d314135c2c02f1aaf8f2be0088dcb7a3c6130e548dc19', 0),
    'tlpkg/TeXLive/trans.pl': ('4859d83402c072d597194b5749a6d9f83753977f57b9069f1dd94fe28a9a5612', 0),
    'tlpkg/gpg/pubring.gpg': ('31ddebabbe5df20fa989b153f7cee3b0a6b003878836b6640b2dcfad96443f62', 0),
    'tlpkg/gpg/random_seed': ('441e87f0f82078f7f5f2921f8ddb301e30c2e0b7214b8258bfd987b29369056b', 0),
    'tlpkg/gpg/secring.gpg': ('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 0),
    'tlpkg/gpg/tl-key-extension.txt': ('1c1d5e3ac3f63246d78c9c3c1be27d3dd1b72f5f1a262bb6c6081a69be2870be', 0),
    'tlpkg/gpg/trustdb.gpg': ('0186d216b46647ee77b8c835d9cfcf9489662f98b5ee5e51ddf521c866ee8748', 0),
    'tlpkg/installer/COPYING.MinGW-runtime.txt': ('e4c894a028db28c6ccfde8216d63344e97a5276d85233131f828d1595e04df37', 0),
    'tlpkg/installer/config.guess': ('ac18bbd7dc3769e1646af49ebba331a391829f4a73579b735dc8d439bd1c7f07', 1),
    'tlpkg/installer/ctan-mirrors.pl': ('36bfb36a6c4ae416d7fa236398699edce9949b9076a51eec885f8124eec0d54a', 0),
    'tlpkg/installer/curl/curl-ca-bundle.crt': ('e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12', 0),
    'tlpkg/installer/curl/curl.exe': ('a88e83c3544557bf4b5e520f0e52e7a87a735b90fd849964b90a0e3cc66a357c', 1),
    'tlpkg/installer/install-menu-extl.pl': ('726b7dfe60f9943fabd3258305392378eb5d0876b02b2010a40b4ffabdb67d26', 0),
    'tlpkg/installer/install-menu-text.pl': ('7100874710bd934bde6d946d319cc55ff70ae8b629096bc84ff92f0ccf8d76c6', 0),
    'tlpkg/installer/install-tl-gui.tcl': ('4419eec5c7c6127192655da1c4f0f056a1cc06e3935b4e98741aeee1ecca8e37', 1),
    'tlpkg/installer/installer-options.txt': ('0e4f8760841215d31d5b95a82728e8782ca83b9d7440ede944f5966ec4293364', 0),
    'tlpkg/installer/texlion.gif': ('e9bab86d2258fca2708100887e21b6dd7b7deb5db88f03a2ebabc579400d7ed7', 0),
    'tlpkg/installer/tl-cmd.bat': ('fac9d14c0cf11c015dda7166744ebe779ab4d7efb38716283949cf153f2604eb', 1),
    'tlpkg/installer/tl-tray-menu.ini': ('4afe8a9b50793ec84301a06ccd3007c53718740c0d81409e2924ae36745502f2', 0),
    'tlpkg/installer/wget/wget.amd64-freebsd': ('234686fe55bc664e5e6ed2bd5409ecf0bf35c305a0c9a0025e017ede2028a5c5', 1),
    'tlpkg/installer/wget/wget.amd64-netbsd': ('ebc8dce331fd64bc671d81324f9cea1dd9707f0ccc81ee3efead1ec31d227e66', 1),
    'tlpkg/installer/wget/wget.i386-freebsd': ('d0b510d888301c8c19f499b9117d0a9febc9ea571f6b908a7a48ea2cc2a25d5f', 1),
    'tlpkg/installer/wget/wget.i386-netbsd': ('ee7e7d38504123bad4ecdf101c4ef6ee881c87b03af156b2a68492cabd31c6e8', 1),
    'tlpkg/installer/wget/wget.x86_64-darwinlegacy': ('d16bf771311e9c366894ddf8942bc4c94cb86fe84f0ec868044e014d53b4cb79', 1),
    'tlpkg/installer/wget/wget.x86_64-linuxmusl': ('bad1dd173eb669b64a96aee070d6778f919f7d105a4d62b29aebe4c2701ead46', 1),
    'tlpkg/installer/wtestopenfiles.exe': ('ebd7ec70c9251c2fd1a75aef44dba0763fb7404cf2d8ff3f913e0985f6bca40f', 1),
    'tlpkg/installer/xz/xz.aarch64-linux': ('64eee2589a2e58870ab4df0da36ec0a929bdd486005d2e211d144a5c9ec165ab', 1),
    'tlpkg/installer/xz/xz.amd64-freebsd': ('b644da77b6036fd2a2359ceebd2feb83a7c5d792ef0740329fd378c0790f3c56', 1),
    'tlpkg/installer/xz/xz.amd64-netbsd': ('77447b1fd6e1d162c640c8b0abc65d2e6398fadef5757d1ac2e79310a65555e5', 1),
    'tlpkg/installer/xz/xz.armhf-linux': ('fca231127b293561a8938afea000945d8e18290200783671b04e83d4ecf3e93b', 1),
    'tlpkg/installer/xz/xz.i386-freebsd': ('73652bd2f011a8472e82a1f0c7f8e2a7a22b894565e0a63e99cf28f60bc62784', 1),
    'tlpkg/installer/xz/xz.i386-linux': ('d4f48c552aec76c1fc7892249c47de6d96fd1a5f7cb07457435c2b5026389429', 1),
    'tlpkg/installer/xz/xz.i386-netbsd': ('a68b2802ea753f1b62ed5946620898af59fb71020a2614b79059c2c46e7904bb', 1),
    'tlpkg/installer/xz/xz.universal-darwin': ('bbb77bc265c38bdca4adf2fd69ecefa1735e018b8bf455aa84dd9e5f62bf0fd0', 1),
    'tlpkg/installer/xz/xz.x86_64-cygwin.exe': ('b116c08c5c7d212697f9fe0b75bf86984aab8b2f9c7bf4719194914f81a18405', 1),
    'tlpkg/installer/xz/xz.x86_64-darwinlegacy': ('2ed7b9699e495ed61595219a1421fbfa6cb508a1cf851bdd6f80cb30c6f0cbe3', 1),
    'tlpkg/installer/xz/xz.x86_64-linux': ('dd86e311015d3619b2a216d33a43dafaa195b54cbdcbef302afe330981c28d96', 1),
    'tlpkg/installer/xz/xz.x86_64-linuxmusl': ('2c14331d62f61c79ab35b9f790539d531a53cb2433e98d77e905f926d4caeb4c', 1),
    'tlpkg/tltcl/tlmgr.gif': ('a4128023a52ced0228e52fc949685a2f512bef07c2fe967c931ba52daf6de6c1', 0),
    'tlpkg/tltcl/tltcl.tcl': ('ae3c10b9cb24938ce7d87d2fb4f8d3114db5937ba9627583994d8ac80dc35635', 0),
    'tlpkg/translations/README': ('e0c6302cff44114ee8440a644edf4818590a12e1bead7bb4dc9fc947b8299496', 0),
    'tlpkg/translations/cs.po': ('b4fe34fef3b1369403dcb4fa2d6db1f5ab67e9392ea587105e4117debdb712c6', 0),
    'tlpkg/translations/da.po': ('54ce178cd028ffec0d5585a8f81ba3c3f94bcd64743bacdbff0e9e691113579b', 0),
    'tlpkg/translations/de.po': ('a3667a14432722c26287dcee94ad5fd65a00b5a88b739c451c2f8512dd0975f0', 0),
    'tlpkg/translations/es.po': ('bfc422c8f43c8120b70061dadcd3c62ae5be3d1e8aba4dddf4d58f5e33746cf9', 0),
    'tlpkg/translations/fr.po': ('b82f151a548d2f83b61a0412b8b184e5156b0d027f74f6eeda83895fff6438da', 0),
    'tlpkg/translations/it.po': ('beda9a9d84d38ed8377bb7d59a00871a27ef8be8709e92aea03933468480bd2a', 0),
    'tlpkg/translations/ja.po': ('1632df0c70cbd1a2b4bd76d8848ce42ee6b3e509140051839884feaf99adfe42', 0),
    'tlpkg/translations/messages.pot': ('890c138f30533d7c9ecc7fd9b4a59d48351a5f6acb1d1e9bac709e61dcf233de', 0),
    'tlpkg/translations/nl.po': ('5ee5a44815c8f81c58bb5b01ccb7acc5c5b80459bcc61770dd68851f4763dd8a', 0),
    'tlpkg/translations/pl.po': ('005dbd4e8b1e7338598a0a4a4bdda66d4965a49e4a656591bb24a404a38b44b4', 0),
    'tlpkg/translations/pt_BR.po': ('e857e67827c5b6809981e15f442234dbc5fc8fa25a4d2c7667a84f4aecf48d55', 0),
    'tlpkg/translations/ru.po': ('21b71dc98ec12948dbee52a0cba95b9e0a1c1d5658f150420ff1fd111e8e8577', 0),
    'tlpkg/translations/sk.po': ('d412cf691df3cf41869e51cf2ff094fa147b103792d32874b3fabb7e664bb2e1', 0),
    'tlpkg/translations/sl.po': ('05218f86e4dcfff6face8f48c9587c1cab8b771f3142ea66c1e59d59787c9ed8', 0),
    'tlpkg/translations/sr.po': ('fb928b7a86ba59e3307c60324be0f0a85bc0241109967020ef612c0784761144', 0),
    'tlpkg/translations/translators': ('3a3370e4c9d813951a27766eab4db7c0d1c58305a881c0a9f7eee49824850503', 0),
    'tlpkg/translations/uk.po': ('fbd17881113be8ca8cd0fa19abcd4b9ebb742be308c598cd63b235bf6d5ae87c', 0),
    'tlpkg/translations/vi.po': ('40107233b828e3e1bf8bc7125b022c93a5c4ee651127afb1ac5e730261825845', 0),
    'tlpkg/translations/zh_CN.po': ('5e7a69657114bf0c6798946b8fa1c847c4745357199cb79969ebf3cdd407279e', 0),
    'tlpkg/translations/zh_TW.po': ('3c74b1e007110b834dc81d6cfb5576db2ca6cbb5bcf11056203c797e32c08a25', 0),
}
FINAL = {
    'install-tl': '691f0da78aa93430b09028795378ad7210ec51156916de0473aa8437fb151587',
    'tlpkg/TeXLive/TLCrypto.pm': '0f11ad67ab7423c25931442d3651da1a4066f91f28b66c91cc44c7b12aea64cd',
    'tlpkg/TeXLive/TLConfig.pm': 'ed8c8dca0f3fa4d37e27955b93010caf3cc6ac05c60aeb989549be268484663e',
    'tlpkg/TeXLive/TLPDB.pm': 'b100232483c2954271b5cd7c93a3a36d11427c020e69f9e358a74d94e798a8d2',
    'tlpkg/TeXLive/TLUtils.pm': '524d3e8ab1080ef120d9715c5fa7bbdeaf6f86122d9176246a8e64f7d682b422',
    'tlpkg/TeXLive/TLPOBJ.pm': FULL_PRISTINE['tlpkg/TeXLive/TLPOBJ.pm'][0],
    'tlpkg/TeXLive/TLDownload.pm': FULL_PRISTINE['tlpkg/TeXLive/TLDownload.pm'][0],
}


def run(args, env, data=None, check=True):
    p = subprocess.run([str(x) for x in args], env=env, input=data,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    if check and p.returncode:
        raise RuntimeError(p.stdout.decode(errors='replace'))
    return p


class FixtureServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], BrokenPipeError) or (
                getattr(self, "expect_disconnect", False) and
                isinstance(sys.exc_info()[1], ConnectionResetError)):
            return
        super().handle_error(request, client_address)


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append(self.path)
        if self.path.startswith("/redirect/"):
            self.send_response(302)
            self.send_header("Location", self.server.redirect_base + "/" + self.path.removeprefix("/redirect/"))
            self.end_headers()
        elif getattr(self.server, "stream_oversize", False) and self.path == "/" + ARCHIVE:
            self.send_response(200)
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            for _ in range(40):
                self.wfile.write(bytes(1048576))
        else:
            super().do_GET()

    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image-dir', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--pristine-tree', type=Path, required=True,
                        help='Previously authenticated pristine installer tree')
    args = parser.parse_args()
    if os.geteuid() == 0:
        raise SystemExit('Ordinary user required; never use sudo')
    source = args.image_dir.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='bipp-bootstrap-tests-') as tmp:
        root = Path(tmp)
        env = dict(os.environ, LC_ALL='C', HOME=str(root/'home'))
        for k in ('GNUPGHOME','GPG_AGENT_INFO','HTTPS_PROXY','HTTP_PROXY','ALL_PROXY','https_proxy','http_proxy','all_proxy','CURL_CA_BUNDLE','SSL_CERT_FILE','SSL_CERT_DIR','BASH_ENV','ENV'):
            env.pop(k, None)
        env['NO_PROXY'] = env['no_proxy'] = '127.0.0.1,localhost'
        (root/'home').mkdir(mode=0o700)
        signer = root/'signer'; signer.mkdir(mode=0o700)
        def gp(*a, data=None):
            return run(['gpg','--no-options','--homedir',signer,'--batch','--yes',*a],env,data).stdout
        def key(name, expired=False, historical=False):
            opts = ['--faked-system-time',str(int(time.time())-4*86400)] if expired or historical else []
            gp(*opts,'--pinentry-mode','loopback','--passphrase','','--quick-generate-key',name,'rsa2048','sign','1d' if expired else '0')
            return next(l.split(':')[9] for l in gp('--with-colons','--list-keys',name).decode().splitlines() if l.startswith('fpr:'))
        server = plain = None
        try:
            good = key('Fixture Good <good@example.invalid>')
            other = key('Fixture Other <other@example.invalid>',historical=True)
            expired = key('Fixture Expired <expired@example.invalid>',True)
            pub = gp('--export',good,other,expired)
            rev = (signer/'openpgp-revocs.d'/f'{good}.rev').read_bytes()
            gp('--import',data=rev[rev.index(b':-----BEGIN PGP PUBLIC KEY BLOCK-----')+1:])
            revoked_pub = gp('--export',good,other,expired)
            # Sign with other for ordinary fixtures; good is now revoked in signer state.
            repo = root/'repo'; repo.mkdir()
            body = b'not a gzip archive: authenticated stage sentinel\n'
            digest = hashlib.sha512(body).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n'
            checksum = repo/(ARCHIVE+'.sha512'); checksum.write_bytes(digest)
            sigpath = repo/(ARCHIVE+'.sha512.asc')
            def sign(f, old=False, stale=False):
                opts = ['--faked-system-time',str(int(time.time())-3*86400-3600)] if old else []
                if stale:
                    opts = ['--faked-system-time',str(int(time.time())-2*86400),'--default-sig-expire','1d']
                gp(*opts,'--pinentry-mode','loopback','--passphrase','','--local-user',f+'!','--armor','--detach-sign','--output',sigpath,checksum)
                return sigpath.read_bytes()
            subprimary = key('Fixture Subkeys <subkeys@example.invalid>')
            def add_subkey():
                gp('--pinentry-mode','loopback','--passphrase','','--quick-add-key',subprimary,'rsa2048','sign','0')
                return [l.split(':')[9] for l in gp('--with-colons','--list-keys',subprimary).decode().splitlines() if l.startswith('fpr:')][-1]
            sub1 = add_subkey(); sub2 = add_subkey()
            subpub = gp('--export',subprimary)
            subsig1 = sign(sub1); subsig2 = sign(sub2)
            valid = sign(other); oldsig = sign(expired,old=True)
            stale = sign(other,stale=True)
            # Obtain a valid signature from the now-revoked key using a pre-revocation
            # fixture instead: use a separate revocation of the ordinary signer below.
            rev2 = (signer/'openpgp-revocs.d'/f'{other}.rev').read_bytes()
            gp('--import',data=rev2[rev2.index(b':-----BEGIN PGP PUBLIC KEY BLOCK-----')+1:])
            revoked_pub = gp('--export',good,other,expired)
            archive_signer = key('Archive Fixture <archive@example.invalid>')
            archive_pub = gp('--export',archive_signer)
            cert=root/'cert.pem'; private=root/'tls.key'
            run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','2','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1','-keyout',private,'-out',cert],env)
            env['CURL_CA_BUNDLE']=str(cert)
            server=FixtureServer(('127.0.0.1',0),lambda *a,**kw: Handler(*a,directory=str(repo),**kw))
            server.requests = []
            plain=FixtureServer(("127.0.0.1",0),lambda *a,**kw: Handler(*a,directory=str(repo),**kw))
            plain.requests = []
            threading.Thread(target=plain.serve_forever,daemon=True).start()
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(cert,private)
            server.socket=context.wrap_socket(server.socket,server_side=True)
            threading.Thread(target=server.serve_forever,daemon=True).start()
            url=f'https://127.0.0.1:{server.server_port}'
            image=root/'image'; (image/'keys').mkdir(parents=True); (image/'patches').mkdir()
            script=image/'install-texlive.sh'; original=(source/script.name).read_text()
            if original.count(PIN)!=1: raise RuntimeError('Unexpected production pin; review harness compatibility')
            for name, digest_expected in PATCHES:
                item = source/'patches'/name
                if hashlib.sha256(item.read_bytes()).hexdigest() != digest_expected:
                    raise RuntimeError('Unexpected controlled patch bytes: '+name)
                shutil.copy2(item, image/'patches')
            manifest=image/'keys/texlive-authorized-signers.conf'; keyfile=image/'keys/texlive.gpg'
            approved=f'{other} {other}\n'; unauthorized=f'{good} {good}\n'
            cases=[
                ('authenticated sentinel reaches archive parser',body,digest,valid,pub,approved,r'tarfile\.ReadError',True),
                ('modified archive',body+b'x',digest,valid,pub,approved,r'FAILED',True),
                ('modified signed checksum',body,b'0'*128+b'  '+ARCHIVE.encode()+b'\n',valid,pub,approved,r'BAD signature',False),
                ('missing signature',body,digest,None,pub,approved,r'curl:.*404',False),
                ('corrupted signature',body,digest,b'invalid signature\n',pub,approved,r'no valid OpenPGP data|no signature found',False),
                ('unknown signer',body,digest,valid,gp('--export',good),approved,r'No public key',False),
                ('known unauthorized signer',body,digest,valid,pub,unauthorized,r'Unauthorized signer fingerprint pair',False),
                ('wrong signing fingerprint',body,digest,valid,pub,f'{other} {good}\n',r'Unauthorized signer fingerprint pair',False),
                ('expired key',body,digest,oldsig,pub,f'{expired} {expired}\n',r'EXPKEYSIG|KEYEXPIRED|expired',False),
                ('known revoked key',body,digest,valid,revoked_pub,approved,r'REVKEYSIG|KEYREVOKED|revoked',False),
                ('expired signature',body,digest,stale,pub,approved,r'EXPSIG|SIGEXPIRED|expired',False),
                ('missing manifest',body,digest,valid,pub,None,r'Missing controlled file',False),
                ('empty manifest',body,digest,valid,pub,'',r'Empty signer manifest',False),
                ('malformed manifest',body,digest,valid,pub,approved+'invalid\n',r'Malformed signer manifest',False),
                ('multiple authorized pairs',body,digest,valid,pub,unauthorized+approved,r'tarfile\.ReadError',True),
                ('authorized signing subkey',body,digest,subsig1,subpub,f'{subprimary} {sub1}\n',r'tarfile\.ReadError',True),
                ('unauthorized sibling signing subkey',body,digest,subsig2,subpub,f'{subprimary} {sub1}\n',r'Unauthorized signer fingerprint pair',False),
                ('modified pinned keyring',body,digest,valid,pub,approved,r'texlive\.gpg: FAILED',False),
                ('GnuPG import failure',body,digest,valid,b'not an OpenPGP key\n',approved,r'no valid OpenPGP data',False),
            ]
            failures=0
            for i,(name,payload,cs,sig,keys,policy,diagnostic,authorized) in enumerate(cases,1):
                (repo/ARCHIVE).write_bytes(payload); checksum.write_bytes(cs)
                sigpath.unlink(missing_ok=True)
                if sig is not None: sigpath.write_bytes(sig)
                keyfile.write_bytes(keys); manifest.unlink(missing_ok=True)
                if policy is not None: manifest.write_text(policy)
                script.write_text(original.replace(PIN,hashlib.sha256(keys).hexdigest()))
                if i == 18:
                    keyfile.write_bytes(keys+b'corruption')
                p=run(['bash',script,'--prepare-only','2026',url],env,check=False)
                out=p.stdout.decode(errors='replace')
                dirs=set(re.findall(r'/tmp/bipp-texlive-bootstrap\.[A-Za-z0-9]+',out))
                clean=all(not Path(d).exists() for d in dirs)
                ok=(p.returncode!=0 and re.search(diagnostic,out,re.I) and ('Authorized signer:' in out)==authorized and 'Installer tree:' not in out and 'PASS: authenticated installer' not in out and clean)
                print(f'{"ok" if ok else "not ok"} {i} - BS-Q03.{i:02d}: {name}',flush=True)
                if not ok: print(out); failures+=1
            # Restore a valid signed sentinel for transport-only tests.
            (repo/ARCHIVE).write_bytes(body); checksum.write_bytes(digest)
            sigpath.write_bytes(valid); keyfile.write_bytes(pub); manifest.write_text(approved)
            script.write_text(original.replace(PIN,hashlib.sha256(pub).hexdigest()))
            transport = [
                ('trusted HTTPS',url,True,False,None,r'tarfile\.ReadError',True),
                ('untrusted certificate',url,False,False,None,r'curl: \(60\)',False),
                ('hostname mismatch',url.replace('127.0.0.1','localhost'),True,False,None,r'curl: \(60\)',False),
                ('HTTPS redirect',url+'/redirect',True,False,url,r'tarfile\.ReadError',True),
                ('HTTP redirect rejected',url+'/redirect',True,False,f'http://127.0.0.1:{plain.server_port}',r'curl: \(1\).*disabled',False),
                ('insecure curlrc ignored',url,False,True,None,r'curl: \(60\)',False),
            ]
            for j,(name,target,trusted,rc,redirect,diagnostic,authorized) in enumerate(transport,1):
                tenv=dict(env); server.requests.clear(); plain.requests.clear()
                server.redirect_base=redirect
                if not trusted: tenv.pop('CURL_CA_BUNDLE',None)
                # CURL_HOME survives the production HOME reset, making this a
                # direct test of --disable rather than merely HOME isolation.
                curlhome=root/'curlhome'; curlhome.mkdir(exist_ok=True)
                (curlhome/'.curlrc').write_text('insecure\n' if rc else '')
                tenv['CURL_HOME']=str(curlhome)
                p=run(['bash',script,'--prepare-only','2026',target],tenv,check=False)
                out=p.stdout.decode(errors='replace')
                expected_paths=[f'/{f}' for f in (ARCHIVE,ARCHIVE+'.sha512',ARCHIVE+'.sha512.asc')]
                paths_ok=(all(x in server.requests for x in expected_paths) if authorized else True)
                if j==4: paths_ok=paths_ok and all('/redirect'+x in server.requests for x in expected_paths)
                if j==5: paths_ok=server.requests==['/redirect/'+ARCHIVE]
                ok=(p.returncode!=0 and re.search(diagnostic,out,re.I) and ('Authorized signer:' in out)==authorized and 'Installer tree:' not in out and not plain.requests and paths_ok)
                print(f'{"ok" if ok else "not ok"} {len(cases)+j} - BS-Q04.{j:02d}: {name}',flush=True)
                if not ok: print(out,server.requests,plain.requests); failures+=1
            # Each archive is independently signed; rejection must occur after
            # authentication and before the installer tree is accepted.
            def tar_payload(entries):
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                    for name, kind, target in entries:
                        member = tarfile.TarInfo(name)
                        member.type = kind
                        member.linkname = target
                        tar.addfile(member)
                return stream.getvalue()
            regular = tarfile.REGTYPE
            entry = ('install-tl-fixture/install-tl', regular, '')
            unsafe = r'unsafe or unsupported archive member'
            archives = [
                ('malformed gzip', body, r'tarfile\.ReadError'),
                ('absolute path', tar_payload([entry, ('/bipp-fixture', regular, '')]), unsafe),
                ('parent traversal', tar_payload([entry, ('install-tl-fixture/../../escape', regular, '')]), unsafe),
                ('symbolic link', tar_payload([entry, ('install-tl-fixture/link', tarfile.SYMTYPE, 'install-tl')]), unsafe),
                ('hard link', tar_payload([entry, ('install-tl-fixture/link', tarfile.LNKTYPE, entry[0])]), unsafe),
                ('FIFO', tar_payload([entry, ('install-tl-fixture/fifo', tarfile.FIFOTYPE, '')]), unsafe),
                ('unexpected root', tar_payload([('wrong/install-tl', regular, '')]), r'unexpected archive root'),
                ('multiple roots', tar_payload([entry, ('install-tl-other/file', regular, '')]), r'unexpected archive root'),
                ('empty archive', tar_payload([]), r'unexpected archive root'),
                ('missing entrypoint', tar_payload([('install-tl-fixture/file', regular, '')]), r'Missing installer entrypoint'),
            ]
            keyfile.write_bytes(archive_pub)
            manifest.write_text(f'{archive_signer} {archive_signer}\n')
            script.write_text(original.replace(PIN,hashlib.sha256(archive_pub).hexdigest()))
            for j,(name,payload,diagnostic) in enumerate(archives,1):
                (repo/ARCHIVE).write_bytes(payload)
                checksum.write_bytes(hashlib.sha512(payload).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
                sign(archive_signer)
                p=run(['bash',script,'--prepare-only','2026',url],env,check=False)
                out=p.stdout.decode(errors='replace')
                ok=(p.returncode!=0 and re.search(diagnostic,out,re.I) and 'Authorized signer:' in out and f'{ARCHIVE}: OK' in out and 'Installer tree:' not in out and 'PASS: authenticated installer' not in out)
                print(f'{"ok" if ok else "not ok"} {len(cases)+len(transport)+j} - BS-Q05.{j:02d}: {name}',flush=True)
                if not ok: print(out); failures+=1
            # Use the full previously authenticated pristine reference tree.
            # The installer entrypoint is now itself controlled, so no sentinel
            # substitution is permitted. Normal invocation is observed below.
            pristine = args.pristine_tree.resolve(strict=True)
            files = {}
            for item in sorted(pristine.rglob('*')):
                if item.is_symlink() or not (item.is_file() or item.is_dir()):
                    raise RuntimeError('Unexpected reference member: '+str(item))
                if item.is_file():
                    files[item.relative_to(pristine).as_posix()] = item.read_bytes()
            for n, expected in PRISTINE.items():
                if hashlib.sha256(files[n]).hexdigest() != expected:
                    raise RuntimeError('Unexpected pristine source: '+n)
            if set(files) != set(FULL_PRISTINE):
                raise RuntimeError('Unexpected complete reference inventory')
            for name, (digest, execute) in FULL_PRISTINE.items():
                if (hashlib.sha256(files[name]).hexdigest() != digest or
                    bool((pristine/name).stat().st_mode & 0o100) != bool(execute)):
                    raise RuntimeError('Unexpected complete reference source: '+name)
            patchfile = image/'patches'/PATCHES[0][0]
            patchbytes = patchfile.read_bytes()
            crypto = 'tlpkg/TeXLive/TLCrypto.pm'
            def module_archive(contents, rootname='install-tl-fixture', extra_dir=None, mode_override=None):
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                    for name, data in contents.items():
                        member = tarfile.TarInfo(rootname+'/'+name)
                        member.mode = (0o755 if FULL_PRISTINE.get(name, (None, 0))[1] else 0o644)
                        if mode_override and name == mode_override[0]:
                            member.mode = mode_override[1]
                        member.size = len(data)
                        tar.addfile(member, io.BytesIO(data))
                    if extra_dir:
                        member = tarfile.TarInfo(rootname+'/'+extra_dir)
                        member.type = tarfile.DIRTYPE
                        member.mode = 0o755
                        tar.addfile(member)
                return stream.getvalue()
            dependency = 'tlpkg/TeXLive/TLPOBJ.pm'
            patchcases = [
                ('qualified seven-patch positive control', files, patchbytes, True, r'PASS: authenticated installer'),
                ('missing pristine module', {n:v for n,v in files.items() if n!=crypto}, patchbytes, False, r'TLCrypto\.pm: FAILED open or read'),
                ('modified pristine module', {**files, crypto:files[crypto]+b'\n'}, patchbytes, False, r'TLCrypto\.pm: FAILED'),
                ('inapplicable replacement patch refused by pin', files, patchbytes.replace(b'a/tlpkg/', b'a/nonexistent/').replace(b'b/tlpkg/', b'b/nonexistent/'), False, r'controlled patch.*SHA-256 mismatch'),
                ('changed patch refused by pin', files, patchbytes.replace(b'--show-error', b'--verbose'), False, r'controlled patch.*SHA-256 mismatch'),
                ('modified Perl dependency rejected before patching or syntax execution', {**files, dependency:b'not valid Perl !!!\n'}, patchbytes, False, r'TLPOBJ\.pm: FAILED SHA-256 mismatch'),
            ]
            for j,(name,contents,patchdata,success,diagnostic) in enumerate(patchcases,1):
                patchfile.write_bytes(patchdata)
                payload=module_archive(contents)
                (repo/ARCHIVE).write_bytes(payload)
                checksum.write_bytes(hashlib.sha512(payload).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
                sign(archive_signer)
                server.requests.clear()
                p=run(['bash',script,'--prepare-only','2026',url],env,check=False)
                out=p.stdout.decode(errors='replace')
                pinned=(j not in (4,5))
                ok=((p.returncode==0)==success and re.search(diagnostic,out,re.I)
                    and ('Authorized signer:' in out)==pinned
                    and (f'{ARCHIVE}: OK' in out)==pinned
                    and ('Installer tree:' in out)==pinned
                    and bool(server.requests)==pinned
                    and ('PASS: authenticated installer' in out)==success
                    and (j!=6 or 'Source integrity checkpoint: patch-1' not in out)
                    and (j!=6 or 'Source integrity checkpoint: final' not in out))
                print(f'{"ok" if ok else "not ok"} {len(cases)+len(transport)+len(archives)+j} - BS-Q06.{j:02d}: {name}',flush=True)
                if not ok: print(out); failures+=1
            # Observe exact work directories via a delegating mktemp wrapper.
            # The wrapper does not change the directory or exit status.
            bindir=root/'observe-bin'; bindir.mkdir()
            trace=root/'work-paths'
            real_mktemp=shutil.which('mktemp')
            observer=bindir/'mktemp'
            observer.write_text('#!/bin/bash\nset -e\np=$("$REAL_MKTEMP" "$@")\nprintf "%s\\n" "$p" >> "$WORK_TRACE"\nprintf "%s\\n" "$p"\n')
            observer.chmod(0o755)
            qenv=dict(env, PATH=str(bindir)+os.pathsep+env['PATH'],
                      REAL_MKTEMP=real_mktemp, WORK_TRACE=str(trace))
            patchfile.write_bytes(patchbytes)
            payload=module_archive(files)
            (repo/ARCHIVE).write_bytes(payload)
            checksum.write_bytes(hashlib.sha512(payload).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
            sign(archive_signer)
            valid_archive_sig=sigpath.read_bytes()
            def observed_cleanup():
                paths=trace.read_text().splitlines() if trace.exists() else []
                return (len(paths)==1 and re.fullmatch(r'/tmp/bipp-texlive-bootstrap\.[A-Za-z0-9]+',paths[0])
                        and not os.path.lexists(paths[0]))
            isolation_home=root/'hostile-home'; isolation_home.mkdir()
            isolation_gpg=root/'hostile-gnupg'; isolation_gpg.mkdir(mode=0o700)
            poison=b'not-a-valid-gpg-option\n'
            (isolation_gpg/'gpg.conf').write_bytes(poison)
            (isolation_home/'marker').write_bytes(b'unchanged')
            qcases=[('successful cleanup',True,None),
                    ('signature failure cleanup',False,'signature'),
                    ('archive failure cleanup',False,'archive'),
                    ('patch failure cleanup',False,'patch'),
                    ('external GnuPG state isolation',True,'isolation')]
            for j,(name,success,mode) in enumerate(qcases,1):
                trace.unlink(missing_ok=True)
                patchfile.write_bytes(patchbytes)
                (repo/ARCHIVE).write_bytes(payload)
                sigpath.write_bytes(valid_archive_sig)
                tenv=dict(qenv)
                if mode=='signature': sigpath.write_bytes(b'invalid signature\n')
                if mode=='archive': (repo/ARCHIVE).write_bytes(payload+b'x')
                if mode=='patch': patchfile.write_bytes(b'invalid patch\n')
                if mode=='isolation': tenv.update(HOME=str(isolation_home),GNUPGHOME=str(isolation_gpg))
                p=run(['bash',script,'--prepare-only','2026',url],tenv,check=False)
                out=p.stdout.decode(errors='replace')
                diagnostic={None:r'PASS: authenticated installer','signature':r'no valid OpenPGP data|no signature found','archive':r'FAILED','patch':r'error:.*patch','isolation':r'PASS: authenticated installer'}[mode]
                ok=((p.returncode==0)==success and re.search(diagnostic,out,re.I) and observed_cleanup()
                    and ('PASS: authenticated installer' in out)==success
                    and (isolation_gpg/'gpg.conf').read_bytes()==poison
                    and set(x.name for x in isolation_gpg.iterdir())=={'gpg.conf'}
                    and (isolation_home/'marker').read_bytes()==b'unchanged')
                print(f'{"ok" if ok else "not ok"} {41+j} - BS-Q07.{j:02d}: {name}',flush=True)
                if not ok: print(out); failures+=1
            # Signed malformed archive: failure after checksum verification.
            trace.unlink(missing_ok=True)
            patchfile.write_bytes(patchbytes)
            (repo/ARCHIVE).write_bytes(body)
            checksum.write_bytes(hashlib.sha512(body).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
            sign(archive_signer)
            p=run(['bash',script,'--prepare-only','2026',url],qenv,check=False)
            out=p.stdout.decode(errors='replace')
            ok=(p.returncode!=0 and 'Authorized signer:' in out and f'{ARCHIVE}: OK' in out and 'tarfile.ReadError' in out and observed_cleanup() and 'PASS: authenticated installer' not in out)
            print(f'{"ok" if ok else "not ok"} 47 - BS-Q07.06: archive parser failure cleanup',flush=True)
            if not ok: print(out); failures+=1
            # Pause a foreground download command after the EXIT trap is installed.
            # Signal the isolated process group, not the invoking terminal.
            ready=root/'download-ready'
            curl_wrapper=bindir/'curl'
            curl_wrapper.write_text('#!/bin/bash\nset -e\nprintf ready > "$SIGNAL_READY"\nexec sleep 120\n')
            curl_wrapper.chmod(0o755)
            for number,sig in enumerate((signal.SIGINT,signal.SIGTERM),48):
                trace.unlink(missing_ok=True)
                ready.unlink(missing_ok=True)
                with subprocess.Popen(['bash',str(script),'--prepare-only','2026',url],
                                      env=dict(qenv,SIGNAL_READY=str(ready)),
                                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                      start_new_session=True) as child:
                    try:
                        deadline=time.monotonic()+10
                        while not ready.exists() and child.poll() is None and time.monotonic()<deadline:
                            time.sleep(.02)
                        synchronized=ready.exists() and child.poll() is None
                        if synchronized:
                            os.killpg(child.pid,sig)
                        else:
                            if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                        output,_=child.communicate(timeout=10)
                    except BaseException:
                        if child.poll() is None: os.killpg(child.pid,signal.SIGKILL)
                        child.communicate()
                        raise
                out=output.decode(errors='replace')
                ok=(synchronized and child.returncode==128+sig and observed_cleanup() and 'PASS: authenticated installer' not in out)
                print(f'{"ok" if ok else "not ok"} {number} - BS-Q07.{number-41:02d}: {sig.name} cleanup',flush=True)
                if not ok: print(out); failures+=1
            curl_wrapper.unlink()
            patchfile.write_bytes(patchbytes)
            # Full-size fixtures exercise production constants without substitutions.
            def sized_archive(sizes):
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w:gz') as tar:
                    for i, size in enumerate(sizes):
                        member = tarfile.TarInfo(f'install-tl-fixture/f{i}')
                        member.size = size
                        tar.addfile(member, io.BytesIO(bytes(size)))
                return stream.getvalue()
            def report(j, name, ok, out):
                nonlocal failures
                print(f'{"ok" if ok else "not ok"} {49+j} - BS-Q08.{j:02d}: {name}', flush=True)
                if not ok: print(out); failures += 1
            hardcases = [
                (1, 'duplicate normalized path', tar_payload([entry, ('install-tl-fixture/./install-tl', regular, '')]), 'duplicate archive member'),
                (2, 'conflicting member types', tar_payload([entry, (entry[0], tarfile.DIRTYPE, '')]), 'conflicting archive member types'),
                (3, 'regular file ancestor', tar_payload([entry, (entry[0]+'/child', regular, '')]), 'regular file is archive ancestor'),
                (7, 'individual member limit', sized_archive([16777217]), 'archive member size limit exceeded'),
                (8, 'cumulative size limit', sized_archive([16777216]*8+[1]), 'archive total size limit exceeded'),
                (9, 'member count limit', sized_archive([0]*1025), 'archive member count limit exceeded'),
            ]
            for j in range(1,10):
                trace.unlink(missing_ok=True)
                if j in (4,5,6):
                    name = {4:'archive download limit',5:'checksum download limit',6:'signature download limit'}[j]
                    (repo/ARCHIVE).write_bytes(payload)
                    checksum.write_bytes(hashlib.sha512(payload).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
                    sign(archive_signer)
                    target = [repo/ARCHIVE, checksum, sigpath][j-4]
                    target.write_bytes(bytes(33554433 if j==4 else 65537))
                    diagnostic = r'curl: \(63\)|download size limit exceeded'
                else:
                    _, name, data, diagnostic = next(c for c in hardcases if c[0]==j)
                    (repo/ARCHIVE).write_bytes(data)
                    checksum.write_bytes(hashlib.sha512(data).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
                    sign(archive_signer)
                server.expect_disconnect = j in (4,5,6)
                p=run(['bash',script,'--prepare-only','2026',url],qenv,check=False)
                server.expect_disconnect = False
                out=p.stdout.decode(errors='replace')
                report(j,name,p.returncode!=0 and re.search(diagnostic,out,re.I) and observed_cleanup() and ('Authorized signer:' in out)==(j not in (4,5,6)) and 'Installer tree:' not in out and 'PASS: authenticated installer' not in out,out)
            # Observe targeted gpgconf invocation, delegating to the actual utility.
            (repo/ARCHIVE).write_bytes(payload)
            checksum.write_bytes(hashlib.sha512(payload).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
            sign(archive_signer)
            trace.unlink(missing_ok=True)
            agenttrace=root/'agent-trace'
            wrapper=bindir/'gpgconf'
            wrapper.write_text('#!/bin/bash\nprintf "%s\\n" "$@" > "$AGENT_TRACE"\nexec "$REAL_GPGCONF" "$@"\n')
            wrapper.chmod(0o755)
            p=run(['bash',script,'--prepare-only','2026',url],dict(qenv,AGENT_TRACE=str(agenttrace),REAL_GPGCONF=shutil.which('gpgconf')),check=False)
            out=p.stdout.decode(errors='replace')
            report(10,'targeted GnuPG cleanup',p.returncode==0 and observed_cleanup() and agenttrace.exists() and agenttrace.read_text().splitlines()==['--homedir',trace.read_text().strip()+'/gnupg','--kill','all'],out)
            wrapper.unlink()
            for j,missing in ((11,'gpgconf'),(12,'mkdir')):
                restricted=root/('without-'+missing); restricted.mkdir()
                for utility in ('curl','gpg','gpgconf','git','perl','python3','sha256sum','sha512sum','mktemp','rm','dirname','mkdir'):
                    if utility!=missing: (restricted/utility).symlink_to(shutil.which(utility))
                p=run(['/bin/bash',script,'--prepare-only','2026',url],dict(env,PATH=str(restricted)),check=False)
                out=p.stdout.decode(errors='replace')
                report(j,'missing '+missing,p.returncode!=0 and 'Missing utility: '+missing in out,out)
            def final_report(number, label, ok, out):
                nonlocal failures
                print(f'{"ok" if ok else "not ok"} {number} - BS-Q08.{label}', flush=True)
                if not ok: print(out); failures += 1
            trace.unlink(missing_ok=True)
            server.stream_oversize = server.expect_disconnect = True
            try:
                p=run(['bash',script,'--prepare-only','2026',url],qenv,check=False)
            finally:
                server.stream_oversize = server.expect_disconnect = False
            out=p.stdout.decode(errors='replace')
            final_report(62,'14: streaming download limit',p.returncode==63 and 'curl: (63)' in out and observed_cleanup() and 'Authorized signer:' not in out,out)
            def prepare(data):
                trace.unlink(missing_ok=True)
                (repo/ARCHIVE).write_bytes(data)
                checksum.write_bytes(hashlib.sha512(data).hexdigest().encode()+b'  '+ARCHIVE.encode()+b'\n')
                sign(archive_signer)
            base_size=sum(map(len,files.values()))
            boundaries=[('15: exact individual size',[16777216]),
                        ('16: exact cumulative size',[16777216]*7+[16777216-base_size]),
                        ('17: exact member count',[0]*(1024-len(files)))]
            for number,(label,sizes) in enumerate(boundaries,63):
                data=module_archive({**files,**{f'padding-{i}':bytes(size) for i,size in enumerate(sizes)}})
                prepare(data)
                p=run(['bash',script,'--prepare-only','2026',url],qenv,check=False)
                out=p.stdout.decode(errors='replace')
                final_report(number,label,p.returncode!=0 and 'Installer tree:' in out and 'unexpected path:' in out and 'PASS: authenticated installer' not in out and observed_cleanup(),out)
            # Delegate real cleanup, then inject failure; do not intentionally leak agents.
            wrapper.write_text('#!/bin/bash\n"$REAL_GPGCONF" "$@" || exit $?\nexit 77\n')
            wrapper.chmod(0o755)
            for number,success in ((66,True),(67,False)):
                prepare(payload)
                if not success: sigpath.unlink()
                p=run(['bash',script,'--prepare-only','2026',url],dict(qenv,REAL_GPGCONF=shutil.which('gpgconf')),check=False)
                out=p.stdout.decode(errors='replace')
                final_report(number,'18'+('a: cleanup failure after preparation' if success else 'b: cleanup failure preserves original status'),p.returncode==(1 if success else 22) and 'ERROR: isolated GnuPG cleanup failed' in out and observed_cleanup() and ('PASS: authenticated installer' in out)==success,out)
            wrapper.unlink()
            # Additional RI-I06a cases: all wrappers delegate real tools except
            # explicitly labelled injected faults. Observe process arguments,
            # source integrity at syntax entry, private snapshots and cleanup.
            number = 67
            def integration_report(label, ok, out):
                nonlocal failures, number
                number += 1
                print(f'{"ok" if ok else "not ok"} {number} - {label}', flush=True)
                if not ok:
                    print(out)
                    failures += 1

            gittrace = root/'git-trace'
            perltrace = root/'perl-trace'
            git_wrapper = bindir/'git'
            perl_wrapper = bindir/'perl'
            # Absolute interpreter avoids inheriting an executable from fixture PATH.
            shebang = '#!' + str(Path(sys.executable).resolve()) + '\n'
            git_wrapper.write_text(shebang + r"""
import json, os, pathlib, subprocess, sys
args = sys.argv[1:]
with open(os.environ['GIT_TRACE_FILE'], 'a') as stream:
    stream.write(json.dumps(args)+'\n')
if len(args) not in (2,3) or args[0] != 'apply' or (len(args)==3 and args[1]!='--check'):
    raise SystemExit('unexpected git invocation')
patch = pathlib.Path(args[-1])
if patch.parent != pathlib.Path.cwd().parents[1]/'patches':
    raise SystemExit('patch is not a private bootstrap snapshot')
names = json.loads(os.environ['TEST_PATCH_NAMES'])
stage = names.index(patch.name)+1
check = len(args)==3
fault = os.environ.get('TEST_FAULT','')
if fault == ('check:' if check else 'apply:')+str(stage):
    print('INJECTED git failure at stage',stage,file=sys.stderr)
    raise SystemExit(76)
result = subprocess.run([os.environ['REAL_GIT'],*args])
if result.returncode:
    raise SystemExit(result.returncode)
if not check:
    if fault == 'mutate:'+str(stage):
        with open('tlpkg/TeXLive/TLConfig.pm','ab') as stream:
            stream.write(b'\n# injected source fault\n')
    if fault == 'adjacent:'+str(stage):
        with open('tlpkg/TeXLive/TLPOBJ.pm','ab') as stream:
            stream.write(b'\n# injected adjacent source fault\n')
    if stage==1 and fault=='extra':
        pathlib.Path('unqualified-extra').write_bytes(b'not reviewed')
    if stage==1 and fault=='empty-dir':
        pathlib.Path('unqualified-empty').mkdir()
    if stage==1 and fault=='remove':
        pathlib.Path('tlpkg/TeXLive/TLDownload.pm').unlink()
    if stage==1 and fault=='link':
        adjacent=pathlib.Path('tlpkg/TeXLive/TLDownload.pm')
        adjacent.unlink()
        adjacent.symlink_to('TLPOBJ.pm')
    if stage==1 and fault=='snapshot':
        with (patch.parent/names[1]).open('ab') as stream:
            stream.write(b'\n# injected snapshot fault\n')
    if stage==1 and fault=='checkout':
        with (pathlib.Path(os.environ['TEST_CHECKOUT_PATCHES'])/names[5]).open('ab') as stream:
            stream.write(b'\n# injected checkout fault\n')
""")
            perl_wrapper.write_text(shebang + r"""
import hashlib, json, os, pathlib, subprocess, sys
args = sys.argv[1:]
with open(os.environ['PERL_TRACE_FILE'],'a') as stream:
    stream.write(json.dumps(args)+'\n')
expected = json.loads(os.environ['TEST_FINAL_SOURCES'])
if len(args)!=4 or args[:3]!=['-I','tlpkg','-c'] or args[3] not in expected:
    raise SystemExit('unexpected Perl invocation: '+repr(args))
if any(hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()!=digest for n,digest in expected.items()):
    raise SystemExit('independent final source digest mismatch before syntax check')
fault = os.environ.get('TEST_FAULT','')
if fault=='syntax:'+args[3]:
    print('INJECTED Perl syntax failure',file=sys.stderr)
    raise SystemExit(77)
result = subprocess.run([os.environ['REAL_PERL'],*args])
if result.returncode:
    raise SystemExit(result.returncode)
if fault=='final' and args[3]=='tlpkg/TeXLive/TLDownload.pm':
    with open('install-tl','ab') as stream:
        stream.write(b'\n# injected post-syntax fault\n')
if fault=='final-adjacent' and args[3]=='tlpkg/TeXLive/TLDownload.pm':
    with open('tlpkg/TeXLive/TLPOBJ.pm','ab') as stream:
        stream.write(b'\n# injected post-syntax adjacent fault\n')
""")
            git_wrapper.chmod(0o755)
            perl_wrapper.chmod(0o755)
            ienv = dict(qenv, REAL_GIT=shutil.which('git'),
                        REAL_PERL=shutil.which('perl'),
                        GIT_TRACE_FILE=str(gittrace), PERL_TRACE_FILE=str(perltrace),
                        TEST_PATCH_NAMES=json.dumps([n for n,_ in PATCHES]),
                        TEST_FINAL_SOURCES=json.dumps(FINAL),
                        TEST_CHECKOUT_PATCHES=str(image/'patches'))
            def traces(path):
                return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
            def integrate(data, fault='', mutation=None, target=None, arguments=None):
                for f in (gittrace, perltrace, trace):
                    f.unlink(missing_ok=True)
                if data is not None:
                    prepare(data)
                server.requests.clear()
                args = arguments if arguments is not None else ['--prepare-only','2026',target or url]
                saved = None
                if mutation:
                    name, kind = mutation
                    item = image/'patches'/name
                    saved = item.read_bytes()
                    item.unlink()
                    if kind=='modified': item.write_bytes(saved+b'\n')
                    elif kind=='symlink': item.symlink_to(source/'patches'/name)
                    elif kind=='fifo': os.mkfifo(item)
                    elif kind=='directory': item.mkdir()
                    elif kind!='missing': raise RuntimeError('unknown mutation')
                try:
                    p=run(['bash',script,*args],dict(ienv, TEST_FAULT=fault),check=False)
                    out=p.stdout.decode(errors='replace')
                    return p, out, traces(gittrace), traces(perltrace)
                finally:
                    if saved is not None:
                        if item.is_dir() and not item.is_symlink():
                            item.rmdir()
                        else:
                            item.unlink(missing_ok=True)
                        item.write_bytes(saved)
                    if fault=='checkout':
                        name = PATCHES[5][0]
                        shutil.copy2(source/'patches'/name, image/'patches'/name)

            expected_gits = [(n, check) for n,_ in PATCHES for check in (True,False)]
            expected_perls = [['-I','tlpkg','-c',n] for n in FINAL]
            def git_pattern(calls):
                return [(Path(a[-1]).name, '--check' in a) for a in calls]
            def finished(out):
                return 'PASS: authenticated installer' in out
            def no_install_requests():
                return server.requests==['/'+ARCHIVE,'/'+ARCHIVE+'.sha512','/'+ARCHIVE+'.sha512.asc']
            def milestones(out):
                return re.findall(r'^Source integrity checkpoint: (.+)$',out,re.M)
            def positive(p,out,gits,perls):
                return (p.returncode==0 and finished(out) and observed_cleanup()
                        and git_pattern(gits)==expected_gits and perls==expected_perls
                        and milestones(out)==['pristine','patch-1','patch-2','patch-3','patch-4','patch-5','patch-6','patch-7','final']
                        and no_install_requests()
                        and 'repository year not yet verified; no normal installation invocation' in out)
            p,out,gits,perls=integrate(payload)
            integration_report('BI-Q02.01: exact seven-patch order, final digests, syntax-only calls and bootstrap-only HTTPS requests',
                               positive(p,out,gits,perls),out)
            for stage,(name,_) in enumerate(PATCHES,1):
                for offset,kind in enumerate(('missing','modified'),1):
                    p,out,gits,perls=integrate(payload,mutation=(name,kind))
                    integration_report(f'BI-Q03.{2*(stage-1)+offset:02d}: {kind} controlled patch {stage}',
                                       p.returncode!=0 and 'ERROR: controlled patch '+name in out
                                       and not server.requests and not gits and not perls
                                       and observed_cleanup() and not finished(out),out)
            for index,kind in enumerate(('symlink','fifo','directory'),15):
                p,out,gits,perls=integrate(payload,mutation=(PATCHES[0][0],kind))
                integration_report(f'BI-Q03.{index:02d}: reject {kind} controlled patch',
                                   p.returncode!=0 and 'ERROR: controlled patch ' in out
                                   and not server.requests and not gits and not perls
                                   and observed_cleanup() and not finished(out),out)

            for index,name in enumerate(PRISTINE):
                for offset,kind in enumerate(('missing','modified'),1):
                    contents = dict(files)
                    if kind=='missing': del contents[name]
                    else: contents[name]+=b'\n'
                    p,out,gits,perls=integrate(module_archive(contents))
                    diagnostic = ('Missing installer entrypoint' if name=='install-tl' and kind=='missing'
                                  else name+': FAILED')
                    integration_report(f'BI-Q04.{2*index+offset:02d}: {kind} pristine {name}',
                                       p.returncode!=0 and diagnostic in out
                                       and 'Authorized signer:' in out and no_install_requests()
                                       and not gits and not perls and observed_cleanup() and not finished(out),out)

            for stage in range(1,8):
                for offset,mode in enumerate(('check','apply','mutate'),1):
                    p,out,gits,perls=integrate(payload,f'{mode}:{stage}')
                    expected_count = 2*stage-1 if mode=='check' else 2*stage
                    diagnostic = ('TLConfig.pm: FAILED' if mode=='mutate' else 'INJECTED git failure')
                    integration_report(f'BI-Q05.{3*(stage-1)+offset:02d}: injected {mode} fault at patch {stage}',
                                       p.returncode!=0 and diagnostic in out
                                       and git_pattern(gits)==expected_gits[:expected_count]
                                       and not perls and observed_cleanup() and not finished(out)
                                       and milestones(out)==(['pristine']+
                                           [f'patch-{n}' for n in range(1,stage+(mode=='mutate'))]),out)
            p,out,gits,perls=integrate(payload,'snapshot')
            integration_report('BI-Q05.19: private snapshot change rejected before next application',
                               p.returncode!=0 and PATCHES[1][0]+': FAILED' in out
                               and git_pattern(gits)==expected_gits[:2] and not perls
                               and observed_cleanup() and not finished(out),out)
            p,out,gits,perls=integrate(payload,'checkout')
            integration_report('BI-Q05.20: later checkout mutation cannot change verified snapshots',
                               positive(p,out,gits,perls),out)
            for index,name in enumerate(FINAL,1):
                p,out,gits,perls=integrate(payload,'syntax:'+name)
                integration_report(f'BI-Q06.{index:02d}: injected syntax failure for {name}',
                                   p.returncode!=0 and 'INJECTED Perl syntax failure' in out
                                   and git_pattern(gits)==expected_gits
                                   and perls==expected_perls[:index] and observed_cleanup()
                                   and not finished(out) and 'Source integrity checkpoint: final' not in out,out)
            p,out,gits,perls=integrate(payload,'final')
            integration_report('BI-Q06.08: final recheck rejects post-syntax source change',
                               p.returncode!=0 and 'install-tl: FAILED' in out
                               and git_pattern(gits)==expected_gits and perls==expected_perls
                               and 'Source integrity checkpoint: final' in out
                               and observed_cleanup() and not finished(out),out)
            for index,args in enumerate(([], ['--install','2026',url], ['--prepare-only','2025',url],
                         ['--prepare-only','2026',url.replace('https:','http:')],
                         ['--prepare-only','2026','https://user@example.invalid']),1):
                p,out,gits,perls=integrate(None,arguments=args)
                integration_report(f'BI-Q07.{index:02d}: refuse unsupported invocation {args[:2]!r}',
                                   p.returncode!=0 and not server.requests and not gits
                                   and not perls and not trace.exists() and not finished(out),out)
            p,out,gits,perls=integrate(payload)
            integration_report('BI-Q07.06: final positive control after all fault injections',
                               positive(p,out,gits,perls),out)
            # RI-DD-36: additional complete-payload cases, all authenticated
            # by the same fixture signing key. No source-manifest substitution.
            for name in ('tlpkg/TeXLive/TLPOBJ.pm', 'tlpkg/TeXLive/TLDownload.pm',
                         'texmf-dist/scripts/texlive/tlmgr.pl', 'tlpkg/installer/ctan-mirrors.pl',
                         'tlpkg/installer/xz/xz.x86_64-linux'):
                for kind in ('missing','modified'):
                    contents = dict(files)
                    if kind == 'missing': del contents[name]
                    else: contents[name] += b'\n'
                    p,out,gits,perls=integrate(module_archive(contents))
                    integration_report(f'UB-Q01: {kind} unpatched payload {name}',
                                       p.returncode!=0 and name+': FAILED' in out
                                       and no_install_requests() and not gits and not perls
                                       and observed_cleanup() and not finished(out),out)
            for label, body, diagnostic in (
                ('extra file', module_archive({**files, 'unknown-file': b'x'}), 'unexpected path:'),
                ('extra empty directory', module_archive(files, extra_dir='unknown-dir'), 'unexpected directory:'),
                ('executable stripped', module_archive(files, mode_override=('install-tl',0o644)), 'install-tl: FAILED executable mode'),
                ('nonexecutable marked executable', module_archive(files, mode_override=('tlpkg/TeXLive/TLPOBJ.pm',0o755)), 'TLPOBJ.pm: FAILED executable mode'),
            ):
                p,out,gits,perls=integrate(body)
                integration_report('UB-Q02: '+label, p.returncode!=0 and diagnostic in out
                                   and no_install_requests() and not gits and not perls
                                   and observed_cleanup() and not finished(out),out)
            p,out,gits,perls=integrate(module_archive(files, rootname='install-tl-different-date'))
            integration_report('UB-Q03: same content rewrapped under a different dated root',
                               positive(p,out,gits,perls),out)
            for stage in range(1,8):
                p,out,gits,perls=integrate(payload,'adjacent:'+str(stage))
                integration_report(f'UB-Q04: unpatched source mutation after patch {stage}',
                                   p.returncode!=0 and 'TLPOBJ.pm: FAILED' in out
                                   and git_pattern(gits)==expected_gits[:2*stage]
                                   and not perls and observed_cleanup() and not finished(out),out)
            for fault,diagnostic in (('extra','unexpected path:'), ('empty-dir','unexpected directory:'),
                                     ('remove','TLDownload.pm: FAILED'), ('link','TLDownload.pm: FAILED')):
                p,out,gits,perls=integrate(payload,fault)
                integration_report('UB-Q05: after first patch '+fault,
                                   p.returncode!=0 and diagnostic in out
                                   and git_pattern(gits)==expected_gits[:2] and not perls
                                   and observed_cleanup() and not finished(out),out)
            p,out,gits,perls=integrate(payload,'final-adjacent')
            integration_report('UB-Q06: unpatched source changed after last syntax check',
                               p.returncode!=0 and 'TLPOBJ.pm: FAILED' in out
                               and git_pattern(gits)==expected_gits and perls==expected_perls
                               and 'Source integrity checkpoint: final' in out
                               and observed_cleanup() and not finished(out),out)
            if number != 159:
                raise RuntimeError(f'Unexpected RI-I07b assertion count: {number}')
            print(f'1..{number}')
            print(f'# {number-failures}/{number} passed; no normal installer invocation; private workspaces only')
            return int(bool(failures))
        finally:
            if plain is not None: plain.shutdown(); plain.server_close()
            if server is not None: server.shutdown(); server.server_close()
            if shutil.which('gpgconf'): run(['gpgconf','--homedir',signer,'--kill','all'],env,check=False)


if __name__=='__main__':
    raise SystemExit(main())
