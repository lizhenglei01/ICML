from common import *
from types import SimpleNamespace
import codex_adapter,deepseek_adapter,gemini_adapter
def smoke(provider,model):
 with tempfile.TemporaryDirectory() as td:
  cli=Path(td);w=cli/'work';w.mkdir()
  from openpyxl import Workbook
  Workbook().save(w/'workbook.xlsx')
  (w/'prompt.txt').write_text('Synthetic connectivity test. Using python3 and openpyxl copy workbook.xlsx to output.xlsx and write decision.json containing only {}. Stop.')
  a=SimpleNamespace(model=model,effort='medium',timeout=130,base_url='https://api.deepseek.com')
  meta=dict(model=model,passed=False)
  try:
   assert deepseek_adapter.python_tool(w,'import os,openpyxl;print(sorted(os.listdir(".")),os.path.exists("/media"),os.path.exists("/usr/bin/soffice"))',15).strip()=="['prompt.txt', 'workbook.xlsx'] False False"
   meta['sandbox']=True
   x=deepseek_adapter.execute(w,a) if provider=='deepseek' else globals()[provider+'_adapter'].execute(w,cli,a)
   meta.update(x)
   assert get(w/'decision.json')=={} and read((w/'output.xlsx').read_bytes())
   meta['passed']=True
  except Exception as ex:
   meta['error']=type(ex).__name__
   if type(ex)==RuntimeError:meta['detail']=str(ex)
  save(provider+'_smoke.json',meta)
if __name__=='__main__':smoke(*sys.argv[1:])
