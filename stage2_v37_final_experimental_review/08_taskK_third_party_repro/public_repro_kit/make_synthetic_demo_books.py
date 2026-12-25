from openpyxl import Workbook
from pathlib import Path
def make(path, compact=False):
 w=Workbook(); s=w.active; s.title="Input"; s.append(["Synthetic item","Amount"]); s.append(["Alpha",10]); s.append(["Beta",20]); s.append(["Total","=SUM(B2:B3)"]); t=w.create_sheet("Check"); t["A1"]="Expected"; t["B1"]="=Input!B4"; t["A2"]="Status"; t["B2"]="=IF(B1=30,\"OK\",\"CHECK\")"; w.save(path)
if __name__=="__main__":
 import sys; make(sys.argv[1], len(sys.argv)>2)
