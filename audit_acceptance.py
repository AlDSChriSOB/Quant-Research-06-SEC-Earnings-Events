import concurrent.futures,json,os,re,sys,hashlib
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen,Request
from zoneinfo import ZoneInfo
def check(e):
    u=e['sec_filing'].rsplit('/',1)[0];a=u.rsplit('/',1)[-1];a=a[:10]+'-'+a[10:12]+'-'+a[12:];url=u+'/'+a+'-index.htm'
    try:
        with urlopen(Request(url,headers={'User-Agent':os.environ.get('SEC_USER_AGENT','Portfolio archive acceptance audit')}),timeout=12) as r: data=r.read()
        m=re.search(rb'Accepted</div>\s*<div class="info">([0-9 :\-]+)</div>',data)
        if not m: return [url,'no acceptance timestamp']
        catalog=datetime.fromisoformat(e['accepted_utc']).astimezone(ZoneInfo('America/New_York'))
        detail=datetime.fromisoformat(m.group(1).decode())
        return [url,'match' if catalog.replace(tzinfo=None)==detail else 'different',str(catalog),str(detail),hashlib.sha256(data).hexdigest()]
    except OSError as er:return [url,str(er)]
if __name__=='__main__':
    events=json.loads(Path(sys.argv[1]).read_text())['records']
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as p: checks=list(p.map(check,events))
    c={'events':len(checks),'agreement':sum(r[1]=='match' for r in checks),'unverified_or_different':[r for r in checks if r[1]!='match']}
    if c['agreement']<len(checks):
        c['failures']=c['unverified_or_different']
    print(json.dumps(c,indent=2))
