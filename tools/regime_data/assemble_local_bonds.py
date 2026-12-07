# One-off collection script for raw/regime/local_bonds_{monthly,ytd}.csv (Dec 2026).
# Ran on working copies in /tmp; the release texts it parsed are saved in raw/regime/sources/local_bond_release_texts.json.
import json,pandas as pd,numpy as np
C=['total','new','new_general','new_special','refi','refi_general','refi_special','maturities','maturities_by_refi']
recs=[]  # (year,month,ytd,dict,src,quality)
def add(df,q):
    for _,r in df.iterrows():
        recs.append((int(r.year),int(r.month),bool(r.ytd),{c:r.get(c) for c in C if c in r and pd.notna(r.get(c))},r.src,q))
add(pd.read_csv('mof_rows.csv'),1)
add(pd.read_csv('sina_rows.csv'),2)
nd=json.load(open('/tmp/ndrc/rows_ndrc.json'))
for r in nd:
    d={c:r[c] for c in C if r.get(c) is not None}
    if 'refi' not in d and r.get('swap_or_refi') is not None: d['refi']=r['swap_or_refi']
    recs.append((r['year'],r['month'],r['ytd'],d,r['src'],3))
M='https://yss.mof.gov.cn/zhuantilanmu/dfzgl/sjtj/201901/t20190123_3131019.htm'
recs+= [(2018,12,False,dict(total=638,new=475,refi=163),M,1),(2018,12,True,dict(total=41652,new=21705,refi=19947),M,1)]
Z='https://zwgls.mof.gov.cn/tjsj/202511/t20251128_3977820.htm'
recs+= [(2025,10,False,dict(total=5680,new=3132,new_general=183,new_special=2949,refi=2548,refi_general=1552,refi_special=996,maturities=2569),Z,2),
        (2025,10,True,dict(total=91137,new=46746,new_general=6940,new_special=39806,refi=44391,refi_general=15352,refi_special=29039,maturities=26432,maturities_by_refi=22689),Z,2)]
S='https://cj.sina.com.cn/articles/view/5993531560/1653e08a802001l3ug'
recs+= [(2026,3,False,dict(total=10843,new=3853,new_general=496,new_special=3357,refi=6990,refi_general=2619,refi_special=4371,maturities=4191),S,2),
        (2026,3,True,dict(total=31059,new=14199,new_general=2600,new_special=11599,refi=16860,refi_general=4749,refi_special=12111,maturities=6702,maturities_by_refi=5806),S,2)]
CN='https://www.cnfin.com/zs-lb/detail/20261127/4501414_1.html'
recs+= [(2026,10,False,dict(total=6638,new=3484,new_general=204,new_special=3280,refi=3154,refi_general=1401,refi_special=1753,maturities=2994),CN,2),
        (2026,10,True,dict(total=94720,new=45777,new_general=6866,new_special=38911,refi=48943,refi_general=16380,refi_special=32563,maturities=32770,maturities_by_refi=28243),CN,2)]
# merge by quality
val={}; src={}
for y,m,t,d,s,q in sorted(recs,key=lambda x:x[5]):
    k=(y,m,t)
    for c,v in d.items():
        if (k,c) not in val: val[(k,c)]=float(v); src[(k,c)]=s
        elif abs(val[(k,c)]-float(v))>2: print('CONFLICT',k,c,val[(k,c)],v,s)
der=set()
def g(k,c):
    if k[1]==0 and k[2]: return 0.0
    return val.get((k,c))
def put(k,c,v):
    val[(k,c)]=round(v,2); src[(k,c)]='derived'; der.add((k,c))
years=range(2017,2027)
for it in range(6):
    for y in years:
        for m in range(1,13):
            if (y,m)>(2026,10): continue
            for c in C:
                Mk,Yk,Pk=(y,m,False),(y,m,True),(y,m-1,True)
                if m==1:
                    if g(Mk,c) is None and g(Yk,c) is not None: put(Mk,c,g(Yk,c))
                    if g(Yk,c) is None and g(Mk,c) is not None: put(Yk,c,g(Mk,c))
                if g(Mk,c) is None and g(Yk,c) is not None and g(Pk,c) is not None: put(Mk,c,g(Yk,c)-g(Pk,c))
                if g(Yk,c) is None and g(Pk,c) is not None and g(Mk,c) is not None: put(Yk,c,g(Pk,c)+g(Mk,c))
                if m<12 and g(Yk,c) is None and g((y,m+1,True),c) is not None and g((y,m+1,False),c) is not None:
                    put(Yk,c,g((y,m+1,True),c)-g((y,m+1,False),c))
            for k in [(y,m,False),(y,m,True)]:
                T,Nw,R=g(k,'total'),g(k,'new'),g(k,'refi')
                if T is None and Nw is not None and R is not None: put(k,'total',Nw+R)
                if Nw is None and T is not None and R is not None: put(k,'new',T-R)
                if R is None and T is not None and Nw is not None: put(k,'refi',T-Nw)
                for a,b,cc in [('new_general','new_special','new'),('refi_general','refi_special','refi')]:
                    A,B,CC=g(k,a),g(k,b),g(k,cc)
                    if A is None and B is not None and CC is not None: put(k,a,CC-B)
                    if B is None and A is not None and CC is not None: put(k,b,CC-A)
def table(ytd):
    rows=[]
    for y in years:
        for m in range(1,13):
            if (y,m)>(2026,10) or (y,m)<(2017,11): continue
            k=(y,m,ytd); r=dict(date='%d-%02d'%(y,m))
            for c in C: r[c]=g(k,c)
            have=[c for c in C if r[c] is not None]
            r['swap_refinancing']=r['refi']-r['maturities_by_refi'] if r['refi'] is not None and r['maturities_by_refi'] is not None else None
            r['derived_fields']=';'.join(c for c in C if (k,c) in der)
            ss=sorted({src[(k,c)] for c in have if src[(k,c)]!='derived'})
            r['source']=' | '.join(ss)
            rows.append(r)
    return pd.DataFrame(rows)
mo=table(False); yt=table(True)
mo.to_csv('local_bonds_monthly.csv',index=False); yt.to_csv('local_bonds_ytd.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
print(mo.drop(columns=['source']).to_string())
# checks
print('\nCHECK sum of months vs Dec YTD')
for y in range(2018,2026):
    s=mo[mo.date.str.startswith(str(y))][['total','new','refi']].sum(min_count=12)
    d=yt[yt.date==f'{y}-12'][['total','new','refi']].iloc[0]
    print(y, dict(s.round(0)), dict(d))
