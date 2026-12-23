"""Run with Python 3, requests, beautifulsoup4 and Poppler pdftotext.
Public GETs only. Search anchors are short locators, not automated entailment.
"""
from pathlib import Path
import concurrent.futures as cf, hashlib, json, re, subprocess, unicodedata, datetime
import requests
from bs4 import BeautifulSoup
base=Path(__file__).resolve().parent
papers={
'SB':('2406.14991','SpreadsheetBench','912 real questions|online Excel forums|average of three test cases|Answer Position Annotation|exact match of the cells in the answer position'),
'SB2':('2606.29955','SpreadsheetBench 2','321 tasks|financial reports|ten error types|do not explicitly specify|both target and non-target cells|VLM-as-a-Judge|1,500 hours'),
'WTM':('2608.07873','workbook time machine','150-task|three levels of specificity|2,977 unique tasks|8,931 queries|Enron|FUSE|backward step strips|forward step|LLM is used to judge|pre-existing content is ignored|Formulas library|401 s|192 s|40 workbooks|Microsoft'),
'BlueFin':('2605.30907','BlueFin','131 challenging|3,225 granular|10 end-to-end synthesis|82 patch-based|39 interrogation|305 rubric criteria over 11 tasks|LM judge|judge mutates|5 hours of annotator|industry experts'),
'MBA':('2605.22664','MBABench:','Across 206 tasks|700+ hours|ModelOff|Accuracy, Formula, and Format|LLM-as-judge'),
'MBA2':('2610.31711','MBABench-2.0','101 original|129 criteria|12 categories|38 of its 202 tasks|2,095 person-hours|graded deterministically|agentic judge|93 universal|36 conditional|preserved or carried over|Model Outputs & Executive Summary|Potential Dangers|Purpose & Scope|Rounding|Documentation|Error Checks|Flexibility|Formatting|Assumptions|Structure')}
extra={
'PACMPL':('https://api.crossref.org/works/10.1145%2F3276518','ExceLint','OOPSLA|Proceedings of the ACM on Programming Languages|2018'),
'ExceLint':('https://www.microsoft.com/en-us/research/publication/excelint-automatically-finding-spreadsheet-formula-errors/','ExceLint','70 spreadsheets|8 seconds|information-theoretic|OOPSLA 2018|10.1145/3276518'),
'ICML':('https://icml.cc/Conferences/2027/ReviewerInstructions','Reviewer Instructions','Datasets, Evaluations and Benchmarks papers|Soundness|Presentation|Originality|Significance')}
for k,repo in [('SB','RUCKBReasoning/SpreadsheetBench'),('SB2','RUCKBReasoning/SpreadsheetBench-2'),('WTM','microsoft/WTM-Bench'),('MBA2','namkoong-lab/MBABench')]:
    extra[k+'Repo']=('https://github.com/'+repo,repo,'')
pending='unverified_pending_manual_check'
def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s).replace('\x00','').split())
def fetch(job):
    key,url,expected,anchors=job
    d=dict(key=key,verified_url=url,http_status=None,fetched_title=None,status=pending)
    try:
        r=requests.get(url,timeout=50)
        d.update(http_status=r.status_code,sha256=hashlib.sha256(r.content).hexdigest())
        r.raise_for_status()
        if key=='PACMPL':
            m=r.json()['message']
            d.update(fetched_title=m['title'][0],journal=m['container-title'][0],volume=m['volume'],issue=m['issue'],year=m['published']['date-parts'][0][0])
            if expected not in d['fetched_title']: raise ValueError('title')
            body=json.dumps(d)
        elif '/pdf/' in url:
            raw=subprocess.run(['pdftotext','-','-'],input=r.content,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode()
            body=norm(raw)
            title=norm(raw.split('arXiv:')[0])[:200] or norm(raw.split('\n\n',1)[1].split('\n\n')[0])
            d['fetched_title']=title
            d['version']=re.search(r'arXiv:'+re.escape(expected)+r'v\d+',body).group()
        else:
            html=BeautifulSoup(r.content,'html.parser',from_encoding='utf-8')
            def meta(k):
                return [norm(x['content']) for x in html.select('meta[name=citation_'+k+']')]
            title=(meta('title') or [norm(html.title.get_text())])[0]
            d['fetched_title']=title
            if expected.lower() not in title.lower(): raise ValueError('title')
            body=norm(html.get_text(' ',strip=True))+' '+ ' '.join(x.get('href','') for x in html.select('a[href]'))
            if key in papers or key=='ExceLint':
                d.update(authors=meta('author'),year=(meta('publication_date') or meta('date'))[0][:4])
                if not d['authors'] or not d['year'].isdigit(): raise ValueError('metadata')
        d['anchors']={a: a.casefold() in body.casefold() for a in anchors.split('|') if a}
        if all(d['anchors'].values()): d['status']='verified'
    except Exception as e:
        d['error_type']=type(e).__name__
    d['fetched_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    return d
def main():
    jobs=[]
    for k,(id_,t,a) in papers.items():
        jobs.extend([(k,'https://arxiv.org/abs/'+id_,t,''),(k+'PDF','https://arxiv.org/pdf/'+id_,id_,a)])
    with cf.ThreadPoolExecutor(5) as pool:
        rows=list(pool.map(fetch,jobs+[(k,*v) for k,v in extra.items()]))
    by={d['key']:d for d in rows}
    by['MBA']['canonical_task_count']=dict(value=None,status=pending,reason='MBA v5 trajectory analysis and MBA2 retrospective description differ. See MBAPDF and MBA2PDF anchors.')
    bib=[]
    for k in [*papers,'ExceLint']:
        d=by[k]
        if d['status']!='verified':continue
        if k in papers:
            pdf=by[k+'PDF']
            if pdf.get('version'):
                pdf['fetched_title']=d['fetched_title']
                pdf['title_source']=d['verified_url']
            fields=dict(eprint=papers[k][0],archivePrefix='arXiv')
        else:
            j=by['PACMPL']
            fields=dict(doi='10.1145/3276518',journal=j['journal'],volume=j['volume'],number=j['issue']) if j['status']=='verified' else dict(doi='10.1145/3276518',booktitle='OOPSLA 2018')
        fields.update(title='{'+d['fetched_title']+'}',author=' and '.join(d['authors']),year=d['year'],url=d['verified_url'])
        bib.append('@'+('misc' if k in papers else 'article' if 'journal' in fields else 'inproceedings')+'{'+k+',\n'+',\n'.join('  '+n+' = {'+v+'}' for n,v in fields.items())+'\n}')
    (base/'related_work.bib').write_text('\n\n'.join(bib)+'\n')
    (base/'citations_verified.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    for d in rows: print(d['key'],d['http_status'],d['status'],[a for a,b in d.get('anchors',{}).items() if not b],d.get('error_type',''))
if __name__=='__main__':main()
