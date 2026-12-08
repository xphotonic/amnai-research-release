#!/usr/bin/env python3
"""HTTPS byte/routing verification of existing evidence; no experiment or proof run."""
import argparse, hashlib, json, re, socket, ssl, time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
ROOT = Path('/srv/amnai-research-evidence/20261207-v1')
BASE = 'https://amnai.org/research/evidence/'
PORTAL = Path('/srv/amnai-page-directory-20261204-v3/site-portal/index.html')
PIN = 'ab30d73ccffb2fe6e4aa5d645b53a42a8be2f79de65f3d4796dbd1d4182f3f52'
LIMIT = 16 * 1024 * 1024
FILES = set('index.html style.css microjet/index.html microjet/receipt.json microjet/cases.csv microjet/decisions.csv microjet/README_AR.md li-tail/index.html li-tail/arb-receipt.json li-tail/arb-result.json li-tail/lean-receipt.json'.split())
CARDS = set('/research/console/ /research/evidence/ /imtithal/blog/ /site-fabric/ /service-review/ /black-game/play/ /proof-arena/social/#society /humanos-demo/'.split())
sha = lambda b: hashlib.sha256(b).hexdigest()
utc = lambda: datetime.now(timezone.utc).isoformat()

def need(ok, message):
    if not ok: raise ValueError(message)

def read(path):
    with path.open('rb') as f: b = f.read(LIMIT + 1)
    need(len(b) <= LIMIT, 'local size limit'); return b

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Page(HTMLParser):
    def __init__(self, data):
        super().__init__(convert_charrefs=True)
        self.styles, self.cards, self.group, self.stack = [], [], [], []
        self.targets, self.bases, self.html = 0, 0, {}
        self.feed(data.decode('utf-8')); self.close()
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'html': self.html = a
        if tag == 'base': self.bases += 1
        if tag == 'section':
            target = a.get('id') == 'continuation-20261207'
            self.targets += target; self.stack.append(target or any(self.stack))
        if tag == 'link' and 'stylesheet' in a.get('rel', '').split(): self.styles.append(a.get('href', ''))
        if tag == 'a' and 'page-card' in a.get('class', '').split():
            self.cards.append(a.get('href', ''))
            if any(self.stack): self.group.append(a.get('href', ''))
    def handle_endtag(self, tag):
        if tag == 'section' and self.stack: self.stack.pop()

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--portal-url', default='https://amnai.org/site-portal/')
    ap.add_argument('--out', type=Path, default=Path('/var/lib/amnai-continuation-20261207/static-verification.json'))
    args = ap.parse_args(); need(not args.out.exists(), 'report exists; choose a fresh --out')
    u = urlsplit(args.portal_url)
    need(u.scheme == 'https' and u.hostname and not u.username and not u.password and not u.query and not u.fragment, 'plain HTTPS portal URL required')
    opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    report = dict(schema='amnai.static-evidence-https-verification/1', host=socket.gethostname(),
                  started_at=utc(), base_url=BASE, local_root=str(ROOT), expected_manifest_sha256=PIN,
                  new_scientific_execution=False, checks=[], status='RUNNING')
    def check(name, url, path, pin=None, size=None, kind='file'):
        c = dict(name=name, kind=kind, url=url, local_path=str(path), status='FAILED')
        report['checks'].append(c)
        try:
            local = read(path)
            c.update(local_sha256=sha(local), local_bytes=len(local), expected_sha256=pin or sha(local))
            need(pin is None or sha(local) == pin, 'local hash mismatch')
            need(size is None or len(local) == size, 'local byte count mismatch')
            req = Request(url, headers={'Accept-Encoding':'identity', 'Cache-Control':'no-cache', 'User-Agent':'AMNAI-static-verifier/1'})
            with opener.open(req, timeout=20) as res:
                h = {k.lower():v for k,v in res.headers.items()}
                c.update(http_status=res.status, final_url=res.url, content_type=h.get('content-type',''))
                need(res.status == 200, 'expected HTTP 200')
                need('content-length' not in h or int(h['content-length']) == len(local), 'HTTP length mismatch')
                body, end = bytearray(), time.monotonic() + 45
                while True:
                    need(time.monotonic() < end, 'read deadline exceeded')
                    block = res.read1(min(65536, len(local)+1-len(body)))
                    if not block: break
                    body.extend(block); need(len(body) <= len(local), 'body exceeds expected size')
            body = bytes(body); c.update(remote_sha256=sha(body), remote_bytes=len(body))
            need(body == local, 'HTTPS bytes differ'); c['status'] = 'PASS'
            return body, h, c
        except Exception as e:
            c['error'] = str(e)
            if isinstance(e, HTTPError): c['http_status'] = e.code
            return None
    try:
        need(report['host'] == 'srv1772800', 'expected VPS8 host')
        raw = read(ROOT/'manifest.json'); need(sha(raw) == PIN, 'local manifest pin mismatch')
        m = json.loads(raw)
        need(m['schema'] == 'amnai.research-evidence-publication/1' and m['source_preparation'] == 'PASS', 'manifest schema/status mismatch')
        need(set(m['files']) == FILES, 'expected 11 members plus manifest itself')
        report['publication_prepared_at'] = m['prepared_at']
        check('manifest.json', BASE+'manifest.json', ROOT/'manifest.json', PIN, len(raw))
        for name, meta in sorted(m['files'].items()):
            need(re.fullmatch(r'[0-9a-f]{64}', meta['sha256']) and type(meta['bytes']) is int and 0 <= meta['bytes'] <= LIMIT, 'invalid member metadata: '+name)
            check(name, BASE+name, ROOT/name, meta['sha256'], meta['bytes'])
        for folder in ('', 'microjet/', 'li-tail/'):
            name, url = folder+'index.html', BASE+folder
            result = check('index route: '+folder, url, ROOT/name, m['files'][name]['sha256'], kind='html_route')
            if result is None: continue
            body, h, c = result
            try:
                p = Page(body)
                need(h.get('content-type','').startswith('text/html'), 'HTML MIME required')
                need(not p.bases and p.html.get('lang') == 'ar' and p.html.get('dir') == 'rtl', 'HTML root mismatch')
                need([urljoin(url,x) for x in p.styles] == [BASE+'style.css'], 'wrong stylesheet root')
                csp = dict((s.split()[0],s.split()[1:]) for s in h.get('content-security-policy','').split(';') if s.split())
                style = csp.get('style-src-elem',csp.get('style-src',csp.get('default-src')))
                need(style is None or "'self'" in style, 'CSP blocks shared stylesheet')
                c['stylesheet_url'] = BASE+'style.css'
            except Exception as e: c.update(status='FAILED', error=str(e))
        css = next(c for c in report['checks'] if c['name'] == 'style.css')
        if css['status'] == 'PASS' and not css['content_type'].startswith('text/css'):
            css.update(status='FAILED', error='CSS MIME required')
        result = check('portal eight new cards', args.portal_url, PORTAL, kind='portal')
        if result is not None:
            body, h, c = result
            try:
                p = Page(body)
                c.update(total_cards=len(p.cards), new_cards=len(p.group), new_hrefs=p.group)
                need(p.targets == 1 and len(p.group) == 8 and set(p.group) == CARDS, 'eight-card section/links mismatch')
                need(len(p.cards) == 20, 'expected 20 portal cards')
            except Exception as e: c.update(status='FAILED', error=str(e))
    except Exception as e:
        report['checks'].append(dict(name='publication contract', status='FAILED', error=str(e)))
    report.update(finished_at=utc(), files_expected=12,
                  files_verified=sum(c.get('kind') == 'file' and c['status'] == 'PASS' for c in report['checks']))
    report['status'] = 'VERIFIED' if report['files_verified'] == 12 and all(c['status'] == 'PASS' for c in report['checks']) else 'FAILED'
    data = (json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)+'\n').encode()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('xb') as f: f.write(data)
    print(json.dumps(dict(status=report['status'], files_verified=report['files_verified'],
                         checks=len(report['checks']), report=str(args.out), sha256=sha(data))))
    raise SystemExit(0 if report['status'] == 'VERIFIED' else 1)

if __name__ == '__main__': main()
