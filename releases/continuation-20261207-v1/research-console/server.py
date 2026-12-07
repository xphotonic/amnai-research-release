#!/usr/bin/env python3
"""AMNAI contour-only HTTP adapter. Executes the installed, pinned VPS8 CLI."""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ENGINE = Path('/srv/amnai-research-console/engine/python/bin/python')
SOURCE = Path('/srv/amnai-research-console/engine/paired_contour_acb.py')
ORIGINAL_SOURCE = Path('/opt/amnai/ci-audits/paired-complex-centers-20261207/project/paired_contour_acb.py')
BASE = '/research/console/'
STATIC = Path(__file__).resolve().parent
MAX_BODY = 4096
TIMEOUT = 45
RATIONAL = re.compile(r'[+-]?(?:\d+(?:/\d+)?|\d+\.\d+|\.\d+)\Z')
DIGEST = re.compile(r'[0-9a-f]{64}\Z')
UUID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\Z')
FIELDS = {'a', 'gamma', 'radius', 'center_re', 'center_im', 'bits'}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('DUPLICATE_FIELD')
        value[key] = item
    return value


def parse_json(raw):
    return json.loads(raw.decode('utf-8'), object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_NUMBER')))


def validate(value):
    if not isinstance(value, dict) or not {'a', 'gamma', 'radius'} <= value.keys() or value.keys() - FIELDS:
        raise ValueError('INVALID_FIELDS')
    result = {}
    for key in ('a', 'gamma', 'radius', 'center_re', 'center_im'):
        token = value.get(key, '0')
        if not isinstance(token, str) or not 1 <= len(token) <= 64 or not RATIONAL.fullmatch(token):
            raise ValueError('INVALID_RATIONAL_' + key.upper())
        try:
            number = Fraction(token)
        except (ValueError, ZeroDivisionError):
            raise ValueError('INVALID_RATIONAL_' + key.upper()) from None
        if max(number.numerator.bit_length(), number.denominator.bit_length()) > 212:
            raise ValueError('RATIONAL_TOO_LARGE')
        if key == 'a' and number < 0 or key in ('gamma', 'radius') and number <= 0:
            raise ValueError('OUTSIDE_DOMAIN_' + key.upper())
        result[key] = str(number)
    bits = value.get('bits', 192)
    if type(bits) is not int or not 96 <= bits <= 256:
        raise ValueError('BITS_MUST_BE_INTEGER_96_TO_256')
    result['bits'] = bits
    return result


def load_config(path):
    config = parse_json(Path(path).read_bytes())
    if not isinstance(config, dict) or config.keys() - {'source_sha256', 'source_revision', 'public_origin'}:
        raise ValueError('invalid administrative config fields')
    pin = config.get('source_sha256', '')
    if not isinstance(pin, str) or not DIGEST.fullmatch(pin):
        raise ValueError('source_sha256 pin is required')
    origin = config.get('public_origin', 'https://amnai.org')
    parsed = urlsplit(origin)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise ValueError('public_origin must be an exact HTTPS origin without a trailing slash')
    revision = config.get('source_revision', '')
    if not isinstance(revision, str) or len(revision) > 128:
        raise ValueError('invalid source_revision')
    config.update(public_origin=origin, source_revision=revision)
    if sha(SOURCE.read_bytes()) != pin:
        raise ValueError('SOURCE_PIN_MISMATCH: refusing startup')
    if not ENGINE.is_file() or not os.access(ENGINE, os.X_OK):
        raise ValueError('installed Python executable unavailable')
    return config


class Rate:
    """One token bucket shared by all clients: 24 requests/minute, burst 12."""
    def __init__(self):
        self.lock = threading.Lock()
        self.tokens = 12.0
        self.at = time.monotonic()

    def accept(self):
        with self.lock:
            now = time.monotonic()
            self.tokens = min(12.0, self.tokens + (now - self.at) * 24 / 60)
            self.at = now
            if self.tokens < 1:
                return False
            self.tokens -= 1
            return True


class Application:
    def __init__(self, config, state):
        self.config = config
        self.state = Path(state)
        self.receipts = self.state / 'receipts'
        self.receipts.mkdir(parents=True, exist_ok=True, mode=0o750)
        self.rate = Rate()
        self.slots = threading.BoundedSemaphore(2)

    def execute(self, normalized):
        request_id = str(uuid.uuid4())
        record = {
            'schema': 'amnai.research-contour-receipt/1', 'request_id': request_id,
            'operation': 'paired_contour', 'host': socket.gethostname(),
            'started_at': utc(), 'input': normalized, 'input_sha256': sha(encoded(normalized)),
            'source': {'path': str(SOURCE), 'original_path': str(ORIGINAL_SOURCE),
                       'revision': self.config['source_revision'],
                       'expected_sha256': self.config['source_sha256']},
            'execution': {'python': str(ENGINE), 'started': False, 'exit_code': None},
            'result': None, 'result_sha256': None,
            'scope': 'Finite Acb contour computation of the parameterized paired kernel; no RH proof claim.',
        }
        status, http = 'EXECUTION_FAILED', 502
        stdout, stderr = b'', b''
        start = time.monotonic()
        try:
            before = sha(SOURCE.read_bytes())
            record['source']['sha256_before'] = before
            if before != self.config['source_sha256']:
                status, http = 'SOURCE_MISMATCH', 503
            elif shutil.disk_usage(self.state).free < 128 * 1024 * 1024:
                status, http = 'INSUFFICIENT_STORAGE', 503
            else:
                argv = [str(ENGINE), str(SOURCE), normalized['a'], normalized['gamma'], normalized['radius'],
                        '--center-re=' + normalized['center_re'], '--center-im=' + normalized['center_im'],
                        '--bits=' + str(normalized['bits'])]
                record['execution']['argv'] = argv
                env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1'}
                process = subprocess.Popen(argv, cwd=str(SOURCE.parent), env=env,
                                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                           stderr=subprocess.PIPE, start_new_session=True)
                record['execution']['started'] = True
                try:
                    stdout, stderr = process.communicate(timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    stdout, stderr = process.communicate()
                    status, http = 'TIMEOUT', 504
                record['execution']['exit_code'] = process.returncode
                if status != 'TIMEOUT':
                    if len(stdout) > 131072 or len(stderr) > 65536:
                        status, http = 'OUTPUT_LIMIT', 502
                    else:
                        try:
                            result = parse_json(stdout)
                            result_raw = encoded(result)
                        except (ValueError, UnicodeError, RecursionError):
                            result = None
                        if isinstance(result, dict):
                            record['result'] = result
                            record['result_sha256'] = sha(result_raw)
                            pair = (process.returncode, result.get('status'))
                            if pair == (0, 'PASS') and type(result.get('evaluations')) is int and result['evaluations'] > 0:
                                status, http = 'PASS', 200
                            elif pair == (2, 'REJECTED_POLE_ON_PATH') and result.get('evaluations') == 0:
                                status, http = 'REJECTED_POLE_ON_PATH', 422
                            elif pair == (1, 'INCONCLUSIVE'):
                                status, http = 'INCONCLUSIVE', 200
                        elif process.returncode == 2:
                            status, http = 'CLI_INPUT_REJECTED', 422
            after = sha(SOURCE.read_bytes())
            record['source']['sha256_after'] = after
            if after != self.config['source_sha256']:
                status, http = 'SOURCE_MISMATCH', 503
        except (OSError, ValueError) as exc:
            record['execution']['error_type'] = type(exc).__name__
            status, http = 'EXECUTION_FAILED', 502
        record.update(status=status, finished_at=utc())
        record['execution'].update(duration_seconds=round(time.monotonic() - start, 6),
                                   stdout_sha256=sha(stdout), stderr_sha256=sha(stderr),
                                   stdout_bytes=len(stdout), stderr_bytes=len(stderr))
        try:
            record['stdout_utf8'] = stdout.decode('utf-8') if len(stdout) <= 131072 else None
        except UnicodeError:
            record['stdout_utf8'] = None
        raw = encoded(record)
        target = self.receipts / (request_id + '.json')
        temporary = self.receipts / ('.' + request_id + '.tmp')
        try:
            with temporary.open('xb') as file:
                file.write(raw)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        envelope = {'request_id': request_id, 'status': status,
                    'receipt_url': BASE + 'receipt/' + request_id,
                    'receipt_sha256': sha(raw), 'receipt': record}
        return http, envelope


class Handler(BaseHTTPRequestHandler):
    server_version = 'AMNAIResearch/1.0'
    sys_version = ''
    protocol_version = 'HTTP/1.0'

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, pattern, *args):
        # No request payloads, credentials or user-controlled paths in logs.
        if args and isinstance(args[0], str) and args[0].isdigit():
            print('http_status=' + args[0], flush=True)

    @property
    def app(self):
        return self.server.application

    def route(self):
        path = urlsplit(self.path).path
        if path.startswith(BASE):
            return '/' + path[len(BASE):]
        return path

    def reply(self, status, raw, content_type='application/json; charset=utf-8', extra=None, head=False):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header('Connection', 'close')
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if not head:
            self.wfile.write(raw)

    def error(self, status, code, extra=None, executed=False):
        self.reply(status, encoded({'status': code, 'executed': executed}), extra=extra, head=self.command == 'HEAD')

    def do_GET(self, head=False):
        route = self.route()
        if route.startswith('/receipt/'):
            identifier = route.removeprefix('/receipt/')
            if not UUID.fullmatch(identifier):
                return self.error(404, 'NOT_FOUND')
            path = self.app.receipts / (identifier + '.json')
            try:
                raw = path.read_bytes()
            except FileNotFoundError:
                return self.error(404, 'NOT_FOUND')
            return self.reply(200, raw, extra={'X-Content-SHA256': sha(raw),
                'Content-Disposition': 'attachment; filename="amnai-contour-' + identifier + '.json"'}, head=head)
        files = {'/': ('index.html', 'text/html; charset=utf-8'),
                 '/index.html': ('index.html', 'text/html; charset=utf-8'),
                 '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                 '/style.css': ('style.css', 'text/css; charset=utf-8'),
                 '/catalog.json': ('catalog.json', 'application/json; charset=utf-8')}
        if route not in files:
            return self.error(404, 'NOT_FOUND')
        name, mime = files[route]
        try:
            raw = (STATIC / name).read_bytes()
        except FileNotFoundError:
            return self.error(404, 'NOT_FOUND')
        self.reply(200, raw, mime, head=head)

    def do_HEAD(self):
        self.do_GET(head=True)

    def do_POST(self):
        if self.route() != '/api/contour':
            return self.error(404, 'NOT_FOUND')
        origins = self.headers.get_all('Origin') or []
        if origins != [self.app.config['public_origin']] or self.headers.get('Sec-Fetch-Site') not in (None, 'same-origin'):
            return self.error(403, 'ORIGIN_REJECTED')
        if self.headers.get('Transfer-Encoding'):
            return self.error(400, 'TRANSFER_ENCODING_REJECTED')
        lengths = self.headers.get_all('Content-Length') or []
        if len(lengths) != 1 or not re.fullmatch(r'\d{1,5}', lengths[0]):
            return self.error(411, 'CONTENT_LENGTH_REQUIRED')
        length = int(lengths[0])
        if not 1 <= length <= MAX_BODY:
            return self.error(413, 'BODY_TOO_LARGE')
        if self.headers.get_content_type() != 'application/json':
            return self.error(415, 'JSON_REQUIRED')
        if not self.app.rate.accept():
            return self.error(429, 'RATE_LIMITED', {'Retry-After': '3'})
        try:
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError('INCOMPLETE_BODY')
            normalized = validate(parse_json(raw))
        except (ValueError, UnicodeError, OSError, RecursionError) as exc:
            code = str(exc) if isinstance(exc, ValueError) and re.fullmatch(r'[A-Z_]+', str(exc)) else 'INVALID_INPUT'
            return self.error(422, code)
        if not self.app.slots.acquire(blocking=False):
            return self.error(503, 'BUSY', {'Retry-After': '3'})
        try:
            status, envelope = self.app.execute(normalized)
            self.reply(status, encoded(envelope))
        except OSError:
            self.error(503, 'RECEIPT_STORAGE_FAILED', executed=None)
        finally:
            self.app.slots.release()

    def do_OPTIONS(self):
        self.error(405, 'METHOD_NOT_ALLOWED', {'Allow': 'GET, HEAD, POST'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--port', type=int, default=18949)
    parser.add_argument('--state', default='/var/lib/amnai-research-console')
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('port must be 1024..65535')
    config = load_config(args.config)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    server.daemon_threads = True
    server.application = Application(config, args.state)
    print('AMNAI research console bound to 127.0.0.1:' + str(args.port) + '; source pin verified', flush=True)
    server.serve_forever()


if __name__ == '__main__':
    main()
