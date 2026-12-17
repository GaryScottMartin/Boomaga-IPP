#!/usr/bin/env python3
"""Exercise actual TeX Live checksum/signature verification with local fixtures."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

PERL = r'''
use TeXLive::TLCrypto qw(setup_gpg verify_checksum_and_check_return);
$::gui_mode = 0;
TeXLive::TLCrypto::setup_checksum_method() or die "No checksum method";
setup_gpg($ARGV[0]);
my ($ok, $status) = verify_checksum_and_check_return($ARGV[1], $ARGV[2], 1, 0);
die "Unexpected result" unless $ok && $status == 0;
print "BIPP_TEST_VERIFIED\n";
'''

def run(args, env, data=None, check=True):
    p = subprocess.run([str(a) for a in args], input=data, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, env=env, timeout=60)
    if check and p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {args[0]}\n{p.stdout.decode(errors='replace')}")
    return p

def main():
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} INSTALLER_DIRECTORY")
    installer = Path(sys.argv[1]).resolve(strict=True)
    gpg = shutil.which('gpg')
    if not gpg:
        raise SystemExit('GnuPG required')
    with tempfile.TemporaryDirectory(prefix='bipp-crypto-', dir='/tmp') as tmp:
        root = Path(tmp)
        env = os.environ.copy()
        for k in ('GNUPGHOME','GPG_AGENT_INFO','TL_GNUPG','TL_GNUPGHOME','TL_GNUPGARGS'):
            env.pop(k, None)
        home = root/'home'; home.mkdir(mode=0o700)
        env.update(HOME=str(home), TMPDIR=str(root), LC_ALL='C', BIPP_TEXLIVE_REQUIRE_VERIFICATION='1')
        homes = []
        def newhome(name):
            h = root/name; h.mkdir(mode=0o700); homes.append(h); return h
        def gp(h, *args, data=None):
            return run([gpg,'--no-options','--homedir',h,'--batch','--yes',*args],env,data).stdout
        def key(h, name, expired=False):
            args = ['--faked-system-time',str(int(time.time())-3*86400)] if expired else []
            gp(h,*args,'--pinentry-mode','loopback','--passphrase','','--quick-generate-key',name,'rsa2048','sign','1d' if expired else '0')
            listing = gp(h,'--with-colons','--list-keys',name).decode()
            return next(l.split(':')[9] for l in listing.splitlines() if l.startswith('fpr:'))
        try:
            signer = newhome('signer'); verifier = newhome('verifier'); empty = newhome('empty'); revoked = newhome('revoked')
            good = key(signer,'BIPP Fixture <fixture@example.invalid>')
            old = key(signer,'BIPP Expired <expired@example.invalid>',True)
            # A certification-only primary with two independent signing subkeys.
            uid = 'BIPP Subkeys <subkeys@example.invalid>'
            gp(signer,'--pinentry-mode','loopback','--passphrase','','--quick-generate-key',uid,'rsa2048','cert','0')
            primary = next(l.split(':')[9] for l in gp(signer,'--with-colons','--list-keys',uid).decode().splitlines() if l.startswith('fpr:'))
            for _ in range(2):
                gp(signer,'--pinentry-mode','loopback','--passphrase','','--quick-add-key',primary,'rsa2048','sign','0')
            fingerprints = [l.split(':')[9] for l in gp(signer,'--with-colons','--list-keys',primary).decode().splitlines() if l.startswith('fpr:')]
            assert len(fingerprints) == 3 and fingerprints[0] == primary
            sub1, sub2 = fingerprints[1:]
            # A nonexpiring key created in the past permits an expired signature.
            historical = str(int(time.time())-4*86400)
            gp(signer,'--faked-system-time',historical,'--pinentry-mode','loopback','--passphrase','','--quick-generate-key','BIPP Signature Expiry <sigexpiry@example.invalid>','rsa2048','sign','0')
            expiry_key = next(l.split(':')[9] for l in gp(signer,'--with-colons','--list-keys','sigexpiry@example.invalid').decode().splitlines() if l.startswith('fpr:'))
            for f in (good,old,primary,expiry_key):
                pub = gp(signer,'--export',f)
                gp(verifier,'--import',data=pub)
                gp(revoked,'--import',data=pub)
            rev = (signer/'openpgp-revocs.d'/f'{good}.rev').read_bytes()
            rev = rev[rev.index(b':-----BEGIN PGP PUBLIC KEY BLOCK-----')+1:]
            gp(revoked,'--import',data=rev)
            payload = b'BIPP test repository metadata\n'
            local = root/'local.tlpdb'; remote = root/'remote.tlpdb'
            checksum = Path(str(remote)+'.sha512'); sig = Path(str(checksum)+'.asc')
            digest = hashlib.sha512(payload).hexdigest().encode()+b'  remote.tlpdb\n'
            checksum.write_bytes(digest)
            def sign(f, expired=False):
                args = ['--faked-system-time',str(int(time.time())-2*86400-3600)] if expired else []
                gp(signer,*args,'--pinentry-mode','loopback','--passphrase','','--local-user',f,'--armor','--detach-sign','--output',sig,checksum)
                return sig.read_bytes()
            valid_sig = sign(good); expired_sig = sign(old,True)
            sub1_sig = sign(sub1+'!'); sub2_sig = sign(sub2+'!')
            gp(signer,'--faked-system-time',str(int(time.time())-2*86400),'--default-sig-expire','1d','--pinentry-mode','loopback','--passphrase','','--local-user',expiry_key+'!','--armor','--detach-sign','--output',sig,checksum)
            stale_sig = sig.read_bytes()
            manifest = root/'authorized.conf'
            approved = f'{good} {good}\n'
            other = f'{old} {old}\n' 
            cases = [
                ('valid signature and checksum',payload,digest,valid_sig,verifier,gpg,True,{0}),
                ('modified repository data',payload+b'x',digest,valid_sig,verifier,gpg,False,{1}),
                ('modified signed checksum',payload,b'0'*128+b'  remote.tlpdb\n',valid_sig,verifier,gpg,False,{2}),
                ('missing signature',payload,digest,None,verifier,gpg,False,{-2}),
                ('corrupted signature',payload,digest,b'-----BEGIN PGP SIGNATURE-----\n\n'+b'A'*400+b'\n-----END PGP SIGNATURE-----\n',verifier,gpg,False,{2}),
                ('unknown key',payload,digest,valid_sig,empty,gpg,False,{-4}),
                ('expired key',payload,digest,expired_sig,verifier,gpg,False,{-5,2}),
                ('revoked key',payload,digest,valid_sig,revoked,gpg,False,{-7,2}),
                ('GnuPG unavailable',payload,digest,valid_sig,verifier,str(root/'nonexistent-gpg'),False,{-3}),
            ]
            cases += [
                ('known unauthorized key',payload,digest,valid_sig,verifier,gpg,False,{2}),
                ('wrong signing fingerprint',payload,digest,valid_sig,verifier,gpg,False,{2}),
                ('missing manifest',payload,digest,valid_sig,verifier,gpg,False,{2}),
                ('empty manifest',payload,digest,valid_sig,verifier,gpg,False,{2}),
                ('malformed manifest',payload,digest,valid_sig,verifier,gpg,False,{2}),
                ('multiple authorized pairs',payload,digest,valid_sig,verifier,gpg,True,{0}),
            ]
            manifests = {10:other,11:f'{good} {old}\n',12:None,13:'',14:approved+'invalid\n',15:other+approved}
            cases += [
                ('authorized actual signing subkey',payload,digest,sub1_sig,verifier,gpg,True,{0}),
                ('unauthorized sibling signing subkey',payload,digest,sub2_sig,verifier,gpg,False,{2}),
                ('expired signature from authorized nonexpiring key',payload,digest,stale_sig,verifier,gpg,False,{-6,2}),
            ]
            manifests.update({16:f'{primary} {sub1}\n',17:f'{primary} {sub1}\n',18:f'{expiry_key} {expiry_key}\n'})
            failures = 0
            import re
            for i,(name,body,cs,signature,h,program,accept,statuses) in enumerate(cases,1):
                local.write_bytes(body); checksum.write_bytes(cs)
                sig.unlink(missing_ok=True)
                if signature is not None: sig.write_bytes(signature)
                e = dict(env, TL_GNUPG=program, TL_GNUPGHOME=str(h), TL_GNUPGARGS='--no-options --batch --no-auto-key-retrieve --no-auto-key-import')
                manifest.unlink(missing_ok=True)
                content = manifests.get(i,approved+other)
                if content is not None: manifest.write_text(content)
                e['BIPP_TEXLIVE_AUTHORIZED_SIGNERS'] = str(manifest)
                p = run(['perl','-I',installer/'tlpkg','-e',PERL,installer,local,remote],e,check=False)
                out = p.stdout.decode(errors='replace')
                m = re.search(r'BIPP security policy: repository verification failed .*?\(status (-?\d+)\)',out)
                ok = (p.returncode == 0 and 'BIPP_TEST_VERIFIED' in out and not m) if accept else (p.returncode == 1 and m is not None and int(m.group(1)) in statuses and 'BIPP_TEST_VERIFIED' not in out)
                print(f'{"ok" if ok else "not ok"} {i} - CT-{i:02d}: {name}' + (f' (status {m.group(1)})' if m else ''),flush=True)
                if not ok: print(out); failures += 1
            print(f'1..{len(cases)}')
            return bool(failures)
        finally:
            if shutil.which('gpgconf'):
                for h in homes:
                    run(['gpgconf','--homedir',h,'--kill','all'],env,check=False)

if __name__ == '__main__':
    sys.exit(main())
