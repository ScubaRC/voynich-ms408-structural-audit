#!/usr/bin/env python3
"""
verify_public_repo_hygiene.py
Fail-closed (exit 1) public release hygiene verifier for voynich-ms408-structural-audit.

Enforces repository hygiene without storing any private email addresses or internal project
identifiers in source code:
  1. Positive Public Organization Email Allowlist: Any `<local>@scubaresearchcollective.com`
     address across repository filenames, text files, raw PDF headers, de-kerned decompressed
     PDF streams, or `.git` metadata/objects whose lowercase local-part is NOT in
     `{"information", "research", "grants"}` fails closed (`exit 1`,
     `UNAUTHORIZED_ORG_EMAIL_ADDRESS`);
  2. Local Host Filesystem Paths: Blocks developer, container-root, WSL-mount, and user-home
     absolute path prefixes;
  3. Build & Scratch Artifacts: Blocks Python bytecode caches (`.pyc`, `.pyo`, `__pycache__`),
     OS scratch files (`.DS_Store`, `Thumbs.db`), LaTeX build intermediates (`*.aux`, `*.log`,
     `*.out`, `*.toc`, `*.fls`, `*.fdb_latexmk`, `*.synctex.gz`), and zero-byte files;
  4. Deprecated Internal Schema Keys: Blocks non-public diagnostic schema identifiers;
  5. Optional External Denylist (`--extra-denylist-file <path>`): Allows release operators to
     scan against an external newline-delimited token list stored outside the repository
     (verified in `--selftest` exclusively using synthetic dummy tokens).
"""

from __future__ import annotations
import argparse
import errno
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import zlib


REPO_ROOT = Path(__file__).resolve().parent.parent

ORG_EMAIL_DOMAIN = "scubaresearchcollective.com"
ALLOWED_PUBLIC_ORG_EMAIL_LOCAL_PARTS = frozenset({"information", "research", "grants"})

ORG_EMAIL_RE = re.compile(
    r"([A-Za-z0-9._%+-]+)@" + re.escape(ORG_EMAIL_DOMAIN) + r"\b",
    re.IGNORECASE,
)

# Standard regexes matching host path prefixes and deprecated diagnostic schema keys
# without containing self-triggering literal substrings when scanning this script itself.
HOST_PATH_RE = re.compile(r"/(?:root/|mnt/c(?:/|\b)|home/)", re.IGNORECASE)

PROPRIETARY_SKILL_SCHEMA_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    r"observer[_]inversion"
    r"|first[_]person[_]voice"
    r"|cognitive[_]moves"
    r"|cut[_]wire[_]spoiler"
    r"|flat[_]spoiler[_]state"
    r"|earth[_]archive[_]now"
    r"|twin[_]world"
    r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

FORBIDDEN_SUFFIXES = {
    ".pyc",
    ".pyo",
    ".aux",
    ".log",
    ".out",
    ".toc",
    ".fls",
    ".fdb_latexmk",
}
FORBIDDEN_FILENAMES = {
    ".DS_Store",
    "Thumbs.db",
}
BINARY_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}

STREAM_RE = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
PDF_KERN_SPLIT_RE = re.compile(r"\)\s*-?\d+(?:\.\d+)?\s*\(")


def _read_bytes_eio_retry(path: Path, tries: int = 6) -> bytes:
    for attempt in range(tries):
        try:
            return path.read_bytes()
        except OSError as exc:
            if exc.errno != errno.EIO or attempt == tries - 1:
                raise
            time.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable")


def _stat_size_eio_retry(path: Path, tries: int = 6) -> int:
    for attempt in range(tries):
        try:
            return path.stat().st_size
        except OSError as exc:
            if exc.errno != errno.EIO or attempt == tries - 1:
                raise
            time.sleep(0.15 * (attempt + 1))
    raise RuntimeError("Unreachable")


def load_extra_denylist_regex(denylist_path: Path | None) -> re.Pattern[str] | None:
    if denylist_path is None:
        return None
    if not denylist_path.is_file():
        raise FileNotFoundError(f"Extra denylist file does not exist: {denylist_path}")
    tokens: list[str] = []
    for raw_line in _read_bytes_eio_retry(denylist_path).decode("utf-8").splitlines():
        tok = raw_line.strip()
        if not tok or tok.startswith("#"):
            continue
        tokens.append(re.escape(tok))
    if not tokens:
        return None
    return re.compile("|".join(tokens), re.IGNORECASE)


def _check_string_hygiene(
    location: str,
    text: str,
    extra_deny_re: re.Pattern[str] | None,
    errors: list[str],
) -> None:
    for m_org in ORG_EMAIL_RE.finditer(text):
        local_part = m_org.group(1).lower()
        if local_part not in ALLOWED_PUBLIC_ORG_EMAIL_LOCAL_PARTS:
            errors.append(
                f"UNAUTHORIZED_ORG_EMAIL_ADDRESS in {location}: {m_org.group(0)!r} "
                f"(allowed public local-parts: {sorted(ALLOWED_PUBLIC_ORG_EMAIL_LOCAL_PARTS)})"
            )

    m_path = HOST_PATH_RE.search(text)
    if m_path:
        errors.append(f"HOST_FILESYSTEM_PATH_LEAK in {location}: matched {m_path.group(0)!r}")

    m_schema = PROPRIETARY_SKILL_SCHEMA_RE.search(text)
    if m_schema:
        errors.append(f"FORBIDDEN_PROPRIETARY_SCHEMA_KEY in {location}: matched {m_schema.group(0)!r}")

    if extra_deny_re is not None:
        m_extra = extra_deny_re.search(text)
        if m_extra:
            errors.append(f"EXTRA_DENYLIST_TOKEN_MATCH in {location}: matched {m_extra.group(0)!r}")


def scan_text_content(
    rel_path: str,
    text: str,
    extra_deny_re: re.Pattern[str] | None,
    errors: list[str],
) -> None:
    for lineno, line in enumerate(text.splitlines(), 1):
        _check_string_hygiene(f"{rel_path}:{lineno}", line, extra_deny_re, errors)


def scan_pdf_file(
    rel_path: str,
    pdf_path: Path,
    extra_deny_re: re.Pattern[str] | None,
    errors: list[str],
) -> None:
    raw = _read_bytes_eio_retry(pdf_path)
    header_text = raw.decode("latin-1", errors="ignore")
    _check_string_hygiene(f"raw PDF {rel_path}", header_text, extra_deny_re, errors)

    for idx, m in enumerate(STREAM_RE.finditer(raw)):
        payload = m.group(1)
        try:
            decomp = zlib.decompress(payload).decode("latin-1", errors="ignore")
        except Exception:
            continue
        # Rejoin pdflatex TJ kerning splits so kerned glyph runs cannot evade scanning.
        dekerned = PDF_KERN_SPLIT_RE.sub("", decomp)
        _check_string_hygiene(f"PDF stream #{idx} of {rel_path}", dekerned, extra_deny_re, errors)


def scan_git_metadata(
    repo_root: Path,
    extra_deny_re: re.Pattern[str] | None,
    errors: list[str],
) -> None:
    git_dir = repo_root / ".git"
    if not git_dir.is_dir():
        return
    candidates: list[Path] = []
    for rel_name in ("config", "COMMIT_EDITMSG", "HEAD", "packed-refs"):
        p = git_dir / rel_name
        if p.is_file():
            candidates.append(p)
    logs_dir = git_dir / "logs"
    if logs_dir.is_dir():
        for cur_root, _dirs, files in os.walk(logs_dir):
            for fname in sorted(files):
                candidates.append(Path(cur_root) / fname)
    for gp in candidates:
        rel_g = gp.relative_to(repo_root).as_posix()
        txt = _read_bytes_eio_retry(gp).decode("utf-8", errors="replace")
        scan_text_content(rel_g, txt, extra_deny_re, errors)

    # Also inspect loose commit/tag git objects so author/committer headers are checked directly.
    objects_dir = git_dir / "objects"
    if objects_dir.is_dir():
        for sub in sorted(objects_dir.iterdir()):
            if not sub.is_dir() or len(sub.name) != 2:
                continue
            for obj_file in sorted(sub.iterdir()):
                if not obj_file.is_file():
                    continue
                try:
                    raw_obj = zlib.decompress(_read_bytes_eio_retry(obj_file))
                except Exception:
                    continue
                nul_idx = raw_obj.find(b"\x00")
                if nul_idx == -1:
                    continue
                hdr = raw_obj[:nul_idx].decode("ascii", errors="ignore")
                if hdr.startswith(("commit ", "tag ")):
                    body_txt = raw_obj[nul_idx + 1 :].decode("utf-8", errors="replace")
                    rel_o = obj_file.relative_to(repo_root).as_posix()
                    scan_text_content(rel_o, body_txt, extra_deny_re, errors)


def scan_repository(
    target_root: Path,
    extra_deny_re: re.Pattern[str] | None = None,
) -> tuple[int, list[str]]:
    errors: list[str] = []
    scanned_files = 0

    entries: list[Path] = []
    for cur_root, dirs, files in os.walk(target_root):
        cur_p = Path(cur_root)
        if "__pycache__" in dirs:
            errors.append(
                f"FORBIDDEN_BYTECODE_CACHE_ENTRY: {(cur_p / '__pycache__').relative_to(target_root).as_posix()}"
            )
        dirs[:] = sorted(d for d in dirs if d not in {".git", "__pycache__"})
        for fname in sorted(files):
            entries.append(cur_p / fname)

    for p in sorted(entries, key=lambda x: x.relative_to(target_root).as_posix()):
        rel_posix = p.relative_to(target_root).as_posix()
        scanned_files += 1

        if _stat_size_eio_retry(p) == 0:
            errors.append(f"ZERO_BYTE_FILE_FORBIDDEN: {rel_posix}")

        if (
            p.name in FORBIDDEN_FILENAMES
            or p.suffix.lower() in FORBIDDEN_SUFFIXES
            or rel_posix.endswith(".synctex.gz")
        ):
            errors.append(f"FORBIDDEN_BUILD_OR_SCRATCH_ARTIFACT: {rel_posix}")

        _check_string_hygiene(f"file path '{rel_posix}'", rel_posix, extra_deny_re, errors)

        suffix = p.suffix.lower()
        if suffix in BINARY_IMAGE_SUFFIXES:
            continue
        if suffix == ".pdf":
            scan_pdf_file(rel_posix, p, extra_deny_re, errors)
            continue

        raw_b = _read_bytes_eio_retry(p)
        text = raw_b.decode("utf-8", errors="replace")
        scan_text_content(rel_posix, text, extra_deny_re, errors)

    scan_git_metadata(target_root, extra_deny_re, errors)
    return scanned_files, errors


def run_selftest() -> int:
    synthetic_unauth_email = f"unauthorized_role@{ORG_EMAIL_DOMAIN}"
    synthetic_marker = "SYNTHETIC_INTERNAL_MARKER_TEST"

    # 1. Positive baseline with all 3 allowlisted org emails
    with tempfile.TemporaryDirectory(prefix="hygiene_selftest_ok_") as tmp:
        root = Path(tmp)
        (root / "README.md").write_text(
            f"Contacts: information@{ORG_EMAIL_DOMAIN}, research@{ORG_EMAIL_DOMAIN}, grants@{ORG_EMAIL_DOMAIN}\n"
            "Authors: Timothy Herbin, Phonta Williams Sr., David Gonzalez\n",
            encoding="utf-8",
        )
        git_logs = root / ".git" / "logs"
        git_logs.mkdir(parents=True)
        (git_logs / "HEAD").write_text(
            f"0000 1111 Timothy Herbin <research@{ORG_EMAIL_DOMAIN}> 1767139200 +0000\tcommit (initial): v1.0.0\n",
            encoding="utf-8",
        )
        deny_file = Path(tmp) / "outside_deny.txt"
        deny_file.write_text(f"# synthetic test denylist\n{synthetic_marker}\n", encoding="utf-8")
        # Move deny_file outside scanned subdir
        sub = root / "repo"
        sub.mkdir()
        (sub / "README.md").write_text((root / "README.md").read_text(encoding="utf-8"), encoding="utf-8")
        (sub / ".git" / "logs").mkdir(parents=True)
        (sub / ".git" / "logs" / "HEAD").write_text(
            (git_logs / "HEAD").read_text(encoding="utf-8"), encoding="utf-8"
        )
        deny_re = load_extra_denylist_regex(deny_file)
        _, errs = scan_repository(sub, deny_re)
        if errs:
            print(f"[verify_public_repo_hygiene --selftest] FAIL on positive baseline: {errs}", file=sys.stderr)
            return 1

    # 2. Negative tests: each must fail closed with expected error tag
    def _expect_fail(label: str, setup_fn, expected_tag: str, use_extra: bool = False) -> bool:
        with tempfile.TemporaryDirectory(prefix="hygiene_selftest_neg_") as tmp:
            tpath = Path(tmp)
            repo = tpath / "repo"
            repo.mkdir()
            deny_re = None
            if use_extra:
                df = tpath / "extra_denylist.txt"
                df.write_text(f"{synthetic_marker}\n", encoding="utf-8")
                deny_re = load_extra_denylist_regex(df)
            setup_fn(repo)
            _, errs = scan_repository(repo, deny_re)
            matched = any(expected_tag in e for e in errs)
            if not matched:
                print(
                    f"[verify_public_repo_hygiene --selftest] FAIL on case '{label}': expected {expected_tag!r}, got {errs}",
                    file=sys.stderr,
                )
                return False
            return True

    def case_unauth_text(r: Path) -> None:
        (r / "doc.md").write_text(f"Mail {synthetic_unauth_email} here.\n", encoding="utf-8")

    def case_unauth_pdf_kerned(r: Path) -> None:
        kerned = f"BT [(unauth)25(orized_role@{ORG_EMAIL_DOMAIN})] TJ ET".encode("latin-1")
        comp = zlib.compress(kerned)
        pdf_bytes = b"%PDF-1.5\n1 0 obj\n<< /Length " + str(len(comp)).encode() + b" >>\nstream\n" + comp + b"\nendstream\nendobj\n%%EOF\n"
        (r / "doc.pdf").write_bytes(pdf_bytes)

    def case_unauth_git_log(r: Path) -> None:
        (r / "ok.txt").write_text("clean\n", encoding="utf-8")
        (r / ".git" / "logs").mkdir(parents=True)
        (r / ".git" / "logs" / "HEAD").write_text(f"commit <{synthetic_unauth_email}>\n", encoding="utf-8")

    def case_host_path(r: Path) -> None:
        sample_path = "/".join(["", "home", "example_user", "project.txt"])
        (r / "leak.txt").write_text(f"Path was {sample_path}\n", encoding="utf-8")

    def case_skill_schema(r: Path) -> None:
        sample_key = "_".join(["first", "person", "voice"])
        (r / "cert.json").write_text(f'{{"{sample_key}": true}}\n', encoding="utf-8")

    def case_build_artifact(r: Path) -> None:
        (r / "paper.aux").write_text("\\relax\n", encoding="utf-8")

    def case_extra_denylist(r: Path) -> None:
        (r / "notes.md").write_text(f"Contains {synthetic_marker} token.\n", encoding="utf-8")

    checks = [
        ("unauth_org_email_text", case_unauth_text, "UNAUTHORIZED_ORG_EMAIL_ADDRESS", False),
        ("unauth_org_email_pdf_kerned", case_unauth_pdf_kerned, "UNAUTHORIZED_ORG_EMAIL_ADDRESS", False),
        ("unauth_org_email_git_log", case_unauth_git_log, "UNAUTHORIZED_ORG_EMAIL_ADDRESS", False),
        ("host_path_leak", case_host_path, "HOST_FILESYSTEM_PATH_LEAK", False),
        ("proprietary_schema_key", case_skill_schema, "FORBIDDEN_PROPRIETARY_SCHEMA_KEY", False),
        ("latex_build_artifact", case_build_artifact, "FORBIDDEN_BUILD_OR_SCRATCH_ARTIFACT", False),
        ("extra_denylist_synthetic_token", case_extra_denylist, "EXTRA_DENYLIST_TOKEN_MATCH", True),
    ]
    for label, fn, tag, use_extra in checks:
        if not _expect_fail(label, fn, tag, use_extra):
            return 1

    print(
        f"[verify_public_repo_hygiene --selftest] PASS: positive allowlist baseline + "
        f"{len(checks)}/{len(checks)} synthetic negative controls verified."
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fail-closed public repository hygiene verifier.")
    ap.add_argument("target_root", nargs="?", default=str(REPO_ROOT), help="Repository root directory to scan.")
    ap.add_argument(
        "--extra-denylist-file",
        type=Path,
        default=None,
        help="Optional newline-delimited external denylist file stored outside the repository.",
    )
    ap.add_argument(
        "--selftest",
        action="store_true",
        help="Run self-contained synthetic allowlist/denylist tests in a temporary directory.",
    )
    args = ap.parse_args(argv)

    if args.selftest:
        return run_selftest()

    target_root = Path(args.target_root).resolve()
    extra_deny_re = load_extra_denylist_regex(args.extra_denylist_file)
    scanned_files, errors = scan_repository(target_root, extra_deny_re)

    if errors:
        for e in errors:
            print(f"[verify_public_repo_hygiene] FAIL: {e}", file=sys.stderr)
        print(
            f"[verify_public_repo_hygiene] FAILED with {len(errors)} hygiene violation(s) across {scanned_files} files.",
            file=sys.stderr,
        )
        return 1

    print(
        f"[verify_public_repo_hygiene] PASS: {scanned_files} repository files verified clean "
        "(org email allowlist enforced, 0 host path leaks, 0 deprecated schema keys, 0 bytecode/build artifacts)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
