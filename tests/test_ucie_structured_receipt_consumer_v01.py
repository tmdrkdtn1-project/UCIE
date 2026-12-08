"""Regression for the real review caller with an inert synthetic child boundary.

PowerShell AST execution is covered separately by existing native tests.
No source under review is executed; fixtures are fixed UCIE-authored bytes.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from ucie_miner import code_review_v1 as review

REAL_RUN = subprocess.run
SOURCE = "# \ud55c\uae00 \U0001f43c\r\nResolve-Path -Relative '.fixture'\r\n"
DIGEST = sha256(SOURCE.encode('utf-8')).hexdigest()
RULE = 'PS_RESOLVE_PATH_DOT_PREFIX'
URL = 'https://github.com/PowerShell/PowerShell/pull/28087'
GUIDANCE = 'Review dot-prefixed relative paths and use an anchored base-directory conversion if needed'
INVALID = 'UCIE_POWERSHELL_RECEIPT_INVALID'


def receipt(with_finding=True):
    finding = {'pattern_code': RULE, 'line': 2, 'column': 1,
               'confidence': 'STATIC_HEURISTIC_REVIEW_REQUIRED',
               'safe_fix_guidance': GUIDANCE, 'public_evidence': URL,
               'runtime_bug_reproduced': False}
    return {'schema': 'UCIE_POWERSHELL_STATIC_CANDIDATES_V1',
            'source_sha256': DIGEST,
            'findings': [finding] if with_finding else [],
            'finding_count': int(with_finding),
            'parser_executed_supplied_code': False,
            'confidence': 'HUMAN_REVIEW_REQUIRED', 'approved_rules': 0,
            'source_files_read': 0, 'persistent_writes': 0,
            'production_approved': False}


class StructuredReceiptConsumerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='ucie_receipt_consumer_')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / 'UCIE'
        scripts = self.root / 'scripts'
        scripts.mkdir(parents=True)
        self.scanner = scripts / 'ucie_powershell_static_candidates.ps1'
        self.wrapper = scripts / 'ucie_powershell_review_stdin.ps1'
        for path in (self.scanner, self.wrapper):
            path.write_text('# inert path fixture\n', encoding='ascii')

    def scan(self, data=None, *, stderr=b'', status=0, raw=None, real=False):
        if raw is None:
            raw = json.dumps(receipt() if data is None else data).encode('ascii')
        def child(argv, **kwargs):
            self.assertEqual(argv, ['synthetic-pwsh', '-NoProfile',
                                   '-NonInteractive', '-File', str(self.wrapper)])
            self.assertEqual(kwargs, {'input': SOURCE.encode('utf-8'),
                                      'capture_output': True, 'text': False,
                                      'cwd': self.root, 'timeout': 25, 'check': False})
            if not real:
                return subprocess.CompletedProcess(argv, status, raw, stderr)
            # Execute only this authored fixture, not SOURCE. Validate byte identity.
            script = ('import hashlib,sys; '
                      'd=hashlib.sha256(sys.stdin.buffer.read()).hexdigest(); '
                      'assert d=='+repr(DIGEST)+'; '
                      'sys.stdout.buffer.write('+repr(raw)+'); '
                      'sys.stderr.buffer.write('+repr(stderr)+'); '
                      'sys.exit('+repr(status)+')')
            return REAL_RUN([sys.executable, '-I', '-B', '-c', script],
                            **kwargs)
        with patch.object(review.shutil, 'which', return_value='synthetic-pwsh'), \
                patch.object(review.subprocess, 'run', side_effect=child) as run:
            try:
                return review._scan_powershell(self.root, SOURCE, DIGEST)
            finally:
                run.assert_called_once()

    def reject(self, data=None, *, message=INVALID, **kwargs):
        with self.assertRaisesRegex(review.CodeReviewError, '^'+message+'$'):
            self.scan(data, **kwargs)

    def test_real_child_clean_finding(self):
        self.assertEqual(self.scan(real=True), [{
            'rule_id': RULE, 'line': 2, 'column': 1, 'guidance': GUIDANCE,
            'public_evidence': URL, 'authorization': 'UNVERIFIED_STATIC_CANDIDATE_ONLY'}])

    def test_real_child_clean_empty_control(self):
        self.assertEqual(self.scan(receipt(False), real=True), [])

    def test_real_child_valid_json_and_cp949_stderr_rejected(self):
        self.reject(stderr='\uc624\ub958'.encode('cp949'), real=True)

    def test_real_child_nonzero_exit_rejected(self):
        self.reject(status=2, real=True, message='UCIE_POWERSHELL_SCANNER_FAILED')

    def test_wrong_source_hash(self):
        self.reject({**receipt(), 'source_sha256': '0'*64})

    def test_wrong_language_even_with_valid_empty_schema(self):
        self.reject({**receipt(False), 'schema': 'UCIE_PYTHON_SCANDIR_STATIC_CANDIDATES_V1'})

    def test_forged_approval_and_effect_flags(self):
        for key, val in [('production_approved', True), ('approved_rules', 1),
                         ('persistent_writes', 1), ('source_files_read', 1),
                         ('parser_executed_supplied_code', True), ('approved_rules', False)]:
            self.reject({**receipt(), key: val})

    def test_forged_finding(self):
        for key, val in [('public_evidence', 'https://example.invalid/'),
                         ('safe_fix_guidance', 'unverified replacement'),
                         ('runtime_bug_reproduced', True), ('line', True)]:
            data = receipt()
            data['findings'][0][key] = val
            self.reject(data)

    def test_duplicate_finding_and_wrong_count(self):
        data = receipt()
        data['findings'].append(deepcopy(data['findings'][0]))
        data['finding_count'] = 2
        self.reject(data)
        self.reject({**receipt(), 'finding_count': 0})

    def test_invalid_transport(self):
        for raw in (b'{}{}', b'\xc0', b'{"x":NaN}', b'{"x":1,"x":2}', b'[]'):
            self.reject(raw=raw)

    def test_missing_wrapper_does_not_start_child(self):
        self.wrapper.unlink()
        with patch.object(review.subprocess, 'run') as run:
            with self.assertRaisesRegex(review.CodeReviewError, '^UCIE_SCANNER_UNAVAILABLE$'):
                review._scan_powershell(self.root, SOURCE, DIGEST)
            run.assert_not_called()

    def test_unavailable_shell_does_not_start_child(self):
        with patch.object(review.shutil, 'which', return_value=None), \
                patch.object(review.subprocess, 'run') as run:
            with self.assertRaisesRegex(review.CodeReviewError, '^POWERSHELL_RUNTIME_UNAVAILABLE$'):
                review._scan_powershell(self.root, SOURCE, DIGEST)
            run.assert_not_called()

    def test_timeout_and_oserror_rejected(self):
        for exc in (subprocess.TimeoutExpired('synthetic', 25), OSError('synthetic')):
            with patch.object(review.shutil, 'which', return_value='synthetic-pwsh'), \
                    patch.object(review.subprocess, 'run', side_effect=exc):
                with self.assertRaisesRegex(review.CodeReviewError, '^UCIE_POWERSHELL_SCANNER_FAILED$'):
                    review._scan_powershell(self.root, SOURCE, DIGEST)


if __name__ == '__main__':
    unittest.main()
