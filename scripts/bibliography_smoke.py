"""Exercise pinned CSL styles using independent public urban climate metadata."""
import json
from pathlib import Path
import tempfile
from scripts.bibliography import preview

def main():
    source=Path(__file__).resolve().parents[1]/'benchmarks/public-urban-climate/references.csl.json'
    records=json.loads(source.read_text(encoding='utf-8'))
    records.append({"id":"synthetic_thesis","type":"thesis","title":"合成学位论文著录测试（非真实文献）","author":[{"literal":"测试作者"}],"issued":{"date-parts":[[2025]]},"publisher":"合成学位授予单位","publisher-place":"测试城市","language":"zh-CN"})
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);path=tmp/'metadata.json';path.write_text(json.dumps(records,ensure_ascii=False),encoding='utf-8')
        for standard in ('2015','2025'):
            report=preview(path,tmp/standard,standard)
            lines=[r['entry'] for r in report['mapping']]
            assert len(lines)==4 and '2022' in lines[0] and '219' in lines[0], lines
            assert '2024' in lines[1] and '643' in lines[1], lines
            assert '5282' in lines[2], lines
            assert '合成学位论文著录测试' in lines[3] and '[D]' in lines[3],lines
            print(json.dumps({"standard":standard,"entries":lines,"style":report['style']},ensure_ascii=False))
    return 0
if __name__=='__main__':
    raise SystemExit(main())
