"""Deterministic evidence and rendered-PDF checks; not a substitute for expert review."""
import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path


def norm(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


def result(errors, **metrics):
    return {'passed': not errors, 'errors': errors, 'metrics': metrics,
            'human_review_required': True}


def safe_file(root, name):
    path = (root / name).resolve()
    if Path(name).is_absolute() or root not in path.parents or not path.is_file():
        raise ValueError(f'Unsafe or missing file: {name}')
    return path


def review_fingerprint(claim, source):
    payload = {"claim": {k: v for k, v in claim.items() if k != "review_sha256"}, "source": source}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def evidence(root, ledger, *, strict=False):
    root = Path(root).resolve()
    errors, sources, claims, used = [], {}, {}, set()
    def fail(code, ref=''):
        errors.append({'code': code, 'ref': ref})
    kinds = {'PUBLISHED', 'REFERENCE', 'MEASURED', 'COMPUTED', 'SYNTHETIC'}
    def nonempty(v):
        return isinstance(v, str) and bool(v.strip())
    def valid_id(v):
        return isinstance(v, str) and re.fullmatch(r'[A-Za-z0-9_-]+', v)
    if not isinstance(ledger, dict) or any(not isinstance(ledger.get(k), list) for k in ('sources', 'claims')):
        return result([{'code':'invalid_ledger','ref':''}])
    refs = {}
    if strict:
        try:
            for line in safe_file(root, 'literature/references.txt').read_text(encoding='utf-8').splitlines():
                if not line.strip():
                    continue
                m = re.fullmatch(r'\[(\d+)\]\s+(.+)', line.strip())
                if not m or int(m[1]) < 1 or int(m[1]) in refs:
                    fail('invalid_reference_entry', line[:100])
                else:
                    refs[int(m[1])] = line.strip()
            if set(refs) != set(range(1, len(refs)+1)) or not refs:
                fail('reference_number_sequence')
        except (ValueError, OSError):
            fail('reference_file_unreadable')
    for row in ledger['sources']:
        if not isinstance(row, dict) or not valid_id(row.get('id')):
            fail('invalid_source_id')
            continue
        sid = row['id']
        if sid in sources:
            fail('duplicate_source', sid)
            continue
        sources[sid] = (row, '')
        if not nonempty(row.get('kind')) or row.get('kind') not in kinds or not all(nonempty(row.get(k)) for k in ('scope','locator','file')):
            fail('source_metadata', sid)
        try:
            p = safe_file(root, row['file'])
            data = p.read_bytes()
            if hashlib.sha256(data).hexdigest() != row.get('sha256'):
                fail('source_hash', sid)
            simulated = 'simulated' in p.relative_to(root).parts
            if simulated and row.get('kind') != 'SYNTHETIC':
                fail('simulation_source', sid)
            if strict and (row.get('kind') == 'SYNTHETIC') != p.is_relative_to(root/'data/simulated'):
                fail('simulation_source_location', sid)
            sources[sid] = (row, data.decode('utf-8'))
        except (ValueError, OSError, TypeError, KeyError):
            fail('source_unreadable', sid)
    for row in ledger['claims']:
        if not isinstance(row, dict) or not valid_id(row.get('id')):
            fail('invalid_claim_id')
            continue
        cid = row['id']
        if cid in claims:
            fail('duplicate_claim', cid)
            continue
        claims[cid] = row
        if not all(nonempty(row.get(k)) for k in ('text','scope','chapter','kind')):
            fail('claim_metadata', cid)
            continue
        if row.get('kind') == 'PROPOSED':
            if strict:
                fail('unresolved_claim', cid)
            if '【拟议】' not in row.get('text', ''):
                fail('proposal_label', cid)
            continue
        if row.get('kind') not in kinds:
            fail('unresolved_claim', cid)
            continue
        if row['kind'] == 'SYNTHETIC' and '【模拟】' not in row.get('text', ''):
            fail('simulation_label', cid)
        source = sources.get(row.get('source')) if valid_id(row.get('source')) else None
        if source is None:
            fail('unknown_source', cid)
            continue
        meta, content = source
        if row.get('scope') != meta.get('scope'):
            fail('scope_mismatch', cid)
        if row.get('kind') != meta.get('kind'):
            fail('kind_mismatch', cid)
        if not nonempty(row.get('quote')) or row['quote'] not in content or not nonempty(row.get('locator')):
            fail('quote_not_located', cid)
        if row.get('support') != 'direct' or not isinstance(row.get('reviewer'), str) or not row['reviewer'].strip():
            fail('support_review_missing', cid)
        additional = row.get('additional_evidence', [])
        metas = [meta]
        links = [row]
        if not isinstance(additional, list) or len(additional) > 20:
            fail('invalid_additional_evidence', cid)
            continue
        if additional and not strict:
            fail('multiple_sources_require_strict', cid)
            continue
        seen_sources = {row['source']}
        for link in additional:
            if not isinstance(link, dict) or not valid_id(link.get('source')) or link['source'] in seen_sources:
                fail('invalid_additional_source', cid)
                continue
            seen_sources.add(link['source'])
            other = sources.get(link['source'])
            if other is None:
                fail('unknown_source', cid)
                continue
            other_meta, other_content = other
            metas.append(other_meta)
            links.append(link)
            if link.get('scope') != other_meta.get('scope'):
                fail('scope_mismatch', cid)
            if other_meta.get('kind') != row.get('kind'):
                fail('kind_mismatch', cid)
            if not nonempty(link.get('quote')) or link['quote'] not in other_content or not nonempty(link.get('locator')):
                fail('quote_not_located', cid)
            if link.get('support') != 'direct' or not nonempty(link.get('prohibited_extension')):
                fail('support_review_missing', cid)
        if strict:
            if row.get('review_sha256') != review_fingerprint(row, metas if additional else meta):
                fail('review_fingerprint_mismatch', cid)
            if not nonempty(row.get('prohibited_extension')):
                fail('missing_claim_limits', cid)
            numbers = {int(n) for n in re.findall(r'\[(\d+)\]', row['text'])}
            if not numbers <= refs.keys():
                fail('undefined_reference', cid)
            expected = set()
            for link, record in zip(links, metas):
                n = record.get('reference_number')
                # For a multi-source paragraph, each reviewed source must be anchored
                # to the relevant actual text, with its own citation number.
                if additional:
                    anchor = link.get('supported_text')
                    if not nonempty(anchor) or anchor not in row['text']:
                        fail('source_anchor_missing', cid)
                    elif type(n) is int and n not in {int(x) for x in re.findall(r'\[(\d+)\]', anchor)}:
                        fail('source_anchor_citation_missing', cid)
                if not additional and not numbers and row['kind'] != 'PUBLISHED':
                    continue
                if type(n) is int:
                    expected.add(n)
                    if n not in refs or refs[n] != record.get('reference_entry'):
                        fail('reference_source_mismatch', cid)
                elif numbers or row['kind'] == 'PUBLISHED':
                    fail('reference_source_mismatch', cid)
            if (numbers or row['kind'] == 'PUBLISHED') and numbers != expected:
                fail('reference_source_mismatch', cid)
    unmarked = 0
    paths = sorted((root / 'chapters').glob('*.md'))
    if strict:
        paths += [root / 'context/abstract_zh.md', root / 'context/abstract_en.md']
    for p in paths:
        if p.name == 'README.md':
            continue
        rel = p.relative_to(root).as_posix()
        try:
            safe_file(root, rel)
        except ValueError:
            fail('unsafe_chapter', rel)
            continue
        for line in p.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            if line.lstrip().startswith('#'):
                if strict and (p.parent.name != 'chapters' or '[[claim:' in line or not re.fullmatch(r'#{1,3} \S.*', line)):
                    fail('invalid_heading', rel)
                continue
            hits = re.findall(r'\[\[claim:([A-Za-z0-9_-]+)\]\]', line)
            match = re.fullmatch(r'(.+?)\s*\[\[claim:([A-Za-z0-9_-]+)\]\]\s*', line)
            if not hits and '[[claim:' not in line:
                unmarked += 1
                continue
            if len(hits) != 1 or not match:
                fail('malformed_marker', rel)
                continue
            text, cid = match.groups()
            if cid in used:
                fail('duplicate_marker', cid)
            used.add(cid)
            row = claims.get(cid)
            if row is None:
                fail('unknown_claim', cid)
            elif row.get('chapter') != rel or not nonempty(row.get('text')) or text.strip() != row['text'].strip():
                fail('claim_text_changed', cid)
    for cid in sorted(claims.keys() - used):
        fail('claim_not_in_text', cid)
    if not claims or not used:
        fail('empty_claim_set')
    if strict and unmarked:
        fail('unregistered_prose', str(unmarked))
    if strict and (root/'literature/evidence.csv').is_file():
        fail('ambiguous_legacy_ledger', 'Move old CSV to a backup outside the workspace before strict review.')
    return result(errors, sources=len(sources), claims=len(claims), marked=len(used),
                  unmarked_lines=unmarked, semantic_review='not automated')


def roman(n):
    out = ''
    for value, symbol in [(1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')]:
        q, n = divmod(n, value)
        out += symbol * q
    return out


def layout(pdf, profile):
    import fitz
    errors = []
    def fail(code, ref=''):
        errors.append({'code': code, 'ref': ref})
    heads = [(norm(h['text']), h['level']) for h in profile['headings']]
    front = [norm(t) for t in profile.get('front_titles', ['摘要', 'ABSTRACT'])]
    toc_title = norm(profile.get('toc_title', '目录'))
    cover = profile.get('cover_pages', 1)
    if not heads or heads[0][1] != 1 or len(set(h for h, _ in heads)) != len(heads) or any(not h or l not in (1,2,3) for h,l in heads):
        return result([{'code':'invalid_headings','ref':''}])
    if not isinstance(cover, int) or cover < 0:
        return result([{'code':'invalid_cover_count','ref':''}])
    with fitz.open(pdf) as doc:
        rows, foot = [], []
        for p in doc:
            top = profile.get('header_pt', 80)
            bottom = profile.get('footer_pt', 69)
            if top < 0 or bottom <= 0 or top + bottom >= p.rect.height:
                return result([{'code':'invalid_page_bands','ref':''}])
            rows.append([norm(s) for s in p.get_text(clip=fitz.Rect(0,top,p.rect.width,p.rect.height-bottom)).splitlines() if s.strip()])
            foot.append(norm(p.get_text(clip=fitz.Rect(0,p.rect.height-bottom,p.rect.width,p.rect.height))))
    def locate(text, start=0):
        return [(i,j) for i, lines in enumerate(rows) if i >= start for j,line in enumerate(lines) if line == text]
    if any(not lines for lines in rows[cover:]):
        fail('empty_page')
    if any(foot[:cover]):
        fail('cover_footer')
    if any(re.fullmatch(re.escape(toc_title)+r'[(]?续[)]?', line) for lines in rows for line in lines):
        fail('toc_continuation_title')
    tocs = locate(toc_title, cover)
    if len(tocs) != 1:
        fail('toc_title_count', str(len(tocs)))
    if not tocs:
        return result(errors, pages=len(rows), toc_items=0)
    ti,tj = tocs[0]
    if tj != 0:
        fail('toc_not_page_start')
    beginnings = locate(heads[0][0], ti)
    if not beginnings:
        fail('body_missing')
        return result(errors, pages=len(rows), toc_items=0)
    bi,bj = beginnings[0]
    if bi <= ti or bj != 0:
        fail('body_not_separate')
    previous = cover-1
    for title in front:
        hits = [(i,j) for i,j in locate(title,cover) if i < ti]
        if len(hits) != 1 or hits[0][1] != 0 or hits[0][0] <= previous:
            fail('front_not_separate',title)
        else:
            previous = hits[0][0]
    if foot[cover:bi] != [roman(i) for i in range(1,bi-cover+1)]:
        fail('front_page_numbers')
    if foot[bi:] != [str(i) for i in range(1,len(rows)-bi+1)]:
        fail('body_page_numbers')
    target, major_pages, previous = [], set(), (bi,-1)
    for heading,level in heads:
        hits = [pos for pos in locate(heading,bi) if pos > previous]
        if not hits:
            fail('heading_missing_or_order',heading)
            continue
        i,j = hits[0]
        previous = (i,j)
        target.append((heading,str(i-bi+1)))
        if level == 1:
            if i in major_pages or j != 0:
                fail('chapter_not_separate',heading)
            major_pages.add(i)
    actual = []
    pattern = re.compile(r'(.+?)[.·…]{2,}(\d+)$')
    for i in range(ti,bi):
        for line in rows[i]:
            if line == toc_title:
                continue
            m = pattern.fullmatch(line)
            if not m:
                fail('toc_unparsed_line',line[:100])
            else:
                actual.append(m.groups())
    if actual != target or len(target) != len(heads):
        fail('toc_entries_or_pages', f'{len(actual)}/{len(heads)}')
    if any(pattern.fullmatch(line) for lines in rows[bi:] for line in lines):
        fail('toc_rows_in_body')
    return result(errors,pages=len(rows),toc_items=len(actual),expected_items=len(heads),body_physical_page=bi+1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode',required=True)
    e = sub.add_parser('evidence'); e.add_argument('root',type=Path); e.add_argument('ledger',type=Path); e.add_argument('--strict',action='store_true')
    l = sub.add_parser('layout'); l.add_argument('pdf',type=Path); l.add_argument('profile',type=Path)
    args = parser.parse_args()
    try:
        report = evidence(args.root,json.loads(args.ledger.read_text(encoding='utf-8')),strict=args.strict) if args.mode == 'evidence' else layout(args.pdf,json.loads(args.profile.read_text(encoding='utf-8')))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError, RuntimeError) as exc:
        report = result([{'code':'invalid_input_or_dependency','ref':str(exc)}])
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
