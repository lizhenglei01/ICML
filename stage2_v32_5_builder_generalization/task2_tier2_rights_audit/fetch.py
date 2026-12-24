from metadata import *
import requests,time,concurrent.futures
def fetch(i):
 x=ev[i]; base=x['repo']+'/'+x['commit']; out={}
 s=requests.Session();s.trust_env=False;s.proxies={'https':os.environ['V325_PROXY']} if os.getenv('V325_PROXY') else {}
 for k,url in [('tree','https://api.github.com/repos/'+x['repo']+'/git/trees/'+x['commit']+'?recursive=1'),('license','https://raw.githubusercontent.com/'+base+'/LICENSE'),('readme','https://raw.githubusercontent.com/'+base+'/README.md')]:
  out[k]=[]
  for n in range(2):
   try:
    r=s.get(url,timeout=15,allow_redirects=False)
    out[k].append(r.status_code)
    if r.ok and r.status_code==200:
     if k=='tree':
      t=r.json();assert not t['truncated']
      out['workbooks']=[[v['path'],v['size']] for v in t['tree'] if v['type']=='blob' and v['path'].lower().endswith('.xlsx')]
      out['tree_sha']=t['sha']
     else:out[k+'_match']=r.content.decode('utf-8-sig').strip()==x[k].strip()
     break
   except Exception as e:out[k].append(type(e).__name__)
   if not n:time.sleep(4)
 print(i,out,flush=True)
 return i,out
with concurrent.futures.ThreadPoolExecutor(5) as pool:save('checks.json',dict(pool.map(fetch,rows)))
