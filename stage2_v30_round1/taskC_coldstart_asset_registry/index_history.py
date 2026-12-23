from pathlib import Path
import json,hashlib,re
root=Path(__file__).resolve().parent.parent
rows=[]
for file in ['new_real_assets/collection_manifest.json','v25_external_30_pool/collection_manifest_v25.json','v27_bline_new_public_companies/source_provenance.json']:
 a=json.loads((root/file).read_text())
 for x in a if isinstance(a,list) else a['accepted_assets']+a['screened_candidates']:
  rows.append(dict(manifest=file,source=x.get('file_url') or x.get('download_url') or x.get('source_url'),sha256=x.get('sha256'),company=x.get('company') or x.get('family_key')))
for folder in ['new_real_assets/raw_verified','v25_external_30_pool/raw_verified','v25_real_multi_asset_search']:
 for p in sorted((root/folder).rglob('*.xlsx')):
  if not re.search('tesla|nvidia|apple|walmart',p.name,re.I):
   rows.append(dict(source=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),company=p.stem))
Path('historical_exclusions.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
