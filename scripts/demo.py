"""Create a clearly synthetic demo in a new private workspace; optionally render it."""
import argparse
import hashlib
import json
from pathlib import Path

from scripts.init_project import initialize
from scripts.quality_gate import review_fingerprint


def make_demo(destination):
    root = initialize(Path(destination))
    def write(name, data):
        (root/name).write_text(data, encoding='utf-8')
    source_path = 'data/simulated/demo.txt'
    text = 'Synthetic demonstration: no experiments were performed. This text is a software test fixture.'
    write(source_path, text)
    source = {'id':'DEMO_SOURCE','file':source_path,'kind':'SYNTHETIC','scope':'software demo',
              'locator':'line 1','sha256':hashlib.sha256((root/source_path).read_bytes()).hexdigest(),
              'reference_number':1,'reference_entry':'[1] ThesisEngine 人工构造演示材料（非学术文献）。'}
    claims, heads = [], []
    def paragraph(path, body):
        cid = f'DEMO_{len(claims)+1:03}'
        row = {'id':cid,'chapter':path,'text':body,'source':source['id'],'kind':'SYNTHETIC','scope':source['scope'],
               'locator':'line 1','quote':text,'support':'direct','reviewer':'synthetic fixture author (not a research reviewer)',
               'prohibited_extension':'Software demo only; no actual academic or scientific finding.'}
        row['review_sha256'] = review_fingerprint(row,source)
        claims.append(row)
        return body + ' [[claim:' + cid + ']]\n'
    for name, body in [('context/abstract_zh.md','【模拟】本文件仅用于验证论文生成流程，未开展真实科研实验。'),
                       ('context/abstract_en.md','【模拟】This is a software demonstration, not a research result.')]:
        write(name, paragraph(name,body))
    for i in range(1,4):
        path=f'chapters/{i:02}.md'; heading=f'第{i}章 软件流程演示'
        heads.append({'text':heading,'level':1}); body='# '+heading+'\n'
        body+=paragraph(path,'【模拟】本章用于验证章节独立分页及证据登记机制。[1]')
        for k in range(1,18):
            heading=f'{i}.{k} 目录与证据测试'; heads.append({'text':heading,'level':2})
            body+='## '+heading+'\n'+paragraph(path,'【模拟】本段为人工构造的测试内容，仅用于检查排版与证据关联。')
        write(path,body)
    heads.append({'text':'参考文献','level':1})
    profile={'cover_pages':1,'front_titles':['摘要','ABSTRACT'],'toc_title':'目录','header_pt':80,'footer_pt':69,'headings':heads}
    for name, value in [('context/document.json',{'title':'ThesisEngine 科研写作流程演示（模拟）'}),
                        ('context/layout-profile.json',profile),('literature/evidence.json',{'sources':[source],'claims':claims})]:
        write(name,json.dumps(value,ensure_ascii=False,indent=2)+'\n')
    write('literature/references.txt',source['reference_entry']+'\n')
    write('context/research-facts.md','# 软件演示\n全部内容为模拟，不是正式论文或真实科研成果。\n')
    write('context/outline.md','# 模拟确认目录\n'+'\n'.join('#'*(h['level']+1)+' '+h['text'] for h in heads)+'\n')
    return root


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path); parser.add_argument('--render',action='store_true'); args=parser.parse_args()
    try:
        root=make_demo(args.destination)
        print(f'Synthetic demo created: {root}')
        if args.render:
            from scripts.build_thesis import build
            print(json.dumps(build(root,root/'output/demo'),ensure_ascii=True,indent=2))
    except Exception as exc:
        parser.exit(1,f'Demo failed: {exc}\n')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
