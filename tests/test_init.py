import csv
import tempfile
import unittest
from pathlib import Path
from scripts.init_project import initialize, REPO

class InitTests(unittest.TestCase):
    def test_template_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = initialize(Path(tmp) / '论文项目')
            for path in ['AGENTS.md','ARCHITECTURE.md','START_CODEX.md','context/outline.md','context/research-facts.md','literature/evidence.csv','data/observed/README.md','data/simulated/README.md','output/README.md','review/checklist.md']:
                self.assertTrue((out/path).is_file(), path)
            self.assertEqual({p.parent.name for p in (out/'.agents/skills').glob('*/SKILL.md')}, {'thesis-orchestrator','thesis-review','thesis-layout'})
            for skill in (out/'.agents/skills').glob('*/SKILL.md'):
                self.assertEqual(skill.read_bytes(), (REPO/skill.relative_to(out)).read_bytes())
            with (out/'literature/evidence.csv').open(encoding='utf-8', newline='') as f:
                self.assertEqual(len(list(csv.reader(f))),1)
            self.assertFalse((out/'baseline').exists())
            self.assertFalse(list(out.rglob('*.docx')))
    def test_engine_installed(self):
        from engine.evidence import FIELDS
        with tempfile.TemporaryDirectory() as tmp:
            out = initialize(Path(tmp) / 'project')
            for name in ('engine/evidence.py','engine/layout.py','requirements.txt','ENGINE_GUIDE.md','context/layout.json','context/abstract_zh.md','context/abstract_en.md'):
                self.assertTrue((out/name).is_file(), name)
            for name in ('engine/evidence.py','engine/layout.py'):
                self.assertEqual((out/name).read_bytes(), (REPO/name).read_bytes())
            with (out/'literature/evidence.csv').open(encoding='utf-8',newline='') as f:
                self.assertEqual(next(csv.reader(f)),FIELDS)
            self.assertFalse((out/'engine/__pycache__').exists())
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'existing'; out.mkdir(); marker=out/'keep.txt'; marker.write_text('keep')
            with self.assertRaises(FileExistsError): initialize(out)
            self.assertEqual(marker.read_text(),'keep')
    def test_reject_repo_workspace(self):
        with self.assertRaises(ValueError): initialize(REPO/'private-thesis')
    def test_missing_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError): initialize(Path(tmp)/'missing'/'project')
    def test_fresh_workspace_independence(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=initialize(Path(tmp)/'a'); b=initialize(Path(tmp)/'b')
            (a/'context/outline.md').write_text('private', encoding='utf-8')
            self.assertNotEqual((b/'context/outline.md').read_text(encoding='utf-8'),'private')
            self.assertEqual((b/'context/outline.md').read_bytes(), (REPO/'templates/project/context/outline.md').read_bytes())
