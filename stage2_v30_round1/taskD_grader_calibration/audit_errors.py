from calc import *
import json

os.chdir(Path(__file__).resolve().parent)
errors = {}
with office() as d:
    for r in json.load(open("suite.json")):
        with book(d, r["file"], r["sheet"]) as (doc, c):
            err = {}
            for s in doc.Sheets:
                cells = s.queryFormulaCells(4).getRangeAddressesAsString()
                if cells:
                    err[s.Name] = cells
            errors[r["file"]] = err
            if err:
                print(r["file"], str(err)[:150], flush=True)
Path("workbook_errors.json").write_text(json.dumps(errors, indent=2))
