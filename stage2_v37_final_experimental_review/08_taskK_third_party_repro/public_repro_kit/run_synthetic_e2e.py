import json, shutil, subprocess, tempfile, uuid, os
from pathlib import Path
from openpyxl import load_workbook
from make_synthetic_demo_books import make

def run():
 root=Path(tempfile.mkdtemp(prefix="taskk_e2e_")); source=root/"src"; intermediate=root/"ods"; out=root/"recalc"; profile=Path(tempfile.mkdtemp(prefix="lo_k_")); source.mkdir(); intermediate.mkdir(); out.mkdir(); cases=[]
 try:
  plans=[]
  points=[(10,20),(11,20),(10,23),(13,29)]
  for book in ("demo_alpha","demo_beta"):
   for layout in ("B","Astar"):
    for arm in "CKUH":
     original=source/f"{book}_{layout}_{arm}_base.xlsx"; make(original,layout=="Astar")
     for label,kind in (("gold","formula"),("equivalent","explicit"),("hardcoded","constant"),("empty_or_health_edit","bad")):
      for j,(a,b) in enumerate(points):
       wb=load_workbook(original); ws=wb["Input"]; ws["B2"]=a; ws["B3"]=b
       if kind=="explicit": ws["B4"]="=B2+B3"
       if kind=="constant": ws["B4"]=30
       if kind=="bad": ws["B4"]=0
       name=f"{book}_{layout}_{arm}_{label}_{j}.xlsx"; wb.save(source/name); plans.append((book,layout,arm,label,kind,a,b,name))
  env=os.environ.copy(); env["SAL_USE_VCLPLUGIN"]="gen"
  files=list(source.glob("*.xlsx"))
  for idx in range(0,len(files),24):
   batch=files[idx:idx+24]
   cmd=["soffice","--headless",f"-env:UserInstallation=file://{profile}","--convert-to","ods","--outdir",str(intermediate),*[str(x) for x in batch]]
   proc=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=120)
   if proc.returncode: raise RuntimeError(f"LibreOffice xlsx->ods failed ({proc.returncode}): {proc.stderr[-1500:]}")
  odsfiles=list(intermediate.glob("*.ods"))
  for idx in range(0,len(odsfiles),24):
   batch=odsfiles[idx:idx+24]
   cmd=["soffice","--headless",f"-env:UserInstallation=file://{profile}","--convert-to","xlsx","--outdir",str(out),*[str(x) for x in batch]]
   proc=subprocess.run(cmd,capture_output=True,text=True,env=env,timeout=120)
   if proc.returncode: raise RuntimeError(f"LibreOffice ods->xlsx failed ({proc.returncode}): {proc.stderr[-1500:]}")
  for book,layout,arm,label,kind,a,b,name in plans:
   calc=load_workbook(out/(Path(name).stem+".xlsx"),data_only=True); actual=calc["Input"]["B4"].value; expected=a+b
   # normal and equivalent formulas must track all counterfactual points; bad cases fail at least one point.
   pass_point=(actual==expected)
   cases.append({"book":book,"layout":layout,"arm":arm,"case":label,"input":{"B2":a,"B3":b},"baseline_value":30,"expected":expected,"lo_calculated_value":actual,"pass":pass_point})
  grouped=[]
  for i in range(0,len(cases),4):
   group=cases[i:i+4]; first=group[0]; bylabel={x["case"]:x for x in group}; kind=first["case"]
  summaries=[]
  for book in ("demo_alpha","demo_beta"):
   for layout in ("B","Astar"):
    for arm in "CKUH":
     group=[x for x in cases if (x["book"],x["layout"],x["arm"])==(book,layout,arm)]
     results={}
     for label in ("gold","equivalent","hardcoded","empty_or_health_edit"):
      pts=[x for x in group if x["case"]==label]; passed=all(x["pass"] for x in pts)
      # A correct submission passes every perturbation; incorrect/empty submissions fail the dynamic oracle.
      results[label]={"result":"PASS" if passed else "FAIL","points":[{"input":x["input"],"lo_value":x["lo_calculated_value"],"expected":x["expected"]} for x in pts]}
     summaries.append({"book":book,"layout":layout,"arm":arm,"baseline":30,"submissions":results})
  return {"lo_version":subprocess.check_output(["soffice","--version"],text=True).strip(),"cases":summaries,"scenario_count":len(summaries)*4,"recalc_count":len(plans),"model_calls":0,"approved":False,"public_release":"hold","external_model_input":"hold"}
 finally:
  shutil.rmtree(root,ignore_errors=True); shutil.rmtree(profile,ignore_errors=True)
if __name__=="__main__": print(json.dumps(run(),indent=2,sort_keys=True))
