#!/usr/bin/env python3
"""Deterministic static verifier for community.lang.ja-jp (Reims-Go Japanese Language Pack).

Pure Python 3 standard library. Checks:
1. UTF-8 (no BOM), pure LF, 2-space JSON formatting, sorted keys, non-empty strings.
2. Exact canonical key count (2,151 across 7 locale catalogs) and 0 missing keys against
   optional --ref-dir (merged v0.3.0+main) and --en-dir (Reims-Go-src/locales/en-US).
3. Balanced ICU MessageFormat braces, valid plural/select/number/date/time syntax, and
   100% ICU variable & printf verb parity against reference catalogs.
4. Zero $maxLength violations (when --en-dir is provided) + strict UI layout width budgets.
5. Terminology & regression guards across locales/*.json and Japanese plugin.json strings.
6. Zero Simplified-Chinese-only ideographs (every CJK ideograph encodes cleanly in cp932).
7. Apache-2.0 LICENSE byte length and SHA-256 integrity.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

CANONICAL_FILES = (
    "core.json",
    "macos-glossary.json",
    "native.json",
    "plugins.json",
    "settings.json",
    "vm.json",
    "wizard.json",
)

EXPECTED_TOTAL_KEYS = 2151
EXPECTED_LICENSE_BYTES = 11358
EXPECTED_LICENSE_SHA256 = (
    "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
)

FORBIDDEN_TERMS = (
    "リカバリ",
    "デフォルト",
    "外部 GPU",
    "「エンジン」",
    "「診断と修復」",
    "「インストールを完了」",
    "開発者復元モード",
    "派生チェーン",
    "ファイルおよびフォルダ",
    "——",
    "データルート",
    "データディレクトリ",
)

LAYOUT_BUDGETS: dict[tuple[str, str], int] = {
    ("core.json", "stop"): 4,
    ("core.json", "guestLang"): 9,
    ("vm.json", "showWindow"): 6,
    ("vm.json", "netOff"): 4,
    ("vm.json", "netBridge"): 5,
    ("vm.json", "inspectorFieldNetMode"): 7,
    ("vm.json", "inspectorTabActivity"): 4,
    ("vm.json", "fieldVMName"): 8,
    ("vm.json", "fieldDriver"): 8,
    ("vm.json", "fieldKind"): 8,
    ("vm.json", "fieldCPUModel"): 8,
    ("vm.json", "fieldGraphicsBackend"): 8,
    ("vm.json", "fieldController"): 8,
    ("vm.json", "fieldDisk"): 8,
    ("vm.json", "fieldNetwork"): 8,
    ("vm.json", "fieldAudio"): 8,
    ("vm.json", "fieldDir"): 8,
    ("vm.json", "fieldICD"): 10,
    ("plugins.json", "pluginTabInstalled"): 5,
    ("plugins.json", "pluginImportBtn"): 7,
    ("plugins.json", "pluginSearchPlaceholder"): 7,
    ("plugins.json", "pluginMarketInstall"): 2,
    ("plugins.json", "pluginMarketInstalled"): 4,
    ("plugins.json", "pluginMarketInstalling"): 3,
    ("plugins.json", "pluginMarketDownloading"): 3,
    ("plugins.json", "pluginMarketWithdrawn"): 4,
    ("plugins.json", "pluginExternalSection"): 9,
    ("settings.json", "catGraphics"): 5,
    ("settings.json", "catStorageNet"): 7,
    ("settings.json", "resScaleToFitWindow"): 5,
    ("settings.json", "hostAudioOutput"): 6,
    ("settings.json", "installersKindOffline"): 6,
    ("core.json", "resLooksLike"): 12,
    ("vm.json", "inspectorTargetDisplay"): 5,
    ("wizard.json", "srcOfflineTitle"): 9,
}

VALID_ICU_TYPES = {"plural", "select", "selectordinal", "number", "date", "time"}
PRINTF_RE = re.compile(
    r"%(?:\[\d+\])?[-+#0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?[vTtbcdoqxXUeEfFgGsp]"
)

# Keys whose placeholders were introduced after Reims-Go v0.3.0 (e.g. main added
# {shortcut}, while v0.3.0 rejects unknown placeholders as hard errors).
V030_COMPAT_OMITTED_VARS: dict[tuple[str, str], set[str]] = {
    ("vm.json", "sendTextDesc"): {"shortcut"},
    ("vm.json", "sendTextConfirm"): {"shortcut"},
}


def extract_printf_verbs(text: str) -> list[str]:
    # Strip escaped %% first so %%s is not misread as %s.
    cleaned = text.replace("%%", "")
    return PRINTF_RE.findall(cleaned)


def parse_icu(text: str) -> tuple[set[str], list[str]]:
    """Validate ICU MessageFormat syntax and return (variable_names, errors)."""
    vars_found: set[str] = set()
    errors: list[str] = []

    def parse_segment(i: int, in_plural_branch: bool) -> int:
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "'":
                if i + 1 < n and text[i + 1] == "'":
                    i += 2
                    continue
                if i + 1 < n and text[i + 1] in ("{", "}", "#"):
                    i += 2
                    while i < n:
                        if text[i] == "'":
                            if i + 1 < n and text[i + 1] == "'":
                                i += 2
                            else:
                                i += 1
                                break
                        else:
                            i += 1
                    continue
                i += 1
            elif ch == "{":
                i = parse_placeholder(i + 1)
            elif ch == "}":
                if in_plural_branch:
                    return i
                errors.append(f"unmatched '}}' at index {i}")
                i += 1
            else:
                i += 1
        return i

    def skip_ws(i: int) -> int:
        while i < len(text) and text[i] in " \t\r\n":
            i += 1
        return i

    def parse_placeholder(i: int) -> int:
        n = len(text)
        i = skip_ws(i)
        start = i
        while i < n and text[i] not in ",} \t\r\n{":
            i += 1
        name = text[start:i]
        if not name or not re.match(r"^[A-Za-z0-9_.-]+$", name):
            errors.append(f"invalid placeholder name {name!r} at index {start}")
            while i < n and text[i] != "}":
                i += 1
            return min(i + 1, n)
        vars_found.add(name)
        i = skip_ws(i)
        if i >= n:
            errors.append(f"unclosed '{{' for placeholder {name!r}")
            return n
        if text[i] == "}":
            return i + 1
        if text[i] != ",":
            errors.append(f"expected ',' or '}}' after {name!r} at index {i}")
            while i < n and text[i] != "}":
                i += 1
            return min(i + 1, n)

        i = skip_ws(i + 1)
        t_start = i
        while i < n and text[i] not in ",} \t\r\n{":
            i += 1
        arg_type = text[t_start:i]
        if arg_type not in VALID_ICU_TYPES:
            errors.append(f"unsupported ICU type {arg_type!r} for {name!r}")
        i = skip_ws(i)
        if i >= n:
            errors.append(f"unclosed '{{' after type {arg_type!r}")
            return n
        if text[i] == "}":
            if arg_type in ("plural", "select", "selectordinal"):
                errors.append(f"missing branches for {arg_type} {name!r}")
            return i + 1
        if text[i] != ",":
            errors.append(f"expected ',' after type {arg_type!r} at index {i}")
            return n
        i = skip_ws(i + 1)

        if arg_type in ("number", "date", "time"):
            # Read simple format style up to matching '}'
            while i < n and text[i] != "}":
                if text[i] == "{":
                    errors.append(f"unexpected '{{' inside {arg_type} style for {name!r}")
                i += 1
            if i >= n:
                errors.append(f"unclosed '{{' in {arg_type} {name!r}")
                return n
            return i + 1

        # plural / select / selectordinal
        if arg_type in ("plural", "selectordinal") and text[i:].startswith("offset:"):
            i += len("offset:")
            i = skip_ws(i)
            o_start = i
            while i < n and text[i].isdigit():
                i += 1
            if i == o_start:
                errors.append(f"invalid offset in {arg_type} {name!r}")
            i = skip_ws(i)

        selectors: list[str] = []
        while i < n and text[i] != "}":
            i = skip_ws(i)
            if i < n and text[i] == "}":
                break
            s_start = i
            while i < n and text[i] not in "{ \t\r\n}":
                i += 1
            sel = text[s_start:i]
            if not sel:
                errors.append(f"missing selector in {arg_type} {name!r} at index {i}")
                break
            selectors.append(sel)
            i = skip_ws(i)
            if i >= n or text[i] != "{":
                errors.append(f"expected '{{' after selector {sel!r} in {name!r}")
                break
            end_branch = parse_segment(i + 1, in_plural_branch=True)
            if end_branch >= n or text[end_branch] != "}":
                errors.append(f"unclosed branch for selector {sel!r} in {name!r}")
                return n
            i = skip_ws(end_branch + 1)

        if "other" not in selectors:
            errors.append(f"{arg_type} {name!r} missing required 'other' branch")
        if i >= n or text[i] != "}":
            errors.append(f"unclosed '{arg_type}' block for {name!r}")
            return n
        return i + 1

    parse_segment(0, in_plural_branch=False)
    return vars_found, errors


def is_cjk_ideograph(ch: str) -> bool:
    cp = ord(ch)
    return (
        (0x3400 <= cp <= 0x4DBF)
        or (0x4E00 <= cp <= 0x9FFF)
        or (0xF900 <= cp <= 0xFAFF)
        or (0x20000 <= cp <= 0x2FA1F)
    )


def find_non_cp932_cjk(text: str) -> list[str]:
    bad: list[str] = []
    for ch in text:
        if is_cjk_ideograph(ch):
            try:
                ch.encode("cp932")
            except UnicodeEncodeError:
                bad.append(f"{ch}(U+{ord(ch):04X})")
    return bad


def load_ref_catalog(path: Path) -> tuple[dict[str, str], dict[str, int]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    msgs: dict[str, str] = {}
    max_lens: dict[str, int] = {}
    for k, v in raw.items():
        if k.startswith("$"):
            continue
        if isinstance(v, str):
            msgs[k] = v
        elif isinstance(v, dict):
            if isinstance(v.get("message"), str):
                msgs[k] = v["message"]
            elif isinstance(v.get("en"), str):
                msgs[k] = v["en"]
            if isinstance(v.get("$maxLength"), int):
                max_lens[k] = v["$maxLength"]
    return msgs, max_lens


def check_json_file_raw(path: Path, require_sorted_keys: bool, errors: list[str]) -> Any:
    raw_bytes = path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        errors.append(f"{path.name}: contains UTF-8 BOM")
    if b"\r" in raw_bytes:
        errors.append(f"{path.name}: contains CR (must be pure LF)")
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"{path.name}: invalid UTF-8: {exc}")
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        errors.append(f"{path.name}: invalid JSON: {exc}")
        return None

    if require_sorted_keys:
        if not isinstance(data, dict):
            errors.append(f"{path.name}: top-level must be a JSON object")
            return None
        keys = list(data.keys())
        if keys != sorted(keys):
            errors.append(f"{path.name}: keys are not sorted alphabetically")
        expected = json.dumps({k: data[k] for k in sorted(keys)}, ensure_ascii=False, indent=2) + "\n"
        if text != expected:
            errors.append(f"{path.name}: formatting differs from 2-space sorted UTF-8 LF JSON")
    else:
        expected = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if text != expected:
            errors.append(f"{path.name}: formatting differs from 2-space UTF-8 LF JSON")
    return data


def collect_ja_plugin_strings(manifest: dict[str, Any]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for field in ("name", "description"):
        val = manifest.get(field)
        if isinstance(val, dict) and isinstance(val.get("ja-JP"), str):
            out.append((f"plugin.json:{field}.ja-JP", val["ja-JP"]))
        elif isinstance(val, str):
            out.append((f"plugin.json:{field}", val))

    locales = manifest.get("contributes", {}).get("locales", [])
    for idx, lc in enumerate(locales):
        overrides = lc.get("pluginOverrides", {})
        for target_id, ov in overrides.items():
            man = ov.get("manifest") or {}
            if isinstance(man.get("name"), str):
                out.append((f"plugin.json:override[{target_id}].name", man["name"]))
            if isinstance(man.get("description"), str):
                out.append((f"plugin.json:override[{target_id}].description", man["description"]))
            fields = man.get("fields") or {}
            for fk, fv in fields.items():
                if isinstance(fv, str):
                    out.append((f"plugin.json:override[{target_id}].fields[{fk}]", fv))
    return out


def verify_repo(repo_dir: Path, ref_dir: Path | None, en_dir: Path | None) -> int:
    errors: list[str] = []

    # 1. LICENSE integrity
    lic_path = repo_dir / "LICENSE"
    if not lic_path.is_file():
        errors.append("LICENSE: file missing")
    else:
        lic_bytes = lic_path.read_bytes()
        lic_sha = hashlib.sha256(lic_bytes).hexdigest()
        if len(lic_bytes) != EXPECTED_LICENSE_BYTES:
            errors.append(
                f"LICENSE: size {len(lic_bytes)} != expected {EXPECTED_LICENSE_BYTES}"
            )
        if lic_sha != EXPECTED_LICENSE_SHA256:
            errors.append(
                f"LICENSE: sha256 {lic_sha} != expected {EXPECTED_LICENSE_SHA256}"
            )

    # 2. plugin.json
    manifest_path = repo_dir / "plugin.json"
    manifest = check_json_file_raw(manifest_path, require_sorted_keys=False, errors=errors)
    if isinstance(manifest, dict):
        for loc_key, val in collect_ja_plugin_strings(manifest):
            if not val.strip():
                errors.append(f"{loc_key}: empty string")
            for bad_term in FORBIDDEN_TERMS:
                if bad_term in val:
                    errors.append(f"{loc_key}: forbidden term {bad_term!r} in {val!r}")
            bad_cjk = find_non_cp932_cjk(val)
            if bad_cjk:
                errors.append(f"{loc_key}: non-cp932 CJK char(s) {bad_cjk} in {val!r}")

    # 3. Locale files
    locales_dir = repo_dir / "locales"
    actual_files = tuple(sorted(p.name for p in locales_dir.glob("*.json")))
    if actual_files != CANONICAL_FILES:
        errors.append(f"locales/: expected {CANONICAL_FILES}, found {actual_files}")

    catalogs: dict[str, dict[str, str]] = {}
    total_keys = 0
    for fn in CANONICAL_FILES:
        p = locales_dir / fn
        if not p.is_file():
            errors.append(f"locales/{fn}: missing")
            continue
        data = check_json_file_raw(p, require_sorted_keys=True, errors=errors)
        if not isinstance(data, dict):
            continue
        catalogs[fn] = data
        total_keys += len(data)
        for k, v in data.items():
            if not isinstance(v, str) or not v.strip():
                errors.append(f"{fn}:{k}: empty or non-string value")
                continue
            _, icu_errs = parse_icu(v)
            for ie in icu_errs:
                errors.append(f"{fn}:{k}: ICU error: {ie}")
            for bad_term in FORBIDDEN_TERMS:
                if bad_term in v:
                    errors.append(f"{fn}:{k}: forbidden term {bad_term!r}")
            bad_cjk = find_non_cp932_cjk(v)
            if bad_cjk:
                errors.append(f"{fn}:{k}: non-cp932 CJK char(s) {bad_cjk}")

    if total_keys != EXPECTED_TOTAL_KEYS:
        errors.append(
            f"total locale keys: got {total_keys}, expected {EXPECTED_TOTAL_KEYS}"
        )

    # 4. Layout width budgets
    for (fn, key), limit in LAYOUT_BUDGETS.items():
        val = catalogs.get(fn, {}).get(key)
        if val is None:
            errors.append(f"layout budget key missing: {fn}:{key}")
        elif len(val) > limit:
            errors.append(
                f"layout budget exceeded: {fn}:{key} len={len(val)} > {limit} ({val!r})"
            )

    # 5. Optional reference parity checks (--ref-dir and --en-dir)
    for label, rdir in (("ref-dir", ref_dir), ("en-dir", en_dir)):
        if rdir is None:
            continue
        if not rdir.is_dir():
            errors.append(f"--{label}: directory not found: {rdir}")
            continue
        for fn in CANONICAL_FILES:
            rpath = rdir / fn
            if not rpath.is_file():
                errors.append(f"--{label}: missing {fn}")
                continue
            ref_msgs, max_lens = load_ref_catalog(rpath)
            ja_msgs = catalogs.get(fn, {})
            missing = sorted(set(ref_msgs.keys()) - set(ja_msgs.keys()))
            if missing:
                errors.append(
                    f"--{label} {fn}: {len(missing)} missing key(s): {missing[:5]}"
                )
            for k, ref_val in ref_msgs.items():
                if k not in ja_msgs:
                    continue
                ja_val = ja_msgs[k]
                ref_vars, _ = parse_icu(ref_val)
                ja_vars, _ = parse_icu(ja_val)
                allowed_omitted = V030_COMPAT_OMITTED_VARS.get((fn, k), set())
                expected_vars = ref_vars - allowed_omitted
                if ja_vars != expected_vars:
                    errors.append(
                        f"--{label} {fn}:{k}: ICU vars mismatch: ja={sorted(ja_vars)} expected={sorted(expected_vars)}"
                    )
                ref_pf = extract_printf_verbs(ref_val)
                ja_pf = extract_printf_verbs(ja_val)
                if ja_pf != ref_pf:
                    errors.append(
                        f"--{label} {fn}:{k}: printf verbs mismatch: ja={ja_pf} ref={ref_pf}"
                    )
                if k in max_lens and len(ja_val) > max_lens[k]:
                    errors.append(
                        f"--{label} {fn}:{k}: $maxLength exceeded ({len(ja_val)} > {max_lens[k]}): {ja_val!r}"
                    )

    if errors:
        print(f"FAIL: {len(errors)} issue(s) detected:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    parts = [
        f"keys={total_keys}",
        f"files={len(catalogs)}",
        f"budgets={len(LAYOUT_BUDGETS)}",
        "bom=0",
        "cr=0",
        "forbidden=0",
        "non_cp932_cjk=0",
        "license=OK",
    ]
    if ref_dir is not None:
        parts.append("ref_parity=100%")
    if en_dir is not None:
        parts.append("en_parity=100%")
    print("PASS: " + ", ".join(parts))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify community.lang.ja-jp locale catalogs and manifest."
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to reims-go-lang-ja-jp repository root",
    )
    parser.add_argument(
        "--ref-dir",
        type=Path,
        default=None,
        help="Optional merged reference catalog directory (v0.3.0 + main)",
    )
    parser.add_argument(
        "--en-dir",
        type=Path,
        default=None,
        help="Optional Reims-Go-src/locales/en-US directory for parity and $maxLength checks",
    )
    args = parser.parse_args(argv)
    return verify_repo(args.repo_dir, args.ref_dir, args.en_dir)


if __name__ == "__main__":
    raise SystemExit(main())
