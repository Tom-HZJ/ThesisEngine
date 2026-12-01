"""Synthetic 40k-character typesetting stress test, not a writing benchmark."""
import csv, re, tempfile, unittest, shutil, importlib.util
from pathlib import Path
from engine.evidence import FIELDS, review_fingerprint
from test_engine import fixture

@unittest.skipUnless((shutil.which('libreoffice') or shutil.which('soffice')) and importlib.util.find_spec('docx') and importlib.util.find_spec('fitz'),'requires render dependencies')
class LongLayoutTests(unittest.TestCase):
    def test_40k_han_characters(self):
        from engine.layout import deliver
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'project';rows=fixture(root,sections=17);by_id={r['claim_id']:r for r in rows}
            han=0
            for p in sorted((root/'chapters').glob('*.md')):
                out=[]
                for line in p.read_text(encoding='utf-8').splitlines():
                    if line.startswith('## '):
                        number=int(line.split(' ')[1].split('.')[1]);out.append('#'+line if number%2==0 else line);continue
                    if line.startswith('# '):out.append(line);continue
                    text,cid=line.rsplit(' [[C:',1);cid=cid[:-2]
                    text+='本段为人工模拟的机械排版压力测试材料，不代表任何真实实验或科研结论。'*24
                    han+=len(re.findall(r'[\u4e00-\u9fff]',text));row=by_id[cid];row['allowed_claim']=text;row['reviewed_sha256']=review_fingerprint(row);out.append(text+' [[C:'+cid+']]')
                p.write_text('\n'.join(out)+'\n',encoding='utf-8')
            self.assertGreaterEqual(han,40000)
            with (root/'literature/evidence.csv').open('w',encoding='utf-8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
            r=deliver(root,Path(t)/'out');self.assertTrue(r['passed']);self.assertEqual(r['toc_entries'],55)
            print(f'STRESS: {han} Han characters; {r["pages"]} PDF pages; {r["toc_pages"]} TOC pages; {r["toc_entries"]} matched entries; {r["renders"]} renders',flush=True)
