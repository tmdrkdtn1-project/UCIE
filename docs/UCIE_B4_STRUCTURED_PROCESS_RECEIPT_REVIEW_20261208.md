# UCIE B4 SkillBook review: machine receipt framing before acceptance

Status: REVIEW_ONLY_UNVERIFIED / draft candidate, not production or release.
Parent: a6c58b8e6032cdb0ea13cd7a89d3afde6c3bf152.

## Original technical synthesis

Two separate mechanisms are required. Capture the child process's bytes without
locale-based decoding or newline translation; then validate the producer's
explicit machine-output contract. A zero exit status and parseable stdout do not
prove that stderr is empty, nor that an application receipt is authentic.

Python official source: python/cpython v3.15.0, Doc/library/subprocess.rst,
Git blob fe64daa3291d67033b85a1dc178f86473fa5c692.
https://github.com/python/cpython/blob/v3.15.0/Doc/library/subprocess.rst
The API documents binary streams when text conversion is disabled.
Microsoft official documentation, Windows PowerShell 5.1:
https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding?view=powershell-5.1
https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe?view=powershell-5.1
Windows PowerShell encodings vary across interfaces; EncodedCommand uses UTF-16LE.
Microsoft pages were read on 2026-12-08; immutable content digests and per-source
distribution rights are not verified. No external code copied or executed.

UCIE-owned historical experience: a Windows preflight pipe-decoding failure
was followed by successful binary capture and a guarded local cutover.
The experience is distinct from official documentation and from independent
technical certification. No owner-local source, logs, process identifiers, or
private data are included.

## Machine contract and application

- Pure callable: ucie_miner.structured_process_receipt_v01.decode_machine_receipt.
- Inputs: exact integer return code, raw stdout bytes, raw stderr bytes.
- Only for machine-only producers that explicitly require empty stderr.
- Exit 0, nonempty strict UTF-8 JSON object (optional UTF-8 BOM), at most 196608
  stdout bytes, at most 64 nested containers, unique keys, finite numbers.
- Reject diagnostics, malformed JSON and unexpected types without echoing raw
  output. This is a parse limit, not a capture-time memory or security sandbox.
- Code review integration retains existing independent schema and source-hash
  checks, passes text=False, and proposes explicit UTF-8 bytes in its existing
  trusted PowerShell stdin adapter. Source under review remains stdin data, not
  executable code. No change to the existing V04 UI, DB, task or release gate.

Counterexample: a program that intentionally writes progress to stderr may be
valid. Do not transfer the empty-stderr rule to such a producer without a new
explicit contract. Base64 is not authorization or sanitization. A valid JSON
object may falsely claim approval; application schema, source identity and
authorization must be checked independently. A captured output length check
does not cap subprocess buffering.

## Evidence and lifecycle

Exact isolated Python 3.13.5 helper/test run: 11 methods passed, including two
real Python child-process trials; CP949 stderr with exit zero and valid JSON
was rejected, clean control accepted. First iteration failed one nesting test
because runtime recursion behavior was not the intended deterministic contract;
explicit 64-container depth check added before final 11/11 run.
Helper Git blob c5b17ed5ee174c2d7d9ae22a4508a2c60fa5b23f.
Tests Git blob e50f156a715629c2bee07ecf9ad5bf2cd822f9c6.
Test log SHA256 45ae0383f3e70b537ec0e1bc866af462c2490cc0f2e5aab04aee4998445b103e.
The complete repository integration, native Windows PowerShell and exact
Python 3.15 acceptance have not been executed for this candidate. Revalidate
only the affected consumer/wrapper and this helper on the target environment.
No independent QA, rights, owner promotion, export, auto-training or release.
