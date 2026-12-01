import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from scripts.init_project import initialize, REPO

class InitTests(unittest.TestCase):
    def test_template_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=initialize(Path(tmp)/'论文项目')
            for path in ['AGENTS.md','ARCHITECTURE.md','START_CODEX.md','LICENSE','NOTICE.md','PRIVACY.md','context/outline.md','context/research-facts.md','literature/evidence.json','data/observed/README.md','data/simulated/README.md','output/README.md','review/checklist.md']:
                self.assertTrue((out/path).is_file(),path)
            self.assertEqual({p.parent.name for p in (out/'.agents/skills').glob('*/SKILL.md')},{'thesis-orchestrator','thesis-review','thesis-layout','thesis-literature','thesis-writer'})
            for skill in (out/'.agents/skills').glob('*/SKILL.md'):
                self.assertEqual(skill.read_bytes(),(REPO/skill.relative_to(out)).read_bytes())
            self.assertEqual(json.loads((out/'literature/evidence.json').read_text(encoding='utf-8')),{'sources':[],'claims':[]})
            self.assertFalse((out/'literature/evidence.csv').exists())
            self.assertFalse((out/'baseline').exists())
            self.assertEqual((out/'LICENSE').read_bytes(), (REPO/'LICENSE').read_bytes())
            self.assertEqual((out/'NOTICE.md').read_bytes(), (REPO/'NOTICE.md').read_bytes())
            self.assertFalse(list(out.rglob('*.docx')))
    def test_engine_installed_and_empty_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=initialize(Path(tmp)/'project')
            for name in ('scripts/quality_gate.py','scripts/build_thesis.py','scripts/literature.py','scripts/doctor.py','scripts/intake_docx.py','scripts/literature_catalog.py','scripts/intake_pdf.py','scripts/bibliography.py','BIBLIOGRAPHY.md','literature/references.csl.json','LITERATURE.md','literature/pdf-intake-manifest.json','INTAKE.md','requirements.txt','ENGINE_GUIDE.md','context/document.json','context/layout-profile.json','context/abstract_zh.md','context/abstract_en.md','literature/reference-metadata.json'):
                self.assertTrue((out/name).is_file(),name)
            for name in ('quality_gate.py','build_thesis.py','literature.py','doctor.py','intake_docx.py','literature_catalog.py','intake_pdf.py','bibliography.py'):
                self.assertEqual((out/'scripts'/name).read_bytes(),(REPO/'scripts'/name).read_bytes())
            run=subprocess.run([sys.executable,'-m','scripts.quality_gate','evidence','.','literature/evidence.json','--strict'],cwd=out,capture_output=True,encoding='utf-8',env={**os.environ,'PYTHONIOENCODING':'utf-8'})
            self.assertEqual(run.returncode,1,run.stderr)
            self.assertIn('empty_claim_set',{x['code'] for x in json.loads(run.stdout)['errors']})
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'existing';out.mkdir();marker=out/'keep.txt';marker.write_text('keep')
            with self.assertRaises(FileExistsError):initialize(out)
            self.assertEqual(marker.read_text(),'keep')
    def test_reject_repo_workspace(self):
        with self.assertRaises(ValueError):initialize(REPO/'private-thesis')
    def test_missing_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):initialize(Path(tmp)/'missing'/'project')
    def test_fresh_workspace_independence(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=initialize(Path(tmp)/'a');b=initialize(Path(tmp)/'b')
            (a/'context/outline.md').write_text('private',encoding='utf-8')
            self.assertNotEqual((b/'context/outline.md').read_text(encoding='utf-8'),'private')
            self.assertEqual((b/'context/outline.md').read_bytes(),(REPO/'templates/project/context/outline.md').read_bytes())
