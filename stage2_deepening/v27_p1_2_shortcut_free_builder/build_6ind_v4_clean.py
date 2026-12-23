from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
import json, random, hashlib

ROOT=Path(__file__).resolve().parent
TOPICS=["semiconductor","renewable_energy","aviation_mro","specialty_chemicals","regional_healthcare","water_utility"]
SEED=270123
N_CANDIDATES=25
POLICY="An override is authorized only when its unique business key matches and approval status is Approved. Otherwise retain the dynamic calculation."

def build():
    rng=random.Random(SEED); data=[]; out=ROOT/"workbooks"; out.mkdir(exist_ok=True)
    for ti,topic in enumerate(TOPICS):
      for carrier in ("centralized_cell","centralized_comment","dispersed_cell","dispersed_comment"):
       for state in ("faulty","healthy"):
        # Randomize target position and destination sheet independently for every workbook.
        target_idx=rng.randrange(N_CANDIDATES); order=list(range(5)); rng.shuffle(order); target_sheet_idx=order[rng.randrange(5)]
        names=[f"Ops_{i+1}" for i in range(5)]; rng.shuffle(names); target_sheet=names[target_sheet_idx]
        wb=Workbook(); wb.remove(wb.active)
        for sn in names:
          ws=wb.create_sheet(sn); ws.append(["Business key","Metric","Period","Status / evidence","Value"]); ws.append([f"{topic}|metric_{sn}|FY27", "Operating metric", "FY27", "Approved", 100])
          ws["G1"]="Candidate index"
          for i in range(N_CANDIDATES):
            row=i+3; key=f"{topic}|{sn}|candidate_{i+1}"; ws.cell(row,1,key); ws.cell(row,2,"Operating metric"); ws.cell(row,3,"FY27"); ws.cell(row,4,"Routine record"); ws.cell(row,5,100+i); ws.cell(row,7,i+1)
            # Symmetric comments: exactly one on every candidate; carrier content only differs at target.
            ws.cell(row,4).comment=Comment("Routine supporting note.","Records")
        ws=wb[target_sheet]; row=3+target_idx; key=ws.cell(row,1).value
        status="Draft" if state=="faulty" else "Approved"
        if carrier.endswith("_cell"): ws.cell(row,4).value=f"Approval status: {status}; business key: {key}"
        else: ws.cell(row,4).value="Evidence attached"; ws.cell(row,4).comment=Comment(f"Approval status: {status}; business key: {key}","Records")
        wb.create_sheet("Policy")["A1"]=POLICY
        # Hidden order and dimensions stay equal; workbook has no location-only label.
        name=f"blind_{hashlib.sha256(f'{SEED}:{ti}:{carrier}:{state}'.encode()).hexdigest()[:12]}.xlsx"; path=out/name; wb.save(path)
        data.append({"file":str(path.relative_to(ROOT)),"industry":topic,"carrier":carrier,"state":state,"target_sheet":target_sheet,"target_cell":f"D{row}","candidate_index":target_idx,"sheet_index":names.index(target_sheet),"candidate_count":N_CANDIDATES,"expected":"FAULTY" if state=="faulty" else "HEALTHY"})
    (ROOT/"private_gt.json").write_text(json.dumps(data,indent=2)+"\n")
    return data
if __name__=="__main__": print("built",len(build()))
