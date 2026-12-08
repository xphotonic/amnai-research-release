#!/usr/bin/env python3
"""Five REAL HTTPS acceptance requests. Never uses a mock or disables TLS validation."""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def arctan_interval(q, terms=128):
    # Exact alternating series: the true value lies between S_N and S_N + next.
    value = sum((Fraction((-1)**k, (2*k+1)*q**(2*k+1)) for k in range(terms)), Fraction())
    other = value + Fraction((-1)**terms, (2*terms+1)*q**(2*terms+1))
    return min(value, other), max(value, other)


def pi_interval():
    a, b = arctan_interval(5), arctan_interval(239)
    return 16*a[0]-4*b[1], 16*a[1]-4*b[0]


def fetch(request):
    try:
        with urlopen(request, timeout=60) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as error:
        return error.code, dict(error.headers), error.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', default='https://amnai.org/research/console/')
    parser.add_argument('--expected-source-sha256', required=True)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    base = args.base.rstrip('/') + '/'
    url = urlsplit(base)
    require(url.scheme == 'https' and url.hostname and not url.username and not url.password and not url.query and not url.fragment,
            'real HTTPS base URL is required')
    require(re.fullmatch(r'[0-9a-f]{64}', args.expected_source_sha256), 'invalid source pin')
    origin = url.scheme + '://' + url.netloc
    common = dict(a='3/8', gamma='1/2', radius='1/4', center_re='1/2', center_im='3/8', bits=192)
    cases = [('single', common, 1),
             ('empty', dict(common, center_re='2', center_im='1/3'), 0),
             ('coalesced', dict(common, a='0', radius='1/2', center_im='1/3'), 2),
             ('pole_contact', dict(common, radius='3/4'), None),
             ('single_replay', common, 1)]
    report = {'schema': 'amnai.research-console-live-verification/1', 'environment': 'LIVE_HTTPS',
              'started_at': datetime.now(timezone.utc).isoformat(), 'base_url': base,
              'source_sha256': args.expected_source_sha256,
              'reference': 'Exact rational Machin identity pi=16*atan(1/5)-4*atan(1/239), 128 alternating terms each.',
              'checks': [], 'status': 'RUNNING'}
    args.out.mkdir(parents=True, exist_ok=False)
    pi_lo, pi_hi = pi_interval()
    previous_ids = set()
    first = None
    exit_code = 0
    try:
        for name, payload, multiple in cases:
            expected_http = 422 if multiple is None else 200
            request = Request(urljoin(base, 'api/contour'), data=encoded(payload), method='POST',
                              headers={'Content-Type': 'application/json', 'Origin': origin})
            code, _, raw = fetch(request)
            response = json.loads(raw)
            require(code == expected_http, f'{name}: HTTP {code}, status={response.get("status")}')
            expected_status = 'REJECTED_POLE_ON_PATH' if multiple is None else 'PASS'
            require(response['status'] == expected_status, f'{name}: wrong status')
            record = response['receipt']
            request_id = response['request_id']
            require(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', request_id)
                    and request_id not in previous_ids, f'{name}: missing, malformed or reused request ID')
            previous_ids.add(request_id)
            require(record['request_id'] == request_id and record['host'] == 'srv1772800', f'{name}: wrong execution host or ID')
            require(record['input'] == payload and record['input_sha256'] == sha(encoded(payload)), f'{name}: request not bound to normalized input')
            require(record['source']['sha256_before'] == args.expected_source_sha256 == record['source']['sha256_after'], f'{name}: source pin mismatch')
            require(record['execution']['started'] is True, f'{name}: no actual subprocess recorded')
            result = record['result']
            require(record['result_sha256'] == sha(encoded(result)), f'{name}: result hash mismatch')
            require(sha(record['stdout_utf8'].encode()) == record['execution']['stdout_sha256'], f'{name}: stdout hash mismatch')
            require(json.loads(record['stdout_utf8']) == result, f'{name}: result not parsed from stdout')
            receipt_url = origin + response['receipt_url']
            require(urlsplit(receipt_url).netloc == url.netloc and response['receipt_url'].endswith('/receipt/'+request_id), f'{name}: invalid receipt URL')
            rcode, headers, receipt_bytes = fetch(Request(receipt_url))
            header_hash = next((value for key, value in headers.items() if key.lower() == 'x-content-sha256'), None)
            require(rcode == 200 and sha(receipt_bytes) == response['receipt_sha256'] == header_hash, f'{name}: receipt bytes or header hash mismatch')
            require(json.loads(receipt_bytes) == record, f'{name}: receipt differs from invocation record')
            (args.out/(name+'.receipt.json')).write_bytes(receipt_bytes)
            if multiple is None:
                require(result['evaluations'] == 0 and record['execution']['exit_code'] == 2, f'{name}: pole guard did not reject before evaluation')
            else:
                require(type(result['evaluations']) is int and result['evaluations'] > 0 and record['execution']['exit_code'] == 0,
                        f'{name}: actual quadrature not recorded')
                real_lo, real_hi = map(Fraction, result['real_bounds'])
                imag_lo, imag_hi = map(Fraction, result['imag_bounds'])
                require(real_lo <= 0 <= real_hi and imag_lo <= multiple*pi_lo <= multiple*pi_hi <= imag_hi,
                        f'{name}: exact interval misses independent residue reference')
                require(max(real_hi-real_lo, imag_hi-imag_lo) < Fraction(1,2**140), f'{name}: interval too wide')
            if name == 'single':
                first = record
            if name == 'single_replay':
                require(record['result_sha256'] == first['result_sha256'] and
                        record['execution']['stdout_sha256'] == first['execution']['stdout_sha256'],
                        'same defined input did not reproduce exact result and stdout bytes')
            report['checks'].append({'case': name, 'status': 'PASS', 'http': code, 'request_id': request_id,
                                     'receipt_url': receipt_url, 'receipt_sha256': response['receipt_sha256'],
                                     'result_sha256': record['result_sha256'], 'evaluations': result['evaluations']})
            print(name + ': PASS ' + request_id, flush=True)
        report['status'] = 'VERIFIED'
    except Exception as exc:
        report['status'], report['error'] = 'FAILED', str(exc)
        exit_code = 1
        print('FAILED: ' + str(exc), file=sys.stderr)
    report['finished_at'] = datetime.now(timezone.utc).isoformat()
    report['passed'], report['total'] = len(report['checks']), len(cases)
    output = args.out/'verification.json'
    output.write_bytes(encoded(report))
    print(str(output) + ' SHA256=' + sha(output.read_bytes()), flush=True)
    raise SystemExit(exit_code)


if __name__ == '__main__':
    main()
