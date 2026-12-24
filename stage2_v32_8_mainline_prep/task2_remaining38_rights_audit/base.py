from pathlib import Path
import csv,os,json,collections
D=Path.cwd().parents[1]
def read(p):return list(csv.DictReader(open(D/p,encoding='utf-8-sig')))
a=read('v32_1_remediation/trackC_registry_and_builder/reconciled_61_families_70_files.csv')
b=read('v32_3_mainline_e2e/p0_2_coldstart_subpool_rights/subpool_rights_22_detailed.csv')
c=read('v32_wave1/taskD_statistics_and_registry/coldstart_license_tiers.csv')
old={r['merged_family_id'] for r in b}
rows=[r for r in a if r['merged_family_id'] not in old and r['is_representative']=='1']
def size(r):return os.path.getsize(D/'v30_taskC_coldstart_asset_registry/sealed_raw_workbooks'/r['filename'])
