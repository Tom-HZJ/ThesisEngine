"""Initialize an isolated thesis workspace without overwriting existing files."""
from __future__ import annotations
import argparse
import shutil
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

def initialize(destination: Path, repo: Path = REPO) -> Path:
    repo = repo.resolve()
    destination = destination.expanduser().resolve()
    if destination == repo or repo in destination.parents:
        raise ValueError('论文工作区必须位于源码仓库之外。')
    if destination.exists():
        raise FileExistsError(f'目标已存在，不覆盖：{destination}')
    if not destination.parent.is_dir():
        raise FileNotFoundError(f'请先创建父目录：{destination.parent}')
    with tempfile.TemporaryDirectory(prefix='.thesis-init-', dir=destination.parent) as temp:
        stage = Path(temp) / 'project'
        shutil.copytree(repo / 'templates/project', stage)
        shutil.copytree(repo / '.agents/skills', stage / '.agents/skills')
        (stage / 'scripts').mkdir()
        for name in ('quality_gate.py', 'build_thesis.py', 'literature.py', 'doctor.py', 'intake_docx.py', 'literature_catalog.py', 'intake_pdf.py', 'bibliography.py'):
            shutil.copy2(repo / 'scripts' / name, stage / 'scripts' / name)
        shutil.copy2(repo / 'requirements.txt', stage / 'requirements.txt')
        shutil.copy2(repo / 'docs/ENGINE_GUIDE.md', stage / 'ENGINE_GUIDE.md')
        shutil.copy2(repo / 'docs/INTAKE.md', stage / 'INTAKE.md')
        shutil.copy2(repo / 'docs/LITERATURE.md', stage / 'LITERATURE.md')
        shutil.copy2(repo / 'docs/BIBLIOGRAPHY.md', stage / 'BIBLIOGRAPHY.md')
        (stage / 'intake').mkdir()
        shutil.copy2(repo / 'docs/PRIVACY.md', stage / 'PRIVACY.md')
        for name in ('ARCHITECTURE.md', 'START_CODEX.md', 'LICENSE', 'NOTICE.md'):
            shutil.copy2(repo / name, stage / name)
        # mkdir is exclusive even if another process creates the target after our check.
        destination.mkdir(exist_ok=False)
        try:
            shutil.copytree(stage, destination, dirs_exist_ok=True)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return destination

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        print(initialize(args.destination))
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{exc}\n')
