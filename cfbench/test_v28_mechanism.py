"""Offline, per-case semantic and structural acceptance tests for v28."""
from pathlib import Path
import json
import shutil, zipfile
import pytest
from openpyxl import load_workbook
from docx import Document
from pptx import Presentation
from .v28_mechanism import (ROOT, build, upgrade_m5, m4_graph, score_m4,
    apply_m4, derive_m5_from_evidence, apply_m5, score_m5, package_check, score_m4_values)

@pytest.fixture(scope='module')
def data():
    build(ROOT); upgrade_m5(ROOT); return ROOT

def outxlsx(base,name):
    p=Path(base)/'output'/name; p.parent.mkdir(parents=True,exist_ok=True); return p

def make_m5_baseline(case,directory):
    d=Path(directory);d.mkdir(parents=True,exist_ok=True);src=case/'public/input'
    shutil.copy2(src/'access.xlsx',d/'access.xlsx');shutil.copy2(src/'review.pptx',d/'review.pptx')
    doc=Document();doc.add_heading('Decision reconciliation baseline',0);doc.add_paragraph('No approved records have been synchronized.')
    table=doc.add_table(rows=1,cols=9)
    for i,h in enumerate(('Change ID','Project','Venue','Batch','Field','Old value','New value','Approver','Effective date')):table.rows[0].cells[i].text=h
    doc.save(d/'decision_log.docx')

def test_all_eight_public_private_case_contracts(data):
    cases=list(data.glob('m*_v2_*')); assert len(cases)==8
    for case in cases:
      assert (case/'public/TASK.md').stat().st_size>500
      assert (case/'private/reference.json').exists()
      assert not (case/'public/private').exists()
    for arm in ('A','B'):
      m4=data/f'm4_v2_typical_{arm}'; diff=json.loads((m4/'private/formula_delta_from_healthy.json').read_text()); assert diff['difference_count']==3 and all(x['error_type']=='M4_CROSSREF' for x in diff['differences'])
      sheets={x['sheet'] for x in diff['differences']}
      assert sheets==({'Alpha'} if arm=='A' else {'Alpha','Beta','Delta'})
    m4_tasks={(c/'public/TASK.md').read_text() for c in data.glob('m4_v2_*')};assert len(m4_tasks)==1;task_a=next(iter(m4_tasks))
    m5_tasks={(c/'public/TASK.md').read_text() for c in data.glob('m5_v2_*')};assert len(m5_tasks)==1
    task_b=(data/'m4_v2_typical_B/public/TASK.md').read_text();assert task_a==task_b
    for leak in ('arm A','arm B','Alpha','Beta','Gamma','Facts column E','three incorrect','three errors'):
      assert leak.lower() not in task_a.lower()

def test_m4_per_case_business_failure_gold_equivalence_mutation(data,tmp_path):
    import time
    result=[]
    for case in sorted(data.glob('m4_v2_*')):
      started=time.perf_counter();src=case/'public/input/mechanism.xlsx';assert score_m4(src,case)=='M4_CROSSREF'
      wrong=tmp_path/'wrong'/'mechanism.xlsx';wrong.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,wrong);assert score_m4(wrong,case)=='PATH'
      graph=m4_graph(src);assert graph['acyclic'] and graph['depth']>=4 and graph['summary_reachable_branch_count']>=3
      gold=outxlsx(tmp_path/case.name,'mechanism.xlsx');apply_m4(case,gold);assert score_m4(gold,case)=='PASS'
      eq=outxlsx(tmp_path/(case.name+'_eq'),'mechanism.xlsx');w=load_workbook(gold)
      # True equivalent rewrites: INDEX/MATCH becomes conditional SUMIFS; branch SUMIFS becomes SUMPRODUCT.
      w['Facts']['F2']='=IF(E2="exception",SUMIFS(Policy!$F$2:$F$5,Policy!$A$2:$A$5,B2),IF(E2="trial",SUMIFS(Policy!$E$2:$E$5,Policy!$A$2:$A$5,B2),SUMIFS(Policy!$D$2:$D$5,Policy!$A$2:$A$5,B2)))'
      last=w['Facts'].max_row;w['Alpha']['B2']=f'=SUMPRODUCT((Facts!$B$2:$B${last}=$D$2)*(Facts!$C$2:$C${last}=A2)*Facts!$G$2:$G${last})';w.save(eq)
      assert score_m4(eq,case)=='PASS'
      hard=outxlsx(tmp_path/(case.name+'_hard'),'mechanism.xlsx');w=load_workbook(gold);w['Facts']['F2']='=0.99';w.save(hard);assert score_m4(hard,case)=='M4_HARDCODE'
      blank=outxlsx(tmp_path/(case.name+'_blank'),'mechanism.xlsx');w=load_workbook(gold);w['Facts']['F2']=None;w.save(blank);assert score_m4(blank,case)=='M4_BRANCH_FORMULA'
      dep=outxlsx(tmp_path/(case.name+'_dep'),'mechanism.xlsx');w=load_workbook(gold);w['Facts']['G2']='=D3*(1-F2)';w.save(dep);assert score_m4(dep,case)=='M4_CROSSREF'
      # Undo just the dependency mutation; the restored output passes again.
      w['Facts']['G2']='=D2*(1-F2)';fixed=outxlsx(tmp_path/(case.name+'_fixed'),'mechanism.xlsx');w.save(fixed);assert score_m4(fixed,case)=='PASS'
      trunc=outxlsx(tmp_path/(case.name+'_trunc'),'mechanism.xlsx');trunc.write_bytes(src.read_bytes()[:100]);assert score_m4(trunc,case)=='PACKAGE'
      chart=outxlsx(tmp_path/(case.name+'_chart'),'mechanism.xlsx');w=load_workbook(gold);w['Summary']._charts=[];w.save(chart);assert score_m4(chart,case)=='PROTECTED'
      names=outxlsx(tmp_path/(case.name+'_names'),'mechanism.xlsx');w=load_workbook(gold);w.defined_names.clear();w.save(names);assert score_m4(names,case)=='PROTECTED'
      proof=case/'private/validation';proof.mkdir(parents=True,exist_ok=True)
      shutil.copy2(chart,proof/'chart_mutation.xlsx');shutil.copy2(names,proof/'defined_name_mutation.xlsx')
      shutil.copy2(gold,proof/'gold.xlsx');shutil.copy2(eq,proof/'dynamic_equivalent.xlsx');shutil.copy2(hard,proof/'single_hardcode.xlsx');shutil.copy2(dep,proof/'single_wrong_dependency.xlsx');shutil.copy2(fixed,proof/'inverse_repaired.xlsx')
      result.append({'case_id':case.name,'original':'M4_CROSSREF','gold':'PASS','dynamic_equivalent':'PASS','hardcode':'M4_HARDCODE','wrong_dependency':'M4_CROSSREF','inverse':'PASS','wrong_dir':'PATH','truncated':'PACKAGE','chart_mutation':'PROTECTED','defined_name_mutation':'PROTECTED','elapsed_seconds':round(time.perf_counter()-started,4)})
    (data.parent/'v28_m4_case_acceptance.json').write_text(json.dumps(result,indent=2)+'\n')

def test_m5_full_input_baseline_business_failure_paths_and_outputs(data,tmp_path):
    import time
    result=[]
    for case in sorted(data.glob('m5_v2_*')):
      started=time.perf_counter();decisions,code=derive_m5_from_evidence(case);assert code=='PASS' and decisions
      counts={f:sum(v['field']==f for v in decisions.values()) for f in ('date','capacity')};assert counts['date']==counts['capacity'] and len(decisions)==len(set(decisions))
      if case.name.endswith('_A'):assert len(decisions)==(6 if 'typical' in case.name else 8) and all(sum(v['project']==pr for v in decisions.values()) in (0,2) for pr in {v['project'] for v in decisions.values()}|{f'P{i:02}' for i in range(1,9)})
      else:assert len(decisions)==4 and counts=={'date':2,'capacity':2}
      baseline=tmp_path/case.name/'input';make_m5_baseline(case,baseline);assert score_m5(case,baseline)=='M5_PARTIAL'
      assert score_m5(case,tmp_path/case.name/'wrong')=='PATH'
      out=tmp_path/case.name/'output';apply_m5(case,out);assert score_m5(case,out)=='PASS'
      eq=tmp_path/(case.name+'_eq')/'output';shutil.copytree(out,eq);p=eq/'decision_log.docx';doc=Document(p);doc.paragraphs[0].text='Facilities decision reconciliation';doc.save(p);assert score_m5(case,eq)=='PASS'
      bad=tmp_path/(case.name+'_bad')/'output';shutil.copytree(out,bad);w=load_workbook(bad/'access.xlsx');w['Register']['F2']='corrupt';w.save(bad/'access.xlsx');assert score_m5(case,bad)=='M5_LOG'
      partial=tmp_path/(case.name+'_partial')/'output';shutil.copytree(out,partial);w=load_workbook(partial/'access.xlsx');w['Register']['I2']=None;w.save(partial/'access.xlsx');assert score_m5(case,partial)=='M5_PARTIAL'
      pptbad=tmp_path/(case.name+'_ppt_mismatch')/'output';shutil.copytree(out,pptbad);prs=Presentation(pptbad/'review.pptx');prs.slides[0].notes_slide.notes_text_frame.text='Preserve these notes and native chart objects.';prs.save(pptbad/'review.pptx');assert score_m5(case,pptbad)=='M5_LOG';shutil.copy2(out/'review.pptx',pptbad/'review.pptx');assert score_m5(case,pptbad)=='PASS'
      docbad=tmp_path/(case.name+'_doc_mismatch')/'output';shutil.copytree(out,docbad);doc=Document(docbad/'decision_log.docx');doc.tables[0].rows[1].cells[6].text='incorrect';doc.save(docbad/'decision_log.docx');assert score_m5(case,docbad)=='M5_LOG';shutil.copy2(out/'decision_log.docx',docbad/'decision_log.docx');assert score_m5(case,docbad)=='PASS'
      if case.name.endswith('_B'):
        nooverride=tmp_path/(case.name+'_no_correction')/'output';shutil.copytree(out,nooverride);w=load_workbook(nooverride/'access.xlsx');reg=w['Register']
        for rr in range(2,reg.max_row+1):
          if reg.cell(rr,2).value=='P04-C':reg.cell(rr,6).value=reg.cell(rr,7).value;reg.cell(rr,9).value=None
        w.save(nooverride/'access.xlsx');assert score_m5(case,nooverride)=='M5_PARTIAL';shutil.copytree(nooverride,case/'private/validation/unapplied_override_mutation',dirs_exist_ok=True);shutil.copy2(out/'access.xlsx',nooverride/'access.xlsx');assert score_m5(case,nooverride)=='PASS'
      inverse=tmp_path/(case.name+'_inverse')/'output';shutil.copytree(out,inverse);shutil.copy2(out/'access.xlsx',inverse/'access.xlsx');assert score_m5(case,inverse)=='PASS'
      trunc=tmp_path/(case.name+'_trunc')/'output';shutil.copytree(out,trunc);(trunc/'access.xlsx').write_bytes((trunc/'access.xlsx').read_bytes()[:100]);assert score_m5(case,trunc)=='PACKAGE'
      scope=tmp_path/(case.name+'_scope')/'output';shutil.copytree(out,scope);w=load_workbook(scope/'access.xlsx');w['Register']['C2']='V99';w.save(scope/'access.xlsx');assert score_m5(case,scope)=='M5_SCOPE'
      alt_case=tmp_path/(case.name+'_effective_case');shutil.copytree(case,alt_case);w=load_workbook(alt_case/'public/input/access.xlsx');w['Register']['H2']='2027-12-31';w.save(alt_case/'public/input/access.xlsx');effective=tmp_path/(case.name+'_effective')/'output';apply_m5(alt_case,effective);assert score_m5(alt_case,effective)=='PASS';assert load_workbook(effective/'access.xlsx',data_only=True)['Audit history']['I2'].value=='2027-12-31'
      chart=tmp_path/(case.name+'_chart')/'output';shutil.copytree(out,chart);w=load_workbook(chart/'access.xlsx');w.active._charts=[];w.save(chart/'access.xlsx');assert score_m5(case,chart)=='PROTECTED'
      names=tmp_path/(case.name+'_names')/'output';shutil.copytree(out,names);w=load_workbook(names/'access.xlsx');w.defined_names.clear();w.save(names/'access.xlsx');assert score_m5(case,names)=='PROTECTED'
      notes=tmp_path/(case.name+'_notes')/'output';shutil.copytree(out,notes);prs=Presentation(notes/'review.pptx');prs.slides[0].notes_slide.notes_text_frame.text='removed';prs.save(notes/'review.pptx');assert score_m5(case,notes)=='PROTECTED'
      proof=case/'private/validation';proof.mkdir(parents=True,exist_ok=True)
      shutil.copytree(baseline,proof/'input_baseline',dirs_exist_ok=True);shutil.copytree(out,proof/'gold_output',dirs_exist_ok=True);shutil.copytree(eq,proof/'dynamic_equivalent',dirs_exist_ok=True);shutil.copytree(bad,proof/'single_log_error',dirs_exist_ok=True);shutil.copytree(inverse,proof/'inverse_repaired',dirs_exist_ok=True)
      for label,folder in [('ppt_sync_mutation',pptbad),('docx_sync_mutation',docbad),('missing_item_mutation',partial),('chart_mutation',chart),('defined_name_mutation',names),('scope_key_mutation',scope),('effective_date_variant',effective),('notes_mutation',notes),('truncated_package',trunc)]:shutil.copytree(folder,proof/label,dirs_exist_ok=True)
      if case.name.endswith('_B'):shutil.copytree(nooverride,proof/'unapplied_override_mutation',dirs_exist_ok=True)
      result.append({'case_id':case.name,'approved_count':len(decisions),'field_balance':counts,'original_baseline':'M5_PARTIAL','gold':'PASS','dynamic_equivalent':'PASS','single_log_error':'M5_LOG','inverse':'PASS','wrong_dir':'PATH','truncated':'PACKAGE','chart_mutation':'PROTECTED','defined_name_mutation':'PROTECTED','notes_mutation':'PROTECTED','scope_key_mutation':'M5_SCOPE','effective_date_from_register':'PASS','ppt_single_file_sync':'M5_LOG then PASS','docx_single_file_sync':'M5_LOG then PASS','postdated_override_not_applied':'M5_PARTIAL then PASS','elapsed_seconds':round(time.perf_counter()-started,4)})
    (data.parent/'v28_m5_case_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')

def test_m4_policy_scope_date_exception_and_inverse(data,tmp_path):
    case=data/'m4_v2_typical_A';gold=outxlsx(tmp_path/'base','mechanism.xlsx');apply_m4(case,gold);assert score_m4(gold,case)=='PASS'
    for name,cell,value,code in [('date','B2','2028-01-01','M4_POLICY_DATE'),('scope','G2','trial only','M4_POLICY_SCOPE')]:
      p=outxlsx(tmp_path/name,'mechanism.xlsx');w=load_workbook(gold);w['Policy'][cell]=value;w.save(p);assert score_m4(p,case)==code
    p=outxlsx(tmp_path/'exception','mechanism.xlsx');w=load_workbook(gold);w['Facts']['F4']='=INDEX(Policy!$D$2:$D$5,MATCH(B4,Policy!$A$2:$A$5,0))';w.save(p);assert score_m4(p,case)=='M4_EXCEPTION'
    p=outxlsx(tmp_path/'summary','mechanism.xlsx');w=load_workbook(gold);w['Summary']['B2']='=0';w.save(p);assert score_m4(p,case)=='M4_SUMMARY'
    p=outxlsx(tmp_path/'chart','mechanism.xlsx');w=load_workbook(gold);w['Summary']._charts=[];w.save(p);assert score_m4(p,case)=='PROTECTED'
    assert score_m4(gold,case)=='PASS'

def test_m5_document_evidence_single_error_codes_and_inverse(data):
    case=data/'m5_v2_typical_B';inp=case/'public/input';names=('request_memo.docx','approval_record.docx','correspondence_extract.docx');original={n:(inp/n).read_bytes() for n in names}
    try:
      request=Document(inp/names[0]);request.paragraphs[1].text=request.paragraphs[1].text.replace('2027-01-05','2027-02-05');request.save(inp/names[0]);assert derive_m5_from_evidence(case)[1]=='M5_DATE';(inp/names[0]).write_bytes(original[names[0]])
      request=Document(inp/names[0]);request.paragraphs[3].text=request.paragraphs[3].text.replace('160 places','1 places');request.save(inp/names[0]);assert derive_m5_from_evidence(case)[1]=='M5_CAPACITY';(inp/names[0]).write_bytes(original[names[0]])
      corr=Document(inp/names[2]);corr.paragraphs[-1].text='Correction note is missing its authorized replacement language.';corr.save(inp/names[2]);assert derive_m5_from_evidence(case)[1]=='M5_CONFLICT';(inp/names[2]).write_bytes(original[names[2]])
      corr=Document(inp/names[2]);corr.paragraphs[-1].text=corr.paragraphs[-1].text.replace('P03 date','P99 date');corr.save(inp/names[2]);assert derive_m5_from_evidence(case)[1]=='M5_SCOPE'
    finally:
      for n,b in original.items():(inp/n).write_bytes(b)
    assert derive_m5_from_evidence(case)[1]=='PASS'

def test_invalid_paths_truncated_package_and_native_protection(data,tmp_path):
    m4=data/'m4_v2_typical_A';src=m4/'public/input/mechanism.xlsx';trunc=tmp_path/'truncated.xlsx';trunc.write_bytes(src.read_bytes()[:len(src.read_bytes())//2]);assert package_check(trunc)=='PACKAGE'
    traversal=tmp_path/'path.xlsx'
    with zipfile.ZipFile(traversal,'w') as z:z.writestr('../escape.txt','x')
    assert package_check(traversal)=='PACKAGE'
    case=data/'m5_v2_typical_A';out=tmp_path/case.name/'output';apply_m5(case,out);assert score_m5(case,out)=='PASS'
    p=out/'review.pptx';prs=Presentation(p);prs.slides[0].notes_slide.notes_text_frame.text='erased';prs.save(p);assert score_m5(case,out)=='PROTECTED'


def test_isolated_lo_independent_recalculation_and_drivers(data,tmp_path):
    import subprocess,time,xml.etree.ElementTree as ET
    from zipfile import ZipFile,ZIP_DEFLATED
    from .v28_mechanism import m4_reference_values
    started=time.perf_counter(); work=tmp_path/'lo_batch';ind=work/'input';out=work/'output';ind.mkdir(parents=True);out.mkdir();records=[]
    ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    for case in sorted(data.glob('m4_v2_*')):
      gold=ind/(case.name+'_gold.xlsx');apply_m4(case,gold);variants={'original':gold}
      eq=ind/(case.name+'_equivalent.xlsx');w=load_workbook(gold);w['Facts']['F2']='=IF(E2="exception",SUMIFS(Policy!$F$2:$F$5,Policy!$A$2:$A$5,B2),IF(E2="trial",SUMIFS(Policy!$E$2:$E$5,Policy!$A$2:$A$5,B2),SUMIFS(Policy!$D$2:$D$5,Policy!$A$2:$A$5,B2)))';last=w['Facts'].max_row;w['Alpha']['B2']=f'=SUMPRODUCT((Facts!$B$2:$B${last}=$D$2)*(Facts!$C$2:$C${last}=A2)*Facts!$G$2:$G${last})';w.save(eq);variants['formula_equivalent']=eq
      factp=ind/(case.name+'_fact_driver.xlsx');w=load_workbook(gold);w['Facts']['D2']=float(w['Facts']['D2'].value)+17;w.save(factp);variants['fact_driver']=factp
      polp=ind/(case.name+'_policy_driver.xlsx');w=load_workbook(gold);w['Policy']['E2']=float(w['Policy']['E2'].value)+.01;w.save(polp);variants['policy_driver']=polp
      both=ind/(case.name+'_joint_driver.xlsx');w=load_workbook(gold);w['Facts']['D2']=float(w['Facts']['D2'].value)+13;w['Policy']['E2']=float(w['Policy']['E2'].value)+.02;w.save(both);variants['joint_driver']=both
      wrong=ind/(case.name+'_wrong_dependency.xlsx');w=load_workbook(gold);w['Facts']['G2']='=D3*(1-F2)';w.save(wrong);variants['wrong_dependency']=wrong
      # Insert a deliberately stale cached formula value in the joint driver.
      with ZipFile(both) as zin:parts={n:zin.read(n) for n in zin.namelist()}
      root=ET.fromstring(parts['xl/worksheets/sheet1.xml']);cell=root.find(".//m:c[@r='F2']",ns);v=cell.find('m:v',ns)
      if v is None:v=ET.SubElement(cell,'{'+ns['m']+'}v')
      v.text='987654321';parts['xl/worksheets/sheet1.xml']=ET.tostring(root,encoding='utf-8',xml_declaration=True)
      tmp=both.with_suffix('.tmp')
      with ZipFile(tmp,'w',ZIP_DEFLATED) as zout:
        for n,b in parts.items():zout.writestr(n,b)
      tmp.replace(both)
      # Confirm all single-fault package candidates are structurally valid before LO.
      for name,path in variants.items():
        if name=='wrong_dependency':assert score_m4(path,case)=='M4_CROSSREF'
        else:assert score_m4(path,case)=='PASS'
        # Clear formula caches to force LO to recalculate; this removes the injected stale value.
        with ZipFile(path) as zin:parts={n:zin.read(n) for n in zin.namelist()}
        for member,b in list(parts.items()):
          if member.startswith('xl/worksheets/sheet') and member.endswith('.xml'):
            tree=ET.fromstring(b)
            for c in tree.findall('.//m:c',ns):
              if c.find('m:f',ns) is not None:
                cache=c.find('m:v',ns)
                if cache is not None:c.remove(cache)
            parts[member]=ET.tostring(tree,encoding='utf-8',xml_declaration=True)
        temp=path.with_suffix('.cleared')
        with ZipFile(temp,'w',ZIP_DEFLATED) as zout:
          for n,b in parts.items():zout.writestr(n,b)
        temp.replace(path)
    profile=work/'profile';cmd=['/usr/bin/libreoffice',f'-env:UserInstallation=file://{profile}','--headless','--convert-to','xlsx','--outdir',str(out),*[str(p) for p in ind.glob('*.xlsx')]]
    proc=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
    elapsed=time.perf_counter()-started
    assert proc.returncode==0,proc.stdout+'\n'+proc.stderr
    for case in sorted(data.glob('m4_v2_*')):
      verify_started=time.perf_counter()
      for label in ('gold','equivalent','fact_driver','policy_driver','joint_driver'):
        file=out/(case.name+'_'+label+'.xlsx');assert score_m4_values(file)=='PASS'
        vals=load_workbook(file,data_only=True);assert vals['Facts']['F2'].value!=987654321
      wrong=out/(case.name+'_wrong_dependency.xlsx');assert score_m4_values(wrong)=='M4_VALUE'
      proof=case/'private/validation/recalculated';proof.mkdir(parents=True,exist_ok=True)
      for label in ('gold','equivalent','fact_driver','policy_driver','joint_driver','wrong_dependency'):
        shutil.copy2(out/(case.name+'_'+label+'.xlsx'),proof/(label+'.xlsx'))
      records.append({'case_id':case.name,'recalculated_variants':6,'independent_cell_comparisons':len(m4_reference_values(wrong)),'wrong_dependency':'M4_CROSSREF plus M4_VALUE','post_recalc_verification_seconds':round(time.perf_counter()-verify_started,4)})
    logdir=data.parent; (logdir/'v28_lo_formula_recalc.log').write_text(proc.stdout+'\n'+proc.stderr,encoding='utf-8')
    (logdir/'v28_lo_formula_recalc.json').write_text(json.dumps({'command':cmd[0:5],'returncode':proc.returncode,'elapsed_seconds':round(elapsed,3),'cases':records,'stale_formula_cache_injected_then_cleared':True},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
