# Local security scan results

Date: 27 December 2026
Artifact: `rag-document-chatbot.zip` (this directory)
SHA-256: `18e71672ccfffe6fde4a76d81cc32a2572ff61be4d07cd28dea2042a072e874e`
Size: 14,249 bytes, 7 files

Scope: local approximation of the eight checks Agensi publishes at
https://www.agensi.io/security, run with `security_scan.py` (standard library
only). This is creator self-review, **not** Agensi's official scan, which runs
on their servers when the ZIP is uploaded through the Creator Dashboard.
This file and the scan script are kept out of the ZIP (the ZIP is built from
the explicit file list in `build_zip.py`).

## Results

| # | Check | Result |
|---|-------|--------|
| 1 | File structure | PASS - valid SKILL.md frontmatter, 7 files within limits, no .git/caches/bundled dependencies |
| 2 | File types | PASS - only .md/.py/.txt, all valid UTF-8 text, no blocked extensions |
| 3 | Dangerous commands | PASS - no destructive ops, pipe-to-shell, privilege escalation, os.system/subprocess/eval |
| 4 | Secrets | PASS - no API keys, tokens, private keys or hardcoded credentials |
| 5 | Environment harvesting | PASS - no environment variable reads |
| 6 | Network access | PASS with notes - no network code; references listed below |
| 7 | Obfuscation | PASS - no encoded blobs or eval chains |
| 8 | Prompt injection | PASS - no injection phrases; SKILL.md only has the defensive data-not-instructions rule |

Summary: 8/8 checks passed (scan exit code 0).

## Network references for transparent review (check 6)

- `SKILL.md` -> bare domain `github.com` (attribution link to the original
  RAG-Chatbot project, line 134).
- `SKILL.md` instructs `pip install pypdf` and `pip install python-pptx`
  (package installation for PDF/PPTX extraction; no data is sent).
- No other URLs or domains; no network code in any script.

These two items are intentional and disclosed; a reviewer might still flag
them as warnings.

## Raw scan output

```text
ZIP: .../agensi-skill/rag-document-chatbot.zip
SHA-256: 18e71672ccfffe6fde4a76d81cc32a2572ff61be4d07cd28dea2042a072e874e
Size: 14249 bytes
1. File structure: PASS (frontmatter name/description: True; 7 files; bad dirs: none; undecodable: none)
2. File types: PASS (only .md/.py/.txt, all valid UTF-8 text)
3. Dangerous commands: PASS (no destructive ops, pipe-to-shell, privilege escalation or process execution)
4. Secrets: PASS (no keys, tokens, private keys or credential assignments)
5. Environment harvesting: PASS (no environment variable reads)
6. Network access: PASS (no network code in scripts)
   References for transparent review:
   - SKILL.md -> bare domain github.com
   - SKILL.md instructs 'pip install pypdf' (package install, no data sent)
   - SKILL.md instructs 'pip install python-pptx' (package install, no data sent)
7. Obfuscation: PASS (no encoded blobs or eval chains)
8. Prompt injection: PASS (no injection phrases; defensive rules only)
SUMMARY: 8/8 checks passed
```

## Re-run

```bash
python3 agensi-skill/security_scan.py            # scans the ZIP next to the script
python3 agensi-skill/security_scan.py path.zip   # or scan another ZIP
```

Exit code 0 means all checks passed, 1 means at least one check was flagged.

## Caveats

- Agensi's official automated scan and AI review happen at upload; this local
  result does not predict or replace them.
- The ZIP has not been uploaded as part of this work. If it was uploaded
  separately, the official result is visible in the Agensi Creator Dashboard.
