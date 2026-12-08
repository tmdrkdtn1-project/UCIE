import json
import subprocess
import sys
import unittest

from ucie_miner.structured_process_receipt_v01 import (
    MAX_STDOUT_BYTES, ProcessReceiptError, decode_machine_receipt,
)


class StructuredProcessReceiptTests(unittest.TestCase):
    def reject(self, code, status, out, err):
        with self.assertRaises(ProcessReceiptError) as caught:
            decode_machine_receipt(status, out, err)
        self.assertEqual(str(caught.exception), code)

    def test_utf8_bom_and_crlf(self):
        raw = b'\xef\xbb\xbf' + '{"label":"\ud55c\uae00","n":2.5}\r\n'.encode('utf-8')
        self.assertEqual(decode_machine_receipt(0, raw, b''), {'label':'\ud55c\uae00','n':2.5})

    def test_actual_child_localized_stderr_and_exit_zero(self):
        payload = b'{"status":"ok"}'
        err = '\uc624\ub958'.encode('cp949')
        child = subprocess.run([sys.executable, '-I', '-B', '-c',
                                'import sys;sys.stdout.buffer.write('+repr(payload)+
                                ');sys.stderr.buffer.write('+repr(err)+')'],
                               capture_output=True, text=False, timeout=5, check=False)
        self.assertEqual(child.returncode, 0)
        self.assertEqual(json.loads(child.stdout), {'status':'ok'})
        self.assertEqual(child.stderr, err)
        self.reject('RECEIPT_STDERR_PRESENT', child.returncode, child.stdout, child.stderr)

    def test_actual_child_clean_control(self):
        child = subprocess.run([sys.executable, '-I', '-B', '-c', 'print(\'{"status":"ok"}\')'],
                               capture_output=True, text=False, timeout=5, check=False)
        self.assertEqual(decode_machine_receipt(child.returncode, child.stdout, child.stderr), {'status':'ok'})

    def test_nonzero_exit_and_diagnostic(self):
        self.reject('RECEIPT_CHILD_FAILED', 2, b'{}', b'\xc0')
        self.reject('RECEIPT_STDERR_PRESENT', 0, b'{}', b'\n')

    def test_capture_types(self):
        for status, out, err in [(True,b'{}',b''),(0,'{}',b''),(0,b'{}',None),(0,bytearray(b'{}'),b'')]:
            with self.subTest(status=status, out_type=type(out), err_type=type(err)):
                self.reject('RECEIPT_BINARY_CAPTURE_REQUIRED',status,out,err)

    def test_size_boundary(self):
        prefix, suffix = b'{"x":"', b'"}'
        raw = prefix + b'a'*(MAX_STDOUT_BYTES-len(prefix)-len(suffix)) + suffix
        self.assertEqual(len(raw),MAX_STDOUT_BYTES)
        self.assertIn('x',decode_machine_receipt(0,raw,b''))
        self.reject('RECEIPT_SIZE_INVALID',0,raw+b' ',b'')
        self.reject('RECEIPT_SIZE_INVALID',0,b'',b'')

    def test_invalid_json_encoding_and_banners(self):
        for raw in (b'\xc0', b'warning\n{}', b'{}{}', b'{"x":}', b'{"x":"\x01"}'):
            with self.subTest(raw=raw):
                self.reject('RECEIPT_JSON_INVALID',0,raw,b'')

    def test_duplicate_nested_and_top_level_keys(self):
        for raw in (b'{"x":1,"x":2}',b'{"x":{"a":1,"a":2}}'):
            self.reject('RECEIPT_DUPLICATE_KEY',0,raw,b'')

    def test_nonfinite_numbers(self):
        for number in (b'NaN',b'Infinity',b'-Infinity',b'1e999',b'-1e999'):
            self.reject('RECEIPT_NONFINITE_NUMBER',0,b'{"x":'+number+b'}',b'')

    def test_object_required_and_depth_error(self):
        for raw in (b'[]',b'null',b'1',b'"x"'):
            self.reject('RECEIPT_OBJECT_REQUIRED',0,raw,b'')
        self.assertIn('x', decode_machine_receipt(0,b'{"x":'+b'['*63+b'0'+b']'*63+b'}',b''))
        self.reject('RECEIPT_DEPTH_INVALID',0,b'{"x":'+b'['*64+b'0'+b']'*64+b'}',b'')

    def test_transport_does_not_grant_schema_or_authority(self):
        # A parser validates transport only. The caller must reject a forged receipt.
        forged = b'{"approved":true,"unexpected":1}'
        self.assertEqual(decode_machine_receipt(0,forged,b''),json.loads(forged))


if __name__ == '__main__':
    unittest.main()
