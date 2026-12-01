"""Prepare a blind review packet and aggregate real reviewer records. No model calls."""
import argparse
import hashlib
import itertools
import json
import random
import re
import statistics
import sys
from pathlib import Path

WEIGHTS = {'research': 20, 'literature': 20, 'methods': 15, 'coherence': 15,
           'chinese_writing': 15, 'layout': 10, 'reproducibility': 5}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def ident(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value):
        raise ValueError('Invalid identifier')
    return value


def label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Missing descriptive field')
    return value.strip()


def positive(value):
    if type(value) is not int or value < 1:
        raise ValueError('Expected positive integer')
    return value


def content(root, name):
    p = (root / name).resolve()
    if Path(name).is_absolute() or root not in p.parents or not p.is_file():
        raise ValueError('Missing or unsafe input path')
    data = p.read_bytes()
    if not data or len(data) > 16_000_000:
        raise ValueError('Empty or oversized input')
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare(study_file, out, seed):
    study_file = Path(study_file).resolve(); root = study_file.parent
    study = read_json(study_file); out = Path(out).resolve()
    groups = [ident(x) for x in study['groups']]
    if len(groups) < 2 or len(set(groups)) != len(groups):
        raise ValueError('Need distinct comparison groups')
    model = label(study['model']); budget = positive(study['token_budget'])
    repeats = positive(study['repeats']); reviewers = positive(study['reviews_per_candidate'])
    if reviewers < 2:
        raise ValueError('At least two reviewers required')
    cases = {}
    for row in study['cases']:
        cid = ident(row['id'])
        if cid in cases: raise ValueError('Duplicate case')
        cases[cid] = content(root, row['task_file'])
    if not cases: raise ValueError('No cases')
    expected = set(itertools.product(cases, groups, range(1, repeats+1)))
    runs = {}
    for row in study['runs']:
        k = (ident(row['case']), ident(row['group']), positive(row['repeat']))
        if k not in expected or k in runs: raise ValueError('Unexpected or duplicate run')
        if row['model'] != model or row['token_budget'] != budget:
            raise ValueError('Unmatched model or token budget')
        tokens = positive(row['tokens_used'])
        if tokens > budget: raise ValueError('Run exceeded token budget')
        if row['task_sha256'] != sha(cases[k[0]]): raise ValueError('Task hash mismatch')
        data = content(root, row['output_file']); data.decode('utf-8')
        runs[k] = (data, {'case':k[0], 'group':k[1], 'repeat':k[2], 'author':ident(row['author']),
                          'tokens_used':tokens, 'configuration':label(row['configuration']), 'output_sha256':sha(data)})
    if set(runs) != expected: raise ValueError('Incomplete comparison matrix')
    ordered = sorted(runs); random.Random(seed).shuffle(ordered)
    public = {'rubric':WEIGHTS, 'score_scale':'0-5 integers', 'reviews_per_candidate':reviewers, 'candidates':[]}
    private = {'study':sha(study_file.read_bytes()), 'model':model, 'token_budget':budget,
               'reviews_per_candidate':reviewers, 'groups':groups, 'candidates':{}}
    out.mkdir(parents=False, exist_ok=False)
    (out/'review_packet').mkdir(); (out/'private').mkdir()
    for cid, data in sorted(cases.items()):
        (out/'review_packet'/f'task_{cid}.txt').write_bytes(data)
    for i, key in enumerate(ordered, 1):
        candidate = f'B{i:04d}'; data, meta = runs[key]
        name = candidate+'.md'; (out/'review_packet'/name).write_bytes(data)
        public['candidates'].append({'id':candidate, 'task':key[0], 'file':name, 'sha256':sha(data), 'task_sha256':sha(cases[key[0]])})
        private['candidates'][candidate] = meta
    write_json(out/'review_packet'/'manifest.json', public)
    write_json(out/'review_packet'/'review_template.json', {'reviewer':'replace_me','reviews':[
        {'candidate':c['id'],'output_sha256':c['sha256'],'scores':{k:None for k in WEIGHTS},
         'reasons':{k:'' for k in WEIGHTS},'fatal_findings':[]} for c in public['candidates']]})
    private['manifest_sha256'] = sha((out/'review_packet'/'manifest.json').read_bytes())
    write_json(out/'private'/'key.json', private)
    return {'candidates':len(ordered), 'cases':len(cases), 'groups':len(groups),
            'pending_independent_reviews':len(ordered)*reviewers}


def score(packet, review_files):
    packet = Path(packet).resolve(); mapping = read_json(packet/'private/key.json')
    manifest_path = packet/'review_packet/manifest.json'; manifest = read_json(manifest_path)
    if sha(manifest_path.read_bytes()) != mapping['manifest_sha256']: raise ValueError('Manifest changed')
    private = mapping['candidates']; public = {c['id']:c for c in manifest['candidates']}
    if set(private) != set(public): raise ValueError('Candidate manifest mismatch')
    for cid, row in public.items():
        if sha(content(packet/'review_packet',row['file'])) != private[cid]['output_sha256'] or sha(content(packet/'review_packet',f"task_{row['task']}.txt")) != row['task_sha256']:
            raise ValueError('Candidate or task changed after preparation')
    authors = {r['author'] for r in private.values()}
    panel = set(); collected = {cid:[] for cid in private}
    for path in review_files:
        review = read_json(path); reviewer = ident(review['reviewer'])
        if reviewer in panel or reviewer in authors or reviewer == 'replace_me': raise ValueError('Duplicate reviewer or author reviewing own study')
        panel.add(reviewer); seen = set()
        for row in review['reviews']:
            cid = ident(row['candidate'])
            if cid not in private or cid in seen: raise ValueError('Unknown or duplicate candidate review')
            seen.add(cid)
            if row['output_sha256'] != private[cid]['output_sha256']: raise ValueError('Review hash mismatch')
            scores, reasons = row['scores'], row['reasons']
            if set(scores)!=set(WEIGHTS) or set(reasons)!=set(WEIGHTS): raise ValueError('Incomplete rubric')
            if any(type(v) is not int or not 0<=v<=5 for v in scores.values()): raise ValueError('Invalid score')
            for reason in reasons.values(): label(reason)
            fatal = row['fatal_findings']
            if not isinstance(fatal,list) or any(not isinstance(f,dict) or not label(f.get('locator')) or not label(f.get('reason')) for f in fatal): raise ValueError('Fatal findings need location and reason')
            total = sum(WEIGHTS[k]*scores[k]/5 for k in WEIGHTS)
            collected[cid].append({'reviewer':reviewer,'score':total,'fatal_findings':fatal})
        if seen != set(private): raise ValueError('Each reviewer must review every candidate')
    if len(panel)<mapping['reviews_per_candidate']:
        return {'complete':False,'reviewers':len(panel),'required':mapping['reviews_per_candidate'],'groups':{},'scope':'No comparative result before full review'}
    groups = {}
    for group in mapping['groups']:
        ids = [cid for cid in private if private[cid]['group']==group]
        means = [statistics.mean(r['score'] for r in collected[cid]) for cid in ids]
        flagged = sum(any(r['fatal_findings'] for r in collected[cid]) for cid in ids)
        groups[group] = {'candidates':len(ids),'mean_score':round(statistics.mean(means),2),
                         'fatal_flagged_candidates':flagged,'ranking_eligible':flagged==0}
    return {'complete':True,'reviewers':len(panel),'groups':groups,'candidate_reviews':collected,
            'scope':'Reviewer-declared judgments; identities, independence, budgets and anonymity not automatically verified. Any fatal flag requires adjudication. No automatic winner.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__); sub=parser.add_subparsers(dest='mode',required=True)
    p=sub.add_parser('prepare');p.add_argument('study',type=Path);p.add_argument('out',type=Path);p.add_argument('--seed',type=int,required=True)
    s=sub.add_parser('score');s.add_argument('packet',type=Path);s.add_argument('reviews',type=Path,nargs='+')
    args=parser.parse_args()
    try:
        report=prepare(args.study,args.out,args.seed) if args.mode=='prepare' else score(args.packet,args.reviews)
        print(json.dumps(report,ensure_ascii=True,indent=2));return 0 if report.get('complete',True) else 1
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=True),file=sys.stderr);return 2


if __name__=='__main__': raise SystemExit(main())
