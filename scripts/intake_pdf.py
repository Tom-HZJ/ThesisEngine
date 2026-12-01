"""Import user-supplied PDFs locally; report identity signals, never approve claims."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

from scripts.literature_catalog import canonical, optional_doi, validate_reference

MAX_BYTES = 50 * 1024 * 1024
MAX_BATCH_BYTES = 500 * 1024 * 1024
DOI_PATTERN = re.compile(r"\b10\.\d{4,9}/[A-Za-z0-9._;()/:\-]+", re.I)


def doi_signals(text):
    found = set()
    for match in DOI_PATTERN.finditer(text or ""):
        d = optional_doi(match.group().rstrip(".,;"))
        if d:
            found.add(d)
    return sorted(found)


def inspect_pdf(path, reference):
    import fitz
    p = Path(path)
    if p.suffix.lower() != ".pdf" or not p.is_file() or p.stat().st_size > MAX_BYTES:
        raise ValueError("expected a PDF file up to 50 MiB")
    with p.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or b"%PDF-" not in data[:1024]:
        raise ValueError("invalid PDF header or size")
    digest = hashlib.sha256(data).hexdigest()
    with fitz.open(stream=data, filetype="pdf") as doc:
        if doc.needs_pass or not 1 <= doc.page_count <= 2000:
            raise ValueError("encrypted or unsupported PDF page count")
        metadata_title = (doc.metadata or {}).get("title") or ""
        # Do not follow links, execute actions, or inspect embedded attachments.
        # First-page text is a signal only: references can also contain a DOI.
        page_text = doc[0].get_text(sort=True)[:12000]
        pages = doc.page_count
    expected = canonical(reference["title"])
    title_metadata_match = bool(expected and canonical(metadata_title) == expected)
    # Page text may line-wrap the title. Keep symbols and punctuation.
    title_first_page_match = bool(expected and expected in canonical(page_text))
    doi_candidates = doi_signals(page_text)
    expected_doi = reference.get("doi")
    doi_on_page = bool(expected_doi and expected_doi in doi_candidates)
    title_match = title_metadata_match or title_first_page_match
    if title_match and expected_doi and doi_on_page:
        association = "IDENTITY_CANDIDATE"
    elif title_match:
        association = "TITLE_MATCH_ONLY"
    else:
        association = "MANUAL_REVIEW_REQUIRED"
    return data, {
        "sha256": digest, "pages": pages, "bytes": len(data),
        "metadata_title": metadata_title, "title_metadata_match": title_metadata_match,
        "title_first_page_match": title_first_page_match,
        "first_page_doi_candidates": doi_candidates, "expected_doi_seen": doi_on_page,
        "association_status": association, "fulltext_status": "FULLTEXT_AVAILABLE",
        "read_completed": False, "citation_reviewed": False,
        "manual_identity_review_required": True, "scanned_or_no_first_page_text": not bool(page_text.strip()),
    }


def intake(manifest, output):
    manifest = Path(manifest).resolve()
    output = Path(output).expanduser().resolve()
    if output.exists() or not output.parent.is_dir():
        raise ValueError("output must be a new directory with existing parent")
    items = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(items, list) or not 1 <= len(items) <= 100:
        raise ValueError("manifest must contain 1-100 items")
    numbers, hashes, report, total = set(), set(), [], 0
    with tempfile.TemporaryDirectory(prefix=".pdf-intake-", dir=output.parent) as tmp:
        stage = Path(tmp)/"delivery"; stage.mkdir()
        for item in items:
            ref = validate_reference(item["reference"])
            n = ref["number"]
            if n in numbers:
                raise ValueError("duplicate reference number")
            numbers.add(n)
            src = (manifest.parent / item["file"]).resolve()
            data, row = inspect_pdf(src, ref)
            total += len(data)
            if total > MAX_BATCH_BYTES:
                raise ValueError("batch exceeds 500 MiB")
            if row['sha256'] in hashes:
                raise ValueError("same PDF assigned to multiple references; review manifest")
            hashes.add(row['sha256'])
            target = f"ref-{n:04d}.pdf"
            (stage/target).write_bytes(data)
            report.append({"reference": ref, "local_file": target, **row})
        result = {"items": report, "source_files_modified": False, "network_used": False,
                  "semantic_support_verified": False, "manual_review_required": True}
        (stage/"intake-report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        output.mkdir(exist_ok=False)
        try:
            shutil.copytree(stage, output, dirs_exist_ok=True)
        except BaseException:
            shutil.rmtree(output)
            raise
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path); p.add_argument("output", type=Path)
    args = p.parse_args()
    try:
        report = intake(args.manifest, args.output)
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError) as exc:
        print(json.dumps({"error": str(exc), "completed": False}, ensure_ascii=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
