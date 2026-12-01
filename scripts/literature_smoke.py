"""Optional live Crossref check using a known public DOI; never use a private project."""
import json
from scripts.literature import verify


def main():
    ref={'number':1,'doi':'10.1038/s41598-023-50757-2','title':'Climatic comparison of surface urban heat island using satellite remote sensing in Tehran and suburbs','first_author':'Zargari','year':2024}
    report=verify([ref]); print(json.dumps(report,ensure_ascii=True,indent=2))
    row=report['entries'][0]
    # The publisher reports a correction. Matching metadata can coexist with an update warning.
    return 0 if row['status'] in ('METADATA_MATCH','UPDATE_REVIEW_REQUIRED') and all(row.get('checks',{}).values()) and len(row.get('checks',{}))==4 else 1


if __name__=='__main__':
    raise SystemExit(main())
