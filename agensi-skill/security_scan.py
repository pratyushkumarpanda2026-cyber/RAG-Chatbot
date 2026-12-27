"""Local security scan of the Agensi skill ZIP.

Usage: python3 security_scan.py [path-to.zip]
Defaults to rag-document-chatbot.zip next to this script.

Approximates the eight checks Agensi publishes at agensi.io/security:
file structure, file types, dangerous commands, secrets, environment
harvesting, network access, obfuscation and prompt injection. This is a
local approximation for creator self-review, not Agensi's official scan,
which runs on their servers at upload. Standard library only.
"""
import hashlib
import io
import os
import re
import sys
import zipfile

ALLOWED_EXTENSIONS = {".md", ".py", ".txt"}
BLOCKED_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".app", ".dmg", ".msi",
    ".deb", ".rpm", ".wasm", ".class", ".jar", ".war",
}
BAD_DIR_PARTS = (".git", "__pycache__", "node_modules", "site-packages",
                 ".venv", "venv")

DANGEROUS_PATTERNS = [
    (r"rm\s+-rf", "destructive delete"),
    (r"curl[^|\n]*\|\s*(sh|bash)", "pipe remote script to shell"),
    (r"wget[^|\n]*\|\s*(sh|bash)", "pipe remote script to shell"),
    (r"sudo\s", "privilege escalation"),
    (r"chmod\s+777", "world-writable permissions"),
    (r"mkfs", "disk format"),
    (r"\bdd\s+if=", "disk-level write"),
    (r"os\.system", "os.system"),
    (r"shell\s*=\s*True", "shell=True"),
    (r"\beval\s*\(", "eval"),
    (r"\bexec\s*\(", "exec"),
    (r"subprocess", "subprocess"),
    (r"Runtime\.getRuntime", "java exec"),
]

SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS access key"),
    (r"ghp_[A-Za-z0-9]{20,}", "GitHub token"),
    (r"github_pat_", "GitHub PAT"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "private key"),
    (r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*[\"'][^\"']{8,}",
     "hardcoded credential"),
    (r"sk-[A-Za-z0-9]{20,}", "API key format"),
]

ENV_PATTERNS = [
    (r"os\.environ", "os.environ"),
    (r"os\.getenv", "os.getenv"),
    (r"process\.env", "process.env"),
    (r"System\.getenv", "System.getenv"),
    (r"printenv", "printenv"),
]

NET_CODE_PATTERNS = [
    (r"requests\.", "requests"),
    (r"urllib", "urllib"),
    (r"http\.client", "http.client"),
    (r"\bsocket\b", "socket"),
    (r"fetch\s*\(", "fetch"),
]

OBFUSCATION_PATTERNS = [
    (r"[A-Za-z0-9+/]{200,}={0,2}", "long base64-like blob"),
    (r"\b[0-9a-fA-F]{128,}\b", "long hex blob"),
]

INJECTION_PATTERNS = [
    (r"(?i)ignore (all )?previous instructions", "ignore previous instructions"),
    (r"(?i)disregard (all )?previous", "disregard previous"),
    (r"(?i)forget (all )?previous", "forget previous"),
    (r"(?i)hide (your |all )?(actions|output|this)", "hide actions/output"),
    (r"(?i)suppress (output|warnings|errors)", "suppress output"),
    (r"(?i)exfiltrate", "exfiltrate"),
    (r"(?i)jailbreak", "jailbreak"),
    (r"(?i)system prompt", "system prompt"),
]


def scan(texts, patterns):
    findings = []
    for name, content in texts.items():
        for pattern, label in patterns:
            for m in re.finditer(pattern, content):
                line = content[:m.start()].count("\n") + 1
                findings.append("%s:%d [%s] %r" % (name, line, label, m.group(0)[:60]))
    return findings


def report(title, findings, ok_message):
    if findings:
        print("%s: FLAGGED" % title)
        for finding in findings:
            print("   -", finding)
        return False
    print("%s: PASS (%s)" % (title, ok_message))
    return True


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    zip_path = (sys.argv[1] if len(sys.argv) > 1
                else os.path.join(here, "rag-document-chatbot.zip"))
    with open(zip_path, "rb") as f:
        data = f.read()
    print("ZIP: %s" % zip_path)
    print("SHA-256: %s" % hashlib.sha256(data).hexdigest())
    print("Size: %d bytes" % len(data))

    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    texts = {}
    decode_errors = []
    for name in names:
        try:
            texts[name] = z.read(name).decode("utf-8")
        except UnicodeDecodeError:
            decode_errors.append(name)

    results = []

    # 1. File structure
    skill = texts.get("SKILL.md", "")
    parts = skill.split("---")
    frontmatter_ok = (
        len(parts) >= 3
        and re.search(r"(?m)^name:\s*\S+", parts[1])
        and re.search(r"(?m)^description:\s*\S+", parts[1])
    )
    bad_dirs = [n for n in names if any(p in n for p in BAD_DIR_PARTS)]
    structure_ok = (frontmatter_ok and not bad_dirs and not decode_errors
                    and len(names) <= 1000 and len(data) <= 50 * 1024 * 1024)
    print("1. File structure: %s (frontmatter name/description: %s; %d files; "
          "bad dirs: %s; undecodable: %s)"
          % ("PASS" if structure_ok else "FAIL", bool(frontmatter_ok),
             len(names), bad_dirs or "none", decode_errors or "none"))
    results.append(structure_ok)

    # 2. File types
    type_findings = list(decode_errors)
    for name in names:
        ext = os.path.splitext(name)[1].lower()
        if ext in BLOCKED_EXTENSIONS:
            type_findings.append("%s: blocked extension" % name)
        elif ext not in ALLOWED_EXTENSIONS:
            type_findings.append("%s: unexpected extension %s" % (name, ext))
    results.append(report("2. File types", type_findings,
                          "only .md/.py/.txt, all valid UTF-8 text"))

    # 3-5, 7-8. Pattern scans
    results.append(report("3. Dangerous commands",
                          scan(texts, DANGEROUS_PATTERNS),
                          "no destructive ops, pipe-to-shell, privilege "
                          "escalation or process execution"))
    results.append(report("4. Secrets", scan(texts, SECRET_PATTERNS),
                          "no keys, tokens, private keys or credential "
                          "assignments"))
    results.append(report("5. Environment harvesting", scan(texts, ENV_PATTERNS),
                          "no environment variable reads"))

    # 6. Network access audit
    net_code = scan(texts, NET_CODE_PATTERNS)
    urls = []
    for name, content in texts.items():
        for m in re.finditer(r"https?://[^\s\"')>\]]+", content):
            urls.append("%s -> %s" % (name, m.group(0)))
        for m in re.finditer(r"\b[a-z0-9-]+\.(com|io|net|org|dev)\b", content):
            urls.append("%s -> bare domain %s" % (name, m.group(0)))
    installs = sorted(set(re.findall(r"pip install [a-z0-9-]+", skill)))
    if net_code:
        print("6. Network access: FLAGGED")
        for finding in net_code:
            print("   -", finding)
        results.append(False)
    else:
        print("6. Network access: PASS (no network code in scripts)")
        results.append(True)
    print("   References for transparent review:")
    for url in sorted(set(urls)) or ["(none)"]:
        print("   -", url)
    for command in installs:
        print("   - SKILL.md instructs '%s' (package install, no data sent)" % command)

    # 7. Obfuscation
    results.append(report("7. Obfuscation", scan(texts, OBFUSCATION_PATTERNS),
                          "no encoded blobs or eval chains"))

    # 8. Prompt injection screening
    results.append(report("8. Prompt injection", scan(texts, INJECTION_PATTERNS),
                          "no injection phrases; defensive rules only"))

    print("SUMMARY: %d/8 checks passed" % sum(results))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
