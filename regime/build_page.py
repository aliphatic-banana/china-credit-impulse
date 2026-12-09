"""Build the China credit regime page (docs/index.html).

Reads the repo's data (MoF local bonds, PBoC credit impulse, NBS output, prices)
and writes a self-contained HTML page. Run regime/fetch_prices.py first to refresh prices.
"""
import pandas as pd, numpy as np, json, html, datetime as dt
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=str(HERE.parent)+'/'
RR=ROOT+'raw/regime/'
# ---------- regime model inputs (monthly)
R=ROOT
lb=pd.read_csv(R+'raw/regime/local_bonds_monthly.csv',index_col='date')
lb=lb[['new','refi','maturities_by_refi']].copy()
# fill pair-only months by splitting evenly
for a,b,tot in [('2018-01','2018-02',dict(new=0,refi=285)),('2022-10','2022-11',dict(new=47566-98-42422,refi=26110-817-21063))]:
    for c,v in tot.items(): lb.loc[a,c]=lb.loc[b,c]=v/2
# maturities repaid by refinancing where missing: pre-2020 use annual ratio; other gaps from YTD differences split by refi
ratio={2017:0.0,2018:6817/19947,2019:11484/13063}
for d in lb.index:
    y=int(d[:4])
    if pd.isna(lb.loc[d,'maturities_by_refi']) and y in ratio: lb.loc[d,'maturities_by_refi']=lb.loc[d,'refi']*ratio[y]
def split(ms,total):
    w=lb.loc[ms,'refi']; lb.loc[ms,'maturities_by_refi']=(w/w.sum()*total).values
split(['2020-01','2020-02','2020-03'],530)
split(['2021-01','2021-02','2021-03'],2941)
split(['2022-10','2022-11','2022-12'],23910-17720)
split(['2023-03','2023-04'],7398-546)
split(['2026-04','2026-05'],12184-5806)
lb['swap']=lb.refi-lb.maturities_by_refi
s=lb[['new','swap']].rolling(12).sum()
share=100*s.new/(s.new+s.swap.clip(lower=0))
thr=share.rolling(36,min_periods=12).mean()
ci=pd.read_csv(R+'credit_impulse_v0.csv',index_col=0)
p=ci.impulse_ex_govt_pct_gdp; d3=p.diff(3)
iron=pd.read_csv(R+'raw/fred_PIORECRUSDM.csv',index_col=0).iloc[:,0]; iron.index=iron.index.str[:7]
y=pd.read_csv(R+'raw/regime/cn_us_10y_daily.csv'); y['m']=y['日期'].str[:7]; y10=y.groupby('m')['中国国债收益率10年'].mean()
df=pd.DataFrame(dict(share=share,thr=thr)).join(pd.DataFrame(dict(pimp=p,d3=d3)),how='outer').join(iron.rename('iron')).join(y10.rename('y10'))
df=df.loc['2018-01':]
df=df.loc[:min(df.share.last_valid_index(),df.pimp.last_valid_index())]
df['gap']=df.share-df.thr
raw=np.where(df.gap.isna(),None,np.where(df.gap>0,'P','R'))
df['a1']=raw; df['a2']=np.where(df.d3>0,'U','D')
name={('P','U'):'reflation',('P','D'):'infra',('R','U'):'private',('R','D'):'repair'}
df['raw']=[name.get((a,b)) if a else None for a,b in zip(df.a1,df.a2)]
# 2-month confirmation
conf=[];cur=None
vals=df.raw.tolist()
for i,v in enumerate(vals):
    if v is None: conf.append(None); continue
    if cur is None: cur=v
    elif v!=cur and i>0 and vals[i-1]==v: cur=v
    conf.append(cur)
df['reg']=conf
df['border']=(df.gap.abs()<1.0)|(df.d3.abs()<0.1)
df['iron_f12']=100*(df.iron.shift(-12)/df.iron-1); df['y10_f12']=100*(df.y10.shift(-12)-df.y10)
chg=(df.reg!=df.reg.shift()).sum(); print('changes',chg)
# ---------- regimes, labels, templates
df=df.reset_index(names='m').set_index('m')
df.index=df.index.astype(str)
df['thr']=df.share.expanding(min_periods=12).mean()
df['gap']=df.share-df.thr
df['d6']=df.pimp.diff(6)
NAME={('P','U'):'reflation',('P','D'):'infra',('R','U'):'private',('R','D'):'repair'}
df['a1']=np.where(df.gap.isna(),None,np.where(df.gap>0,'P','R'))
df['a2']=np.where(df.d6>0,'U','D')
df['raw']=[NAME.get((a,b)) if a else None for a,b in zip(df.a1,df.a2)]
conf=[];cur=None;cand=None;n=0
for v in df.raw:
    if v is None: conf.append(None); continue
    if cur is None: cur=v
    elif v!=cur:
        if v==cand: n+=1
        else: cand=v; n=1
        if n>=3: cur=v; cand=None; n=0
    else: cand=None; n=0
    conf.append(cur)
df['reg']=conf
df['border']=(df.gap.abs()<2)|(df.d6.abs()<0.2)
df['iron_f12']=100*(df.iron.shift(-12)/df.iron-1); df['y10_f12']=100*(df.y10.shift(-12)-df.y10)
L=df.index[-1]; last=df.iloc[-1]
FULL={'repair':'Debt repair','infra':'Infrastructure mini-cycle','reflation':'Reflation','private':'Private-led recovery'}
SHORT={'repair':'Debt repair','infra':'Infra','reflation':'Reflation','private':'Private-led'}
TRADE={'repair':'Long China 10-year government bonds; underweight iron ore and steel',
 'infra':'Long iron ore, rebar and construction stocks',
 'reflation':'Long commodities and China equities',
 'private':'Long China consumer stocks; neutral on iron ore'}
MEAN={'repair':'Local governments are mostly borrowing to repay old debt, and private credit is slowing. Little new construction demand is being created.',
 'infra':'Local governments are borrowing for new projects, but private credit is weak. Construction demand comes from the state, not households or firms.',
 'reflation':'Borrowing for new projects is high and private credit is picking up: public spending is crowding in private demand.',
 'private':'Local borrowing is tilted to debt repair, yet private credit is growing on its own: a recovery led by households and firms.'}
def mlabel(m):
    y,mo=m.split('-'); return pd.Timestamp(int(y),int(mo),1).strftime('%b %Y')
# regime start
start=L
for m in df.index[::-1]:
    if df.loc[m,'reg']==last.reg: start=m
    else: break
months_in=len(df.loc[start:])

# ---------- page
# live daily data
io=pd.read_csv(RR+'ironore_I0_daily.csv',parse_dates=['date']).set_index('date').close
y10d=pd.read_csv(RR+'cn_us_10y_daily.csv',parse_dates=['日期']).set_index('日期')['中国国债收益率10年'].dropna()
T0=pd.Timestamp('2018-10-01'); T1=max(io.index[-1],y10d.index[-1])+pd.offsets.MonthEnd(1)
io=io[io.index>=T0]; y10d=y10d[y10d.index>=T0]
TODAY=io.index[-1]
# next data releases: month after the latest complete month L
_nxt=pd.Period(L,'M')+1
def _rel(day):
    d=(_nxt+1).to_timestamp()+pd.Timedelta(days=day-1)
    return d
REL={'pboc':_rel(15),'nbs':_rel(15),'mof':_rel(25)}
NXT=_nxt.strftime('%b')
def _when(d): return f'next ~{d:%d %b}' if d.normalize()>=TODAY.normalize() else 'due now'
_dd=(REL['pboc'].normalize()-TODAY.normalize()).days
NEXTREL=(f'next release in <b>{_dd} day{"s" if _dd!=1 else ""}</b> ({NXT} credit, ~{REL["pboc"]:%d %b})' if _dd>0 else f'{NXT} credit due now')
# evidence with DCE iron ore monthly avg
iom=io.groupby(io.index.strftime('%Y-%m')).mean()
df['ironc']=iom; df['iron_f12']=100*(df.ironc.shift(-12)/df.ironc-1)
W=780; ML=62; MR=48; PW=W-ML-MR
def XT(t): return ML+PW*(t-T0)/(T1-T0)
def XM(m): return XT(pd.Timestamp(m+'-15'))
idx=[m for m in df.index if m>='2018-10']
changes=[m for i,m in enumerate(idx[1:],1) if df.loc[m,'reg']!=df.loc[idx[i-1],'reg'] and pd.notna(df.loc[idx[i-1],'reg'])]
INK='#151515'; GREY='#707070'; ACC='#1b4a8a'
BASE={'reflation':'#a8a8a8','infra':'#9fb0c4','private':'#7f93ab','repair':'#8cc0a5'}
COL={'reflation':'#ebebeb','infra':'#e4ecf7','private':'#d9e1eb','repair':'#e9f5ee'}
TXT={k:'#333333' for k in BASE}
def blocks_list():
    bl=[];cur=None
    for m in idx:
        r=df.loc[m,'reg']
        if not isinstance(r,str): continue
        if cur and cur[0]==r: cur[2]=m
        else: cur=[r,m,m]; bl.append(cur)
    return bl
def _mix(a,b,t):
    a=[int(a[i:i+2],16) for i in (1,3,5)]; b=[int(b[i:i+2],16) for i in (1,3,5)]
    return '#'+''.join(f'{round(x+(y-x)*t):02x}' for x,y in zip(a,b))
def HOT(r): return _mix(COL[r],BASE[r],0.32)
def VARS(r): return f'--c:{COL[r]};--h:{HOT(r)};--b:{BASE[r]}'
def binfo():
    out=[]
    for i,(r,a,b) in enumerate(blocks_list()):
        nm=len(df.loc[a:b]); live=b==L
        i0=iom.get(a); i1=io.iloc[-1] if live else iom.get(b)
        y0=df.loc[a,'y10']; y1=y10d.iloc[-1] if live else df.loc[b,'y10']
        out.append(dict(i=i,r=r,a=a,b=b,n=nm,live=live,io=100*(i1/i0-1),y=100*(y1-y0),
            p=f'{mlabel(a)[:3]} {a[2:4]}–'+('now' if live else f'{mlabel(b)[:3]} {b[2:4]}')))
    return out
def bands(T,H,labels=False):
    o=''
    for i,(r,a,b) in enumerate(blocks_list()):
        xa=XT(pd.Timestamp(a+'-01'))+1; xb=XT(pd.Timestamp(b+'-01')+pd.offsets.MonthEnd(0))-1
        o+=f'<rect class=band data-i="{i}" data-r="{r}" style="{VARS(r)}" x="{xa:.1f}" y="{0 if labels else T}" width="{max(xb-xa,1):.1f}" height="{H-(0 if labels else T)}" fill="{COL[r]}"/>'
        if labels:
            w=xb-xa; t=FULL[r] if w>150 else SHORT[r] if w>64 else ''
            o+=f'<text x="{(xa+xb)/2:.1f}" y="14" text-anchor="middle" class="bl" fill="{TXT[r]}">{t}</text>'
    return o
LAG0=XT(pd.Timestamp(L+'-01')+pd.offsets.MonthEnd(0))
def nice(lo,hi,k=3):
    span=hi-lo; step=10**np.floor(np.log10(span/k))
    for s in [1,2,2.5,5,10]:
        if span/(s*step)<=k+1: step=s*step; break
    return np.floor(lo/step)*step, np.ceil(hi/step)*step, np.arange(np.floor(lo/step)*step, np.ceil(hi/step)*step+step/2, step)
def xaxis(H):
    o=''
    for yy in range(2019,2027):
        x=XT(pd.Timestamp(f'{yy}-01-01')); o+=f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{H}" y2="{H+4}" stroke="#999"/><text x="{x:.1f}" y="{H+15}" class="ax" text-anchor="middle">{yy}</text>'
    return o
def lagzone(T,H):
    return f'<rect x="{LAG0:.1f}" y="{T}" width="{ML+PW-LAG0:.1f}" height="{H-T}" fill="url(#hatch)"/>'
DEFS='<defs><pattern id="hatch" width="5" height="5" patternTransform="rotate(45)" patternUnits="userSpaceOnUse"><line x1="0" y1="0" x2="0" y2="5" stroke="#e4e4e4" stroke-width="2"/></pattern></defs>'
def panel(key,title,valhtml,svg,src):
    return f'<div class=pnl id="{key}"><div class=ph><span class=pt>{title}</span><span class=pv>{valhtml}</span></div>{svg}<div class=ps>{src}</div></div>'
def chart(pts,fmt,ref=None,bars=False,H=112,lag=True,endlab=None,labels=False):
    T=6 if not labels else 24; vals=[v for _,v in pts]+([v for _,v in ref] if ref else [])+([0] if bars else [])
    lo,hi,ticks=nice(min(vals),max(vals)); Y=lambda v:T+(H-T)*(1-(v-lo)/(hi-lo))
    o=f'<svg width="{W}" height="{H+20}">{DEFS}'
    o+=bands(T,H,labels)
    if lag: o+=lagzone(T,H)
    for t in ticks: o+=f'<line x1="{ML}" x2="{ML+PW}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{"#9a9a9a" if (t==0 and bars) else "#ffffff"}" stroke-opacity="{1 if (t==0 and bars) else .7}"/><text x="{ML-6}" y="{Y(t)+4:.1f}" class="ax" text-anchor="end">{fmt(t)}</text>'
    if bars:
        bw=PW/((T1-T0).days/30.4)*0.7
        for t,v in pts: o+=f'<rect x="{XT(t)-bw/2:.1f}" y="{min(Y(v),Y(0)):.1f}" width="{bw:.1f}" height="{abs(Y(v)-Y(0)):.1f}" fill="{"#2b2b2b" if v>0 else "#9a9a9a"}"/>'
    else:
        if ref: o+=f'<polyline points="{" ".join(f"{XT(t):.1f},{Y(v):.1f}" for t,v in ref)}" fill="none" stroke="#8a8a8a" stroke-width="1.2" stroke-dasharray="5 4"/><text x="{XT(ref[-1][0])+5:.1f}" y="{Y(ref[-1][1])-4:.1f}" class="ax">avg</text>'
        o+=f'<polyline points="{" ".join(f"{XT(t):.1f},{Y(v):.1f}" for t,v in pts)}" fill="none" stroke="{INK}" stroke-width="1.4"/>'
    t,v=pts[-1]; o+=f'<circle cx="{XT(t):.1f}" cy="{Y(v):.1f}" r="3.2" fill="#151515" class="{"pulse" if not lag else ""}"/>'
    if endlab: o+=f'<text x="{XT(t)+6:.1f}" y="{Y(v)+4:.1f}" class="lab b">{endlab}</text>'
    return o+xaxis(H)+'</svg>'
def mts(s): return [(pd.Timestamp(m+'-15'),v) for m,v in s.dropna().items() if m>='2018-10']
# ---- ribbon
def ribbon():
    H=70; cw=PW/((T1-T0).days/30.4)
    o=f'<svg width="{W}" height="{H}">{DEFS}'+lagzone(0,H-14)
    for lab,col,on,y in [('Borrowing','a1','P',2),('Private','a2','U',18)]:
        o+=f'<text x="{ML-6}" y="{y+9}" class="ax" text-anchor="end">{lab}</text>'
        for m in idx:
            v=df.loc[m,col]
            if not isinstance(v,str) or (col=='a2' and pd.isna(df.loc[m,'d6'])): continue
            o+=f'<rect x="{XM(m)-cw/2:.1f}" y="{y}" width="{cw+0.3:.1f}" height="11" fill="{"#3a3a3a" if v==on else "#e0e0e0"}"/>'
    y=36; o+=f'<text x="{ML-6}" y="{y+14}" class="ax b" text-anchor="end" fill="{INK}">Regime</text>'
    blocks=[];cur=None
    for m in idx:
        r=df.loc[m,'reg']
        if not isinstance(r,str): continue
        if cur and cur[0]==r: cur[2]=m
        else: cur=[r,m,m]; blocks.append(cur)
    CODE={'repair':'D','infra':'I','reflation':'R','private':'P'}
    for r,a,b in blocks:
        xa=XM(a)-cw/2; xb=XM(b)+cw/2; now=b==L
        o+=f'<rect x="{xa:.1f}" y="{y}" width="{xb-xa:.1f}" height="20" fill="{"#e3ebf6" if now else "#fff"}" stroke="{ACC if now else "#a0a0a0"}" stroke-width="{1.4 if now else .8}"/>'
        t=FULL[r] if xb-xa>150 else SHORT[r] if xb-xa>66 else CODE[r]
        o+=f'<text x="{(xa+xb)/2:.1f}" y="{y+14}" class="lab{" b" if now else ""}" text-anchor="middle" fill="{ACC if now else INK}">{t}</text>'
    return o+'</svg>'
# ---- values
prev=df.iloc[-2]
def delta(v,fmt,good=None,eps=0.05):
    if abs(v)<eps: v=0
    cls='up' if v>0 else 'dn' if v<0 else ''
    return f'<span class="d {cls}">{"▲" if v>0 else "▼" if v<0 else "■"} {fmt(abs(v))}</span>'
io_d=io.iloc[-1]-io.iloc[-2]; y_d=(y10d.iloc[-1]-y10d.iloc[-2])*100
v1=f'<b>{last.share:.0f}%</b> new projects {delta(last.share-prev.share,lambda v:f"{v:.1f} pp")} <i>Oct · MoF</i>'
v2=f'<b>{last.d6:+.2f}</b> pp {delta(last.d6-prev.d6,lambda v:f"{v:.2f}")} <i>Oct · PBoC</i>'
v3=f'<b>{io.iloc[-1]:.1f}</b> CNY/t {delta(io_d,lambda v:f"{v:.1f} ({100*v/io.iloc[-2]:.1f}%)")} <i class=live>{TODAY:%d %b} close</i>'
v4=f'<b>{y10d.iloc[-1]:.3f}%</b> {delta(y_d,lambda v:f"{v:.1f} bp")} <i class=live>{y10d.index[-1]:%d %b}</i>'
p1=panel('c1','Axis 1 · Local govt borrowing going to new projects, 12m, %',v1,chart(mts(df.share),lambda v:f'{v:.0f}',ref=mts(df.thr)),'Net borrowing = new bonds + refinancing that replaces hidden debt. Dashed = average since Oct 2018. Source: Ministry of Finance.')
p2=panel('c2','Axis 2 · Private credit impulse, 6-month change, pp of GDP',v2,chart(mts(df.d6),lambda v:f'{v:+.0f}' if v else '0',bars=True),'Credit excluding government bonds, 12m change, % of GDP. Dark bars = rising. Source: PBoC TSF, NBS GDP.')
iow=io.resample('W').last().dropna(); ydw=y10d.resample('W').last().dropna()
IO_ST={'repair':'underweight','infra':'long','reflation':'long','private':'flat to underweight'}
Y_ST={'repair':' Debt repair → long duration.','infra':'','reflation':'','private':''}
p3=panel('c3','Iron ore futures (DCE), CNY/t',v3,chart(list(iow.items())[:-1]+[(io.index[-1],io.iloc[-1])],lambda v:f'{v:.0f}',lag=False),f'Weekly closes, latest daily. {FULL[last.reg]} → {IO_ST[last.reg]}. Source: Dalian Commodity Exchange via Sina.')
p4=panel('c4','China 10-year government bond yield, %',v4,chart(list(ydw.items())[:-1]+[(y10d.index[-1],y10d.iloc[-1])],lambda v:f'{v:.1f}',lag=False),f'Weekly, latest daily.{Y_ST[last.reg]} Source: ChinaBond via Eastmoney.')

def nbs_yoy(f):
    d=pd.read_csv(RR+f,index_col=0)
    yo=d.iloc[2]; cu=d.iloc[3]
    out={}
    for c in d.columns:
        y,m=c.replace('月','').split('年'); key=f'{y}-{int(m):02d}'
        v=yo[c]
        if pd.isna(v) and int(m)==2: v=cu[c]
        out[key]=v
    s_=pd.Series(out).sort_index().astype(float)
    for k in list(s_.index):
        if k.endswith('-02'):
            j=k[:4]+'-01'
            if j not in s_.index or pd.isna(s_.get(j)): s_[j]=s_[k]
    return s_.sort_index()
cem=nbs_yoy('nbs_cement.csv'); stl=nbs_yoy('nbs_crude_steel.csv')
cem3=cem.rolling(3).mean(); stl3=stl.rolling(3).mean()
def chart2(a,b,fmt,H=112):
    T=6; lo,hi,ticks=-20,20,[-20,-10,0,10,20]; Y=lambda v:T+(H-T)*(1-(max(min(v,hi),lo)-lo)/(hi-lo))
    o=f'<svg width="{W}" height="{H+20}">{DEFS}'+bands(T,H)+lagzone(T,H)
    o+=f'<text x="{XT(pd.Timestamp("2021-06-01")):.1f}" y="{T+10}" class="ax">← 2021 rebound off scale (+50%)</text>'
    for t in ticks: o+=f'<line x1="{ML}" x2="{ML+PW}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{"#9a9a9a" if t==0 else "#ffffff"}" stroke-opacity="{1 if t==0 else .7}"/><text x="{ML-6}" y="{Y(t)+4:.1f}" class="ax" text-anchor="end">{fmt(t)}</text>'
    o+=f'<polyline points="{" ".join(f"{XT(t):.1f},{Y(v):.1f}" for t,v in b)}" fill="none" stroke="#8a8a8a" stroke-width="1.3" stroke-dasharray="4 3"/>'
    o+=f'<polyline points="{" ".join(f"{XT(t):.1f},{Y(v):.1f}" for t,v in a)}" fill="none" stroke="#151515" stroke-width="1.5"/>'
    t,v=a[-1]; t2,v2=b[-1]; up=v>v2
    o+=f'<circle cx="{XT(t):.1f}" cy="{Y(v):.1f}" r="3.2" fill="#151515"/><text x="{XT(t)+6:.1f}" y="{Y(v)+(-3 if up else 11):.1f}" class="lab">cement</text>'
    o+=f'<text x="{XT(t2)+6:.1f}" y="{Y(v2)+(11 if up else -3):.1f}" class="ax">steel</text>'
    return o+xaxis(H)+'</svg>'
c_prev=cem3.iloc[-2]
v5=f'<b>{cem3.iloc[-1]:+.1f}%</b> cement y/y, 3m {delta(cem3.iloc[-1]-c_prev,lambda v:f"{v:.1f} pp")} <i>Oct · NBS</i>'
p5=panel('c5','Construction output · cement and crude steel production, % y/y (3-month avg)',v5,chart2(mts(cem3),mts(stl3),lambda v:f'{v:+.0f}' if v else '0'),'Cement is almost all used in domestic construction; steel output has been capped since 2021, so read it as secondary. Source: NBS.')
G1='<div class=grp><b>1</b> Drivers: what local borrowing pays for, and private credit</div>'
G2='<div class=grp><b>2</b> Transmission: is it turning into construction?</div>'
G3='<div class=grp><b>3</b> Assets: is the market trading it?</div>'

def history():
    rows=''
    for B in reversed(binfo()):
        r,a,b,nm,live,ir,yc=B['r'],B['a'],B['b'],B['n'],B['live'],B['io'],B['y']
        rows+=(f'<tr data-i="{B["i"]}" data-r="{r}" style="{VARS(r)}"><td><i class=sq style="background:{COL[r]};border-color:{BASE[r]}"></i>{SHORT[r]}</td><td class=dt>{mlabel(a)[:3]} {a[2:4]}–{"now" if live else mlabel(b)[:3]+" "+b[2:4]}</td>'
               f'<td class=n>{nm}m</td><td class=n><span class="{"up" if ir>0 else "dn"}">{ir:+.0f}%</span></td><td class=n>{yc:+.0f}</td></tr>')
    return f'<table class=hist><tr><th>Regime</th><th>Period</th><th class=n>Len</th><th class=n>Iron ore</th><th class=n>10y bp</th></tr>{rows}</table>'
# ---- side panel
e_io=659.5; e_y=1.5972
pl_io=100*(e_io-io.iloc[-1])/e_io; pl_y=(e_y-y10d.iloc[-1])*100
def sgn(v,s): return f'<span class="{"up" if v>0 else "dn"}">{v:+.1f}{s}</span>'
def wrow(lab,f,col,reg):
    d=pd.read_csv(f); a,b=d[col].iloc[-1],d[col].iloc[-2]; ch=100*(a/b-1)
    return f'<tr><td>{lab}<br><span class=tiny>{reg}</span></td><td class=n>{a:,.0f}</td><td class=n><span class="{"up" if ch>0 else "dn"}">{ch:+.1f}%</span></td></tr>'
WATCH=(wrow('Rebar futures',RR+'rebar_RB0_daily.csv','close','Infra mini-cycle: long')+wrow('CSI Infrastructure',RR+'csi_infra_399995_daily.csv','close','Infra mini-cycle: long')
 +wrow('CSI 300',RR+'csi300_daily.csv','close','Reflation: long')+wrow('CSI Consumer',RR+'csi_consumer_000932_daily.csv','close','Private-led recovery: long'))
side=f'''<div class=side>
<div class=sh>Current regime</div>
<div class=reg><span class=sw style="background:{COL[last.reg]};border-color:{BASE[last.reg]}"></span>{FULL[last.reg]}</div>
<div class=sub>Since {mlabel(start)} · month {months_in} · confirmed</div><p class=why><b>Why China is here.</b> Over the past 12 months {last.share:.0f}% of net local bond borrowing went to new projects, {abs(last.gap):.0f} pp {'above' if last.gap>0 else 'below'} its {last.thr:.0f}% average; the rest refinanced hidden debt. Private credit is {'picking up' if last.d6>0 else 'slowing'}: the impulse is {last.pimp:+.1f}% of GDP, {last.d6:+.2f} pp over 6 months.</p>
<table class=kv>
<tr><td>Borrowing tilt</td><td class=n>{last.gap:+.0f} pp vs avg</td><td class=st>{"firm" if abs(last.gap)>=2 else "near the line"}</td></tr>
<tr><td>Private credit, 6m</td><td class=n>{last.d6:+.2f} pp</td><td class=st>{"firm" if abs(last.d6)>=0.2 else "near the line"}</td></tr></table>
<div class=flip>Flips if the project share {'falls below' if last.gap>0 else 'tops'} {last.thr:.0f}% or private credit {'turns down' if last.d6>0 else 'turns up'}, for 3 months.</div>
<div class=sh>Regime history <span class=muted>asset moves during each period</span></div>{history()}
<div class=sh>Live trade <span class=muted>opened 27 Nov · scored Nov 2027</span></div>
<table class=kv>
<tr><td>Long 10y CGB</td><td class=n>{e_y:.2f} → {y10d.iloc[-1]:.2f}%</td><td class=n>{sgn(pl_y," bp")}</td></tr>
<tr><td>Underweight iron ore</td><td class=n>{e_io:.0f} → {io.iloc[-1]:.0f}</td><td class=n>{sgn(pl_io,"%")}</td></tr></table>
<div class=sh>Assets for the other regimes</div>
<table class=kv>{WATCH}</table>
<div class=sh>Data feed</div>
<table class=feed>
<tr><td><span class="dot g"></span>Iron ore, rebar futures</td><td>{TODAY:%d %b} close</td></tr>
<tr><td><span class="dot g"></span>China 10y yield</td><td>{y10d.index[-1]:%d %b}</td></tr>
<tr><td><span class="dot"></span>PBoC credit ({NXT})</td><td>{_when(REL["pboc"])}</td></tr>
<tr><td><span class="dot"></span>NBS cement, steel ({NXT})</td><td>{_when(REL["nbs"])}</td></tr>
<tr><td><span class="dot"></span>MoF local bonds ({NXT})</td><td>{_when(REL["mof"])}</td></tr></table>


</div>'''
# ---- map + explanation (reuse v2 qmap with smaller size)
def qmap():
    S=380; m0=36; P=S-2*m0
    d=df.loc[idx].dropna(subset=['gap','d6'])
    xl=np.ceil(max(abs(d.gap.min()),abs(d.gap.max()))*1.08/5)*5; yl=np.ceil(max(abs(d.d6.min()),abs(d.d6.max()))*1.08)
    X_=lambda v: m0+P*(v+xl)/(2*xl); Y_=lambda v: m0+P*(1-(v+yl)/(2*yl))
    o=f'<svg width="{S+30}" height="{S+44}" id="map">'
    q={'private':(m0,m0),'reflation':(X_(0),m0),'repair':(m0,Y_(0)),'infra':(X_(0),Y_(0))}
    LBL={'private':['Private-led recovery'],'reflation':['Reflation'],'repair':['Debt repair'],'infra':['Infrastructure','mini-cycle']}
    for k,(qx,qy) in q.items():
        w=(X_(0)-m0) if k in('private','repair') else (m0+P-X_(0)); h=(Y_(0)-m0) if k in('private','reflation') else (m0+P-Y_(0))
        o+=f'<g class="q" data-r="{k}" style="{VARS(k)}"><rect class=qf x="{qx:.1f}" y="{qy:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{COL[k]}"/>'
        left=k in('private','repair'); tx=qx+10 if left else qx+w-10; anc='start' if left else 'end'
        top=k in('private','reflation'); lines=LBL[k]
        for j,t in enumerate(lines):
            ty=qy+20+15*j if top else qy+h-12-15*(len(lines)-1-j)
            o+=f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anc}" class="qt">{t}</text>'
        o+='</g>'
    for k,(qx,qy) in q.items():
        w=(X_(0)-m0) if k in('private','repair') else (m0+P-X_(0)); h=(Y_(0)-m0) if k in('private','reflation') else (m0+P-Y_(0))
        o+=f'<rect class=qg data-r="{k}" style="{VARS(k)}" x="{qx+2:.1f}" y="{qy+2:.1f}" width="{w-4:.1f}" height="{h-4:.1f}" fill="none" stroke-width="2.5" pointer-events="none"/>'
    k=last.reg; qx,qy=q[k]; w=(X_(0)-m0) if k in('private','repair') else (m0+P-X_(0)); h=(Y_(0)-m0) if k in('private','reflation') else (m0+P-Y_(0))
    o+=f'<rect x="{qx+1.5:.1f}" y="{qy+1.5:.1f}" width="{w-3:.1f}" height="{h-3:.1f}" fill="none" stroke="#1a1a1a" stroke-width="3" pointer-events="none"/>'
    o+=f'<line x1="{X_(0):.1f}" x2="{X_(0):.1f}" y1="{m0}" y2="{m0+P}" stroke="#8a8a8a"/><line x1="{m0}" x2="{m0+P}" y1="{Y_(0):.1f}" y2="{Y_(0):.1f}" stroke="#8a8a8a"/>'
    for m,r in d.iloc[:-12].iterrows(): o+=f'<circle cx="{X_(r.gap):.1f}" cy="{Y_(r.d6):.1f}" r="2.6" fill="#b0b0b0" pointer-events="none"/>'
    t=d.iloc[-12:]; pts=' '.join(f'{X_(r.gap):.1f},{Y_(r.d6):.1f}' for m,r in t.iterrows())
    o+=f'<polyline points="{pts}" fill="none" stroke="#444" stroke-width="1.2" pointer-events="none"/>'
    for m,r in t.iloc[:-1].iterrows(): o+=f'<circle cx="{X_(r.gap):.1f}" cy="{Y_(r.d6):.1f}" r="2.8" fill="#444" pointer-events="none"/>'
    r=t.iloc[-1]; o+=f'<circle cx="{X_(r.gap):.1f}" cy="{Y_(r.d6):.1f}" r="5.5" fill="#111" stroke="#fff" stroke-width="1.5"/><text x="{X_(r.gap)+9:.1f}" y="{Y_(r.d6)+4:.1f}" class="lab b">{mlabel(L)}</text>'
    r0=t.iloc[0]; o+=f'<text x="{X_(r0.gap)-4:.1f}" y="{Y_(r0.d6)-7:.1f}" class="ax" text-anchor="middle">{mlabel(t.index[0])}</text>'
    o+=f'<text x="{m0}" y="{m0+P+16}" class="ax">← debt repair</text><text x="{m0+P}" y="{m0+P+16}" class="ax" text-anchor="end">new projects →</text><text x="{m0+P/2}" y="{m0+P+31}" class="ax" text-anchor="middle">New-project share minus its long-run average, pp</text>'
    o+=f'<text transform="translate({m0-14},{m0+P/2}) rotate(-90)" class="ax" text-anchor="middle">← falling · private credit, 6m change, pp · rising →</text>'
    return o+'</svg>'
MAPKEY='<div class=mapkey><span><i class=g></i>One past month</span><span><i class=k></i>Path over the last 12 months</span><span><i class=big></i>Latest month</span><span><i class=box></i>Current regime</span></div>'

ev=df.loc[idx].dropna(subset=['reg','iron_f12','y10_f12'])
R=RR
for f,c in [('csi_consumer_000932_daily.csv','cons'),('csi_infra_399995_daily.csv','infx')]:
    z=pd.read_csv(R+f,parse_dates=['date']).set_index('date').close; zm=z.groupby(z.index.strftime('%Y-%m')).mean()
    df[c+'_f12']=100*(zm.shift(-12)/zm-1)
ev=df.loc[ev.index]
EVSPAN=f'{ev.index[0][:4]}–{ev.index[-1][2:4]}'
ORDER=['reflation','infra','private','repair']
LEGS={'repair':[('10y yield falls','y10_f12',-1),('Iron ore falls','iron_f12',-1)],
 'infra':[('Iron ore rises','iron_f12',1),('CSI Infrastructure rises','infx_f12',1)],
 'reflation':[('Iron ore rises','iron_f12',1)],
 'private':[('CSI Consumer rises','cons_f12',1),('Iron ore flat to down','iron_f12',-1)]}
def stat(k):
    e=ev[ev.reg==k]; return len(e),e.iron_f12.mean(),e.y10_f12.mean()
def bars(col,unit,title,k,fmt):
    vals={r:ev[ev.reg==r][col].mean() for r in ORDER}; allv=ev[col].mean()
    W2=330; L2=86; bw=W2-L2-58; mx=max(abs(v) for v in list(vals.values())+[allv])
    o=f'<div class=bt>{title}</div><svg width="{W2}" height="{len(ORDER)*20+26}">'
    zx=L2+bw/2
    for i,r in enumerate(ORDER):
        v=vals[r]; y=4+i*20; x=zx+min(0,v)/mx*bw/2; w=abs(v)/mx*bw/2
        o+=f'<text x="{L2-6}" y="{y+11}" class="ax{" b" if r==k else ""}" text-anchor="end" fill="#333">{SHORT[r]}</text>'
        o+=f'<rect x="{x:.1f}" y="{y}" width="{max(w,1):.1f}" height="14" fill="{COL[r]}" stroke="{"#1a1a1a" if r==k else BASE[r]}" stroke-width="{1.6 if r==k else .8}"/>'
        o+=f'<text x="{W2-2}" y="{y+11}" class="ax{" b" if r==k else ""}" text-anchor="end" fill="#333">{fmt(v)}</text>'
    ya=4+len(ORDER)*20; ax_=zx+allv/mx*bw/2
    o+=f'<line x1="{zx:.1f}" x2="{zx:.1f}" y1="0" y2="{ya}" stroke="#999"/><line x1="{ax_:.1f}" x2="{ax_:.1f}" y1="0" y2="{ya}" stroke="#555" stroke-dasharray="3 3"/><text x="{ax_:.1f}" y="{ya+13}" class="ax" text-anchor="middle">all months {fmt(allv)}</text>'
    return o+'</svg>'
EXEC={
 'repair':[('Long 10y China govt bonds','10-year CGB futures (T, CFFEX); or cash 10y CGBs via Bond Connect; an onshore 10y CGB ETF for small accounts'),
           ('Underweight iron ore','Short iron ore futures (DCE, open to foreign traders; or SGX 62% Fe offshore); or underweight steelmakers in an equity book')],
 'infra':[('Long iron ore','Iron ore futures (DCE or SGX 62% Fe)'),('Long rebar','Rebar futures (SHFE)'),('Long construction stocks','ETF tracking CSI Infrastructure (399995)')],
 'reflation':[('Long commodities','Iron ore and copper futures (DCE, SHFE or SGX/LME)'),('Long China equities','CSI 300 futures (IF, CFFEX) or a CSI 300 ETF')],
 'private':[('Long consumer stocks','ETF tracking CSI Consumer (000932)'),('Iron ore','Neutral; no position')]}
def expl(k):
    n,a,c=stat(k); now=k==last.reg
    why=('' if now else
         f'<p class=dim>Not the current regime. China moves here if the project share {"is above" if k in ("infra","reflation") else "is below"} {last.thr:.0f}% and private credit {"is rising" if k in ("reflation","private") else "is falling"} for 3 months.</p>')
    ex=''.join(f'<tr><td class=lg>{l}</td><td>{i}</td></tr>' for l,i in EXEC[k])
    return (f'<div class=eh><span class=reg2>{FULL[k]}</span>{" <span class=cur>current</span>" if now else ""}</div><p>{MEAN[k]}</p>{why}'
     f'<div class=trade><span>Trade</span>{TRADE[k]}</div>'
     f'<table class=kv><tr><td>Months in this regime, {EVSPAN}</td><td class=n>{n}</td></tr><tr><td>Iron ore, next 12m (avg · share up)</td><td class=n>{a:+.1f}% · {100*(ev[ev.reg==k].iron_f12>0).mean():.0f}%</td></tr><tr><td>10y yield, next 12m (avg)</td><td class=n>{c:+.0f} bp</td></tr></table>'
     f'<p class=ps>All months: iron ore {ev.iron_f12.mean():+.1f}%, 10y {ev.y10_f12.mean():+.0f} bp. Small samples; a sense check, not proof.</p>'
     f'<div class=bt>How to execute</div><table class="kv ex">{ex}'
     f'<tr><td class=lg>Sizing</td><td>Equal risk per leg: size each so its daily volatility is similar (iron ore moves far more than bond yields).</td></tr>'
     f'<tr><td class=lg>Entry</td><td>Once the regime is confirmed (3 months in a row); the call and entry prices go into the call log.</td></tr>'
     f'<tr><td class=lg>Exit</td><td>When another regime is confirmed, or after 12 months, when the call is scored.</td></tr>'
     f'<tr><td class=lg>Risk limits</td><td>Suggested: review a leg if it moves against you by about 2 standard deviations of its 3-month move (on 2024-26 data: about 30 bp on the 10y, 17% on iron ore).</td></tr></table>')
EXP={k:expl(k) for k in FULL}
LEGEND='<div class=legend><span class=lt>Shading = regime</span>'+''.join(f'<span class=li data-r="{k}" style="{VARS(k)}"><i style="background:{COL[k]};border-color:{BASE[k]}"></i>{FULL[k]}</span>' for k in ['reflation','infra','private','repair'])+'<span class=li><i class=hz></i>Awaiting data</span></div>'
css=(HERE/'style.css').read_text()
page=f'''<!DOCTYPE html><html><head><meta charset=utf-8><title>China credit regime tracker</title><meta name=viewport content="width=1220"><meta name=description content="Live tracker of China's credit regime: is local government borrowing funding new projects or repaying old debt, and is private credit growing? Four regimes, four trades."><meta property="og:title" content="China credit regime tracker"><meta property="og:description" content="Is local government borrowing going into new projects or repaying old debt, and is private credit growing? Four regimes, four trades. Updated daily."><link rel=preconnect href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel=stylesheet><style>{css}</style></head><body><main>
<header><div><h1>China credit regime tracker</h1><p class=dek>Is local government borrowing going into new projects or repaying old debt, and is private credit growing? Four regimes, four trades.</p></div>
<div class=status><div><span class="dot g pulse"></span><b>Live</b> · prices {TODAY:%d %b %Y} close</div><div>Credit and bond data to {mlabel(L)} · {NEXTREL}</div></div></header>
<div class=grid><div class=charts>
{LEGEND}
{G1}{p1}{p2}{G2}{p5}{G3}{p3}{p4}</div>{side}</div>
<div class=grid2><div class=pnl><div class=ph><span class=pt>Regime map</span><span class=pv><i>click a quadrant to read it</i></span></div>{qmap()}{MAPKEY}</div><div class=pnl id=exp></div></div>
<footer>Method: regime changes only after 3 months in a row. Data: Ministry of Finance, PBoC, NBS, DCE, ChinaBond. Code and data: <a href="https://github.com/aliphatic-banana/china-credit-impulse">github.com/aliphatic-banana/china-credit-impulse</a> · <a href="impulse.html">Credit impulse detail</a> · Updated {dt.datetime.now(dt.timezone(dt.timedelta(hours=8))):%d %b %Y %H:%M} CST · by Zehan</footer>
<div id=tip></div></main><script>const EXP={json.dumps(EXP)};const NOW="{last.reg}";
const BLK={json.dumps([dict(r=B['r'],p=B['p'],n=B['n'],io=round(B['io']),y=round(B['y']),live=B['live']) for B in binfo()])};
const NM={json.dumps(FULL)};const QN={json.dumps({k:stat(k)[0] for k in FULL})};
{{
const $=(q)=>[...document.querySelectorAll(q)],tip=document.getElementById('tip'),ch=document.querySelector('.charts');
const clear=()=>{{$('.hot').forEach(e=>e.classList.remove('hot'));ch.classList.remove('hl');tip.style.opacity=0}};
const on=(q)=>$(q).forEach(e=>e.classList.add('hot'));
const sg=(v,u)=>`<span class="${{v>0?'up':'dn'}}">${{v>0?'+':''}}${{v}}${{u}}</span>`;
const move=(e)=>{{const x=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8);tip.style.left=x+'px';tip.style.top=(e.clientY+16)+'px'}};
function block(i){{clear();ch.classList.add('hl');on(`.band[data-i="${{i}}"]`);on(`.hist tr[data-i="${{i}}"]`);on(`.li[data-r="${{BLK[i].r}}"]`);on(`.qg[data-r="${{BLK[i].r}}"]`)}}
function regime(r){{clear();ch.classList.add('hl');on(`.band[data-r="${{r}}"]`);on(`.hist tr[data-r="${{r}}"]`);on(`.li[data-r="${{r}}"]`);on(`.q[data-r="${{r}}"]`);on(`.qg[data-r="${{r}}"]`)}}
$('.band').forEach(b=>{{const i=+b.dataset.i,B=BLK[i];
 b.addEventListener('mouseenter',e=>{{block(i);tip.innerHTML=`<b>${{NM[B.r]}}</b><div class=tp>${{B.p}} · ${{B.n}} months${{B.live?' · ongoing':''}}</div><div>Iron ore ${{sg(B.io,'%')}} · 10y ${{sg(B.y,' bp')}}</div>`;tip.style.opacity=1;move(e)}});
 b.addEventListener('mousemove',move);b.addEventListener('mouseleave',clear)}});
$('.hist tr[data-i]').forEach(t=>{{t.addEventListener('mouseenter',()=>block(+t.dataset.i));t.addEventListener('mouseleave',clear)}});
$('.li[data-r]').forEach(t=>{{t.addEventListener('mouseenter',()=>regime(t.dataset.r));t.addEventListener('mouseleave',clear)}});
$('#map g.q').forEach(g=>{{const r=g.dataset.r;
 g.addEventListener('mouseenter',e=>{{regime(r);tip.innerHTML=`<b>${{NM[r]}}</b><div class=tp>${{QN[r]}} months in {EVSPAN}${{r===NOW?' · current':''}}</div><div class=tp>Click to read the trade</div>`;tip.style.opacity=1;move(e)}});
 g.addEventListener('mousemove',move);g.addEventListener('mouseleave',clear);g.addEventListener('click',()=>show(r))}});
function show(r){{document.getElementById('exp').innerHTML=EXP[r];$('#map g.q').forEach(g=>g.classList.toggle('sel',g.dataset.r===r))}}
window.show=show;show(NOW);
}}</script></body></html>'''
(Path(ROOT)/'docs'/'index.html').write_text(page); print('wrote docs/index.html; latest prices',TODAY.date(),'credit data to',L)
