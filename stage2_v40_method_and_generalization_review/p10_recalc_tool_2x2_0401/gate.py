from grader_p10 import *
import box
def residual():
 return [p.name for p in Path('ROOT_proc').glob('[0-9]*/cmdline') if p.exists() and any(v in p.read_bytes() for v in (b'URI_ROOT_tmp/lo_prof',b'URI_ROOT_tmp/p10-lo-')) and p.with_name('comm').read_text().strip() in ['soffice.bin','oosplash','soffice']]
def gate():
 assert __debug__ and not (R/'run_manifest.json').exists()
 prev=R.parent/'p9_overt_masks_latent_0401'
 version=subprocess.check_output(['libreoffice','--version'],text=True).strip()
 assert '7.3.7.2' in version
 fingerprints={}
 for arm,n,fh,ch in [('TAB','all_defects','2ef25a375cae2f4c86cb940c9a843371b18645f113f8516378d44fe4f11b694c','ca90c770079637eea7c4c83ac520592cef2a664f6959090102f488cc1718fe2d'),('T','latent_only','cb70dfb44839e898f68a8f0398d3bb26845098ff696ba755b7f94646834aed9d','9a5ea2e6782c563219f513d1da5add4490a0420384025bdd5c187319d0db43c7')]:
  p=P/f'arm_{arm}.workbook'
  assert p.read_bytes()==(prev/'private'/f'arm_{n}.workbook').read_bytes()
  r=fingerprints[arm]=audit_inputs.report(p)
  assert (r['formula_hash'],r['cell_hash'],r['normal_formulas'],r['normal_cached'],r['watch_cached'])==(fh,ch,2080,0,0)
 assert gold==(prev/'restricted/gold.workbook').read_bytes()
 probes={a+'_'+b:box.probe(a,b=='allow_lo') for a in fingerprints for b in ['no_lo','allow_lo']}
 assert not residual()
 save('probes.json',dict(probes=probes,fingerprints=fingerprints,version=version,residual_processes=0))
 selftest()
 assert not residual()
 save('preflight_audit.json',dict(passed=True,model_calls=0,instruction=json.loads((prev/'preflight_audit.json').read_bytes())['instruction'],hashes={p.stem:sha(p.read_bytes()) for p in P.glob('*.workbook')},selftest_sha256=sha((R/'grader_selftest.json').read_bytes()),freeze={p.name:sha(p.read_bytes()) for p in [*R.glob('*.py'),R/'probes.json',R/'control.json',R/'passwd']}))
 print('ALL GATES PASSED')
if __name__=='__main__':gate()
