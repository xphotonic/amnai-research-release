#!/usr/bin/env python3
"""LOCAL ONLY: validator and transport fixture tests, never VPS8/Acb evidence."""
import hashlib
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server


class Validation(unittest.TestCase):
    def test_exact_decimal_and_reduction(self):
        value = server.validate({'a': '0.10', 'gamma': '2/4', 'radius': '0.25'})
        self.assertEqual(value, {'a':'1/10','gamma':'1/2','radius':'1/4','center_re':'0','center_im':'0','bits':192})

    def test_domain_and_transport_values(self):
        base = {'a':'0','gamma':'1/2','radius':'1/4'}
        bad = [dict(base,a='-1'),dict(base,gamma='0'),dict(base,radius='-1'),dict(base,a='1/0'),
               dict(base,center_im='1; touch /tmp/no'),dict(base,center_re='1e1000000'),
               dict(base,center_im='1'*65),dict(base,a=0.1),dict(base,bits=True),
               dict(base,bits=95),dict(base,bits=257),dict(base,command='id')]
        for item in bad:
            with self.subTest(item=item), self.assertRaises(ValueError):
                server.validate(item)

    def test_duplicate_and_nonfinite_json(self):
        for raw in [b'{"a":"1","a":"2"}', b'{"bits":NaN}']:
            with self.assertRaises(ValueError):
                server.parse_json(raw)


class LocalFixtureTransport(unittest.TestCase):
    """The fixture checks transport plumbing only. It is not a mathematical kernel."""
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='amnai-local-transport-')
        cls.root = Path(cls.temp.name)
        cls.saved = server.SOURCE, server.ENGINE
        cls.fixture = cls.root/'LOCAL_FIXTURE.py'
        cls.fixture.write_text('import json\nprint(json.dumps({"status":"PASS","evaluations":1,"test_only":"LOCAL_TRANSPORT_FIXTURE"}))\n')
        server.SOURCE, server.ENGINE = cls.fixture, Path(sys.executable)
        cls.pin = server.sha(cls.fixture.read_bytes())
        cls.config = {'source_sha256':cls.pin,'source_revision':'LOCAL_TEST_ONLY','public_origin':'https://amnai.org'}
        cls.http = server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        cls.app = server.Application(cls.config,cls.root/'state')
        cls.http.application = cls.app
        cls.thread = threading.Thread(target=cls.http.serve_forever,daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.http.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown(); cls.http.server_close(); cls.thread.join()
        server.SOURCE, server.ENGINE = cls.saved
        cls.temp.cleanup()

    def fetch(self,path,body=None,origin='https://amnai.org'):
        headers = {'Origin':origin,'Content-Type':'application/json'} if body is not None else {}
        request = Request(self.base+path,data=body,headers=headers)
        try:
            with urlopen(request,timeout=5) as response:
                return response.status,dict(response.headers),response.read()
        except HTTPError as error:
            return error.code,dict(error.headers),error.read()

    def test_01_cross_origin_rejected(self):
        count = len(list(self.app.receipts.glob('*.json')))
        code,_,raw = self.fetch('/api/contour',b'{"a":"0","gamma":"1","radius":"1"}',origin='https://other.invalid')
        self.assertEqual(code,403)
        self.assertFalse(json.loads(raw)['executed'])
        self.assertEqual(len(list(self.app.receipts.glob('*.json'))),count)

    def test_02_prefixed_route_receipt_hash_and_input_binding(self):
        code,_,raw = self.fetch('/research/console/api/contour',b'{"a":"0.10","gamma":"2/4","radius":"1/4"}')
        self.assertEqual(code,200)
        reply = json.loads(raw)
        receipt = reply['receipt']
        self.assertEqual(receipt['result']['test_only'],'LOCAL_TRANSPORT_FIXTURE')
        self.assertEqual(receipt['input']['a'],'1/10')
        self.assertTrue(receipt['execution']['started'])
        self.assertEqual(receipt['source']['sha256_before'],self.pin)
        code,headers,saved = self.fetch(reply['receipt_url'])
        self.assertEqual(code,200)
        digest = hashlib.sha256(saved).hexdigest()
        self.assertEqual(digest,reply['receipt_sha256'])
        self.assertEqual(digest,headers['X-Content-SHA256'])
        self.assertEqual(json.loads(saved),receipt)
        self.assertEqual(receipt['result_sha256'],server.sha(server.encoded(receipt['result'])))
        self.assertEqual(receipt['execution']['stdout_sha256'],server.sha(receipt['stdout_utf8'].encode()))

    def test_03_source_mismatch_cannot_execute(self):
        old = self.fixture.read_bytes()
        try:
            self.fixture.write_bytes(old+b'# changed\n')
            code,_,raw = self.fetch('/api/contour',b'{"a":"0","gamma":"1","radius":"1"}')
            reply = json.loads(raw)
            self.assertEqual(code,503)
            self.assertEqual(reply['status'],'SOURCE_MISMATCH')
            self.assertFalse(reply['receipt']['execution']['started'])
        finally:
            self.fixture.write_bytes(old)

    def test_04_invalid_and_path_lookup_rejected(self):
        code,_,_=self.fetch('/api/contour',b'{"a":"0","gamma":"1","radius":"1","path":"/etc/passwd"}')
        self.assertEqual(code,422)
        code,_,_=self.fetch('/receipt/../../etc/passwd')
        self.assertEqual(code,404)

    def test_05_startup_refuses_wrong_pin(self):
        path=self.root/'config.json'
        path.write_text(json.dumps(dict(self.config,source_sha256='0'*64)))
        with self.assertRaisesRegex(ValueError,'SOURCE_PIN_MISMATCH'):
            server.load_config(path)

    def test_06_local_saturation_and_bad_json_fail_closed(self):
        self.app.slots.acquire();self.app.slots.acquire()
        try:
            code,_,raw=self.fetch('/api/contour',b'{"a":"0","gamma":"1","radius":"1"}')
            self.assertEqual(code,503)
            self.assertEqual(json.loads(raw)['status'],'BUSY')
        finally:
            self.app.slots.release();self.app.slots.release()
        code,_,_=self.fetch('/api/contour',b'['*1500+b']'*1500)
        self.assertEqual(code,422)

    def test_07_invalid_cli_json_still_has_safe_receipt(self):
        # These are deliberate LOCAL output fixtures, never Acb computation.
        outputs = {
            'overflow_float': b'{"status":"PASS","evaluations":1,"x":1e999}',
            'unpaired_surrogate': b'{"status":"PASS","evaluations":1,"x":"\\ud800"}',
        }
        old_source = self.fixture.read_bytes()
        old_pin = self.config['source_sha256']
        try:
            for label, stdout in outputs.items():
                with self.subTest(output=label):
                    self.fixture.write_text('import sys\nsys.stdout.buffer.write(' + repr(stdout) + ')\n')
                    self.config['source_sha256'] = server.sha(self.fixture.read_bytes())
                    code,_,raw = self.fetch('/api/contour',b'{"a":"0","gamma":"1","radius":"1"}')
                    self.assertEqual(code,502)
                    reply = json.loads(raw)
                    self.assertEqual(reply['status'],'EXECUTION_FAILED')
                    self.assertIsNone(reply['receipt']['result'])
                    self.assertIsNone(reply['receipt']['result_sha256'])
                    self.assertTrue(reply['receipt']['execution']['started'])
                    self.assertEqual(reply['receipt']['execution']['stdout_sha256'],server.sha(stdout))
                    code,headers,saved = self.fetch(reply['receipt_url'])
                    self.assertEqual(code,200)
                    self.assertEqual(json.loads(saved),reply['receipt'])
                    self.assertEqual(server.sha(saved),reply['receipt_sha256'])
                    self.assertEqual(server.sha(saved),headers['X-Content-SHA256'])
        finally:
            self.fixture.write_bytes(old_source)
            self.config['source_sha256'] = old_pin


if __name__=='__main__':
    print('LOCAL_TRANSPORT_FIXTURE_ONLY: no VPS8 or Acb computation is performed.',flush=True)
    unittest.main(verbosity=2)
