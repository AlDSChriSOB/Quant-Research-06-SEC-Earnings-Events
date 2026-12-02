"""SEC Item 2.02 acceptance-time event study (no proprietary raw quote distribution)."""
import argparse,bisect,csv,hashlib,html,io,json,math,os,random,statistics
from collections import defaultdict
from datetime import date,datetime,time
from pathlib import Path
from urllib.request import Request,urlopen
from zoneinfo import ZoneInfo

DIR=Path(__file__).resolve().parent
CIKS={'AAPL':'0000320193','AMZN':'0001018724','MSFT':'0000789019','IBM':'0000051143'}
SYMBOLS=tuple(CIKS)+('SPY',)
SEC={k.lower():f'https://data.sec.gov/submissions/CIK{cik}.json' for k,cik in CIKS.items()}
QUOTES={'q-'+k:f'https://api.nasdaq.com/api/quote/{k}/historical?assetclass={"etf" if k=="SPY" else "stocks"}&fromdate=2019-01-01&todate=2025-12-31&limit=2000' for k in SYMBOLS}
ET=ZoneInfo('America/New_York')
BEGIN,END=date(2021,1,1),date(2025,12,31)
BREAKS={'AMZN':{date(2022,6,6)},'IBM':{date(2021,11,4)}} # documented split and spin-off days
def obtain(args):
    allfiles=SEC|QUOTES
    def get(name,url):
        if args.source_dir:return (args.source_dir/name).read_bytes()
        ua=os.environ.get('SEC_USER_AGENT','')
        if name in SEC and not ua:raise ValueError('Set SEC_USER_AGENT to your organisation and real contact email before fetching SEC data.')
        with urlopen(Request(url,headers={'User-Agent':ua if name in SEC else 'Mozilla/5.0'}),timeout=30) as r:return r.read()
    return {n:get(n,u) for n,u in allfiles.items()}
def quote(raw,k):
    data=json.loads(raw)['data'];rows=data['tradesTable']['rows']
    if data['symbol']!=k or len(rows)!=data['totalRecords']:raise ValueError('Incomplete history')
    d={}
    for row in rows:
        day=datetime.strptime(row['date'],'%m/%d/%Y').date()
        px=float(row['close'].replace('$','').replace(',',''))
        if day in d or not math.isfinite(px) or px<=0:raise ValueError('Invalid historical quote')
        d[day]=px
    return d
def first_session(days,ts):
    t=ts.astimezone(ET);d=t.date();i=bisect.bisect_left(days,d)
    if i<len(days) and days[i]==d:
        local=t.timetz().replace(tzinfo=None)
        if time(9,30)<=local<time(16):return None
        if local>=time(16):i+=1
    return i
def extract(raw):
    qs={k:quote(raw['q-'+k],k) for k in SYMBOLS}
    days=sorted(set.intersection(*(set(x) for x in qs.values())))
    rows=[];skips=defaultdict(int)
    for k,cik in CIKS.items():
        payload=json.loads(raw[k.lower()])
        if payload['cik']!=cik:raise ValueError('unexpected issuer response')
        filings=payload['filings']['recent'];seen=set()
        for f,items,accepted,accession,doc in zip(*(filings[n] for n in ('form','items','acceptanceDateTime','accessionNumber','primaryDocument')),strict=True):
            if f!='8-K' or '2.02' not in items.split(',') or not accepted:continue
            stamp=datetime.fromisoformat(accepted.replace('Z','+00:00'))
            if not BEGIN<=stamp.astimezone(ET).date()<=END:continue
            i=first_session(days,stamp)
            if i is None:skips['intraday_filings']+=1;continue
            if i<16 or i+4>=len(days) or days[i]>END:skips['window_unavailable']+=1;continue
            if i in seen:raise ValueError('Multiple filings mapped to one issuer/session; review before proceeding')
            seen.add(i)
            if any(days[i-15]<=b<=days[i+4] for b in BREAKS.get(k,())):skips['documented_action_near_window']+=1;continue
            def excess(a,b):
                d0,d1=days[a],days[b]
                return 10000*(math.log(qs[k][d1]/qs[k][d0])-math.log(qs['SPY'][d1]/qs['SPY'][d0]))
            event=excess(i-1,i); drift=excess(i,i+4); placebo=(abs(excess(i-8,i-7))+abs(excess(i-15,i-14)))/2
            rows.append({'symbol':k,'accepted_utc':stamp.isoformat(),'event_session':str(days[i]),'first_response_bp':round(event,2),'later_four_session_bp':round(drift,2),'placebo_abs_bp':round(placebo,2),'sec_filing':f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-","")}/{doc}'})
    return sorted(rows,key=lambda z:(z['event_session'],z['symbol'])),dict(skips)
def stats(rows,skips):
    if len(rows)<60:raise ValueError('insufficient event coverage')
    def calc(r):
        a=[abs(x['first_response_bp'])-x['placebo_abs_bp'] for x in r]
        b=[(x['first_response_bp']>0)==(x['later_four_session_bp']>0) for x in r if x['first_response_bp'] and x['later_four_session_bp']]
        return {'events':len(r),'median_abs_first_response_bp':round(statistics.median(abs(x['first_response_bp']) for x in r),2),'mean_first_abs_minus_placebo_bp':round(statistics.mean(a),2),'later_same_sign_share':round(statistics.mean(b),4)}
    groups=defaultdict(list)
    for row in rows:
        dt=date.fromisoformat(row['event_session']);groups[(dt.year,(dt.month-1)//3)].append(row)
    rng=random.Random(20261202); k=list(groups.values());boot=[]
    for _ in range(2400):
        sample=[x for g in rng.choices(k,k=len(k)) for x in g]
        boot.append(statistics.mean(abs(x['first_response_bp'])-x['placebo_abs_bp'] for x in sample))
    boot.sort()
    return {'all':calc(rows),'early_2021_to_2023':calc([r for r in rows if r['event_session']<'2024']),'later_2024_to_2025':calc([r for r in rows if r['event_session']>='2024']),'quarter_clusters':len(k),'abs_response_minus_placebo_interval_95_bp':[round(boot[59],2),round(boot[2339],2)],'excluded':skips}
def render(report):
    all=report['all'];later=report['later_2024_to_2025']
    facts=[f"{all['events']} SEC Item 2.02 filings. Median absolute first-session excess return: {all['median_abs_first_response_bp']:.1f} bp.",f"Average absolute response minus the two pre-event control windows: {all['mean_first_abs_minus_placebo_bp']:.1f} bp. Quarter-cluster bootstrap interval: {report['abs_response_minus_placebo_interval_95_bp']} bp.",f"Later 2024–25 window: subsequent four-session return had the same direction as the first response in {later['later_same_sign_share']:.1%} of events with nonzero signs."]
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SEC Earnings Event Study</title><style>body{font:16px/1.57 system-ui;color:#153128;background:#e8f3ed;max-width:850px;margin:auto;padding:2rem}h1{font-size:clamp(2rem,6vw,4rem);line-height:1.1}section{padding:1rem 1.4rem;background:white;border-radius:15px;margin:1rem 0}a{color:#075947}</style><main><p>QUANT RESEARCH / R06</p><h1>SEC Earnings Event Study</h1><section><h2>Measured results</h2><ul>'''+''.join('<li>'+html.escape(x)+'</li>' for x in facts)+'''</ul></section><section><h2>Scope and data</h2><p>Four purposively selected issuers, observed daily closes, and a broad ETF market adjustment. Filing acceptance is not necessarily the first news release. Excess return means stock minus SPY log return. This is descriptive and not a trading study.</p><p><a href="metrics.json">Aggregate metrics</a> · <a href="provenance.json">Sources and checksums</a></p></section></main></html>'''
def main():
    p=argparse.ArgumentParser();p.add_argument('--source-dir',type=Path);p.add_argument('--refresh',action='store_true');args=p.parse_args()
    if args.source_dir or args.refresh:
        raw=obtain(args);rows,skips=extract(raw)
        (DIR/'snapshot.json').write_text(json.dumps({'records':rows,'exclusions':skips},indent=2)+'\n')
        (DIR/'provenance.json').write_text(json.dumps({n:{'source':(SEC|QUOTES)[n],'sha256':hashlib.sha256(v).hexdigest()} for n,v in raw.items()},indent=2)+'\n')
    else:
        if not (DIR/'snapshot.json').is_file():
            report=json.loads((DIR/'metrics.json').read_text())
            (DIR/'index.html').write_text(render(report),encoding='utf-8')
            print(json.dumps(report,indent=2))
            return
        bundle=json.loads((DIR/'snapshot.json').read_text());rows,skips=bundle['records'],bundle['exclusions']
    report=stats(rows,skips)
    with (DIR/'events.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (DIR/'metrics.json').write_text(json.dumps(report,indent=2)+'\n')
    (DIR/'index.html').write_text(render(report))
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
