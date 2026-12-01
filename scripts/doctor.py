"""Read-only environment diagnostics for a ThesisEngine workspace."""
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path


def find_renderer():
    exe = shutil.which('libreoffice') or shutil.which('soffice')
    if exe:
        return exe
    candidates = []
    if sys.platform == 'darwin':
        candidates.append(Path('/Applications/LibreOffice.app/Contents/MacOS/soffice'))
    elif os.name == 'nt':
        for env in ('ProgramFiles', 'ProgramFiles(x86)'):
            if os.environ.get(env):
                candidates.append(Path(os.environ[env]) / 'LibreOffice/program/soffice.com')
                candidates.append(Path(os.environ[env]) / 'LibreOffice/program/soffice.exe')
    for p in candidates:
        if p.is_file() and os.access(p, os.X_OK):
            return str(p)
    return None


def inspect_environment():
    py = sys.version_info >= (3, 10)
    docx = importlib.util.find_spec('docx') is not None
    pdf = importlib.util.find_spec('fitz') is not None
    renderer = find_renderer()
    return {'python': sys.version.split()[0], 'python_supported': py,
            'python_docx_present': docx, 'pymupdf_present': pdf, 'renderer': renderer,
            'codex_cli_on_path': bool(shutil.which('codex')),
            'structural_review_ready': py, 'render_dependencies_present': bool(py and docx and pdf and renderer),
            'native_skill_loading_verified': False, 'fonts_verified': False,
            'note': 'Presence checks only. Run the synthetic demo for actual rendering; confirm fonts and school template separately. No network or installation performed.'}


def main():
    report = inspect_environment()
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report['render_dependencies_present'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
