import json,glob,time,collections
for folder in glob.glob('private/live/*'):
 records=[json.load(open(p)) for p in glob.glob(folder+'/slots/*/slot_record.json')]
 print(folder,collections.Counter((r['status'],r.get('adapter_error'),len(r.get('first_submission',{}))) for r in records),[round(time.time()-r['started']) for r in records if r['status']=='running'])
