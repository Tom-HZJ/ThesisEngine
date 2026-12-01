# ThesisEngine

Chinese graduate research and writing workflow, public development preview v0.3.1-dev. Three project-level skills, isolated workspaces, an executable evidence contract and a plain-text DOCX/PDF builder with rendered TOC checks.

Python 3.10+, Git, and (for rendering) LibreOffice and CJK fonts. Run `python scripts/init_project.py ../my-thesis`, then open the workspace in Codex and follow START_CODEX.md and ENGINE_GUIDE.md. Install dependencies with `python -m pip install -r requirements.txt`; after actual review of evidence, run `python -m engine.evidence .` and `python -m engine.layout . output/draft-01`.

23 local regression tests passed, including a synthetic 42,735 Han character typesetting stress fixture. This is not a thesis quality or native Codex validation. No automated source semantic verification, figures/tables/equations, full school compliance, or Word/WPS rendering guarantee. No case materials published. Licensing remains pending. See docs/TEST_REPORT.md and docs/UPSTREAM_REVIEW.md.
