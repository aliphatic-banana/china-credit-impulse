# One-off collection script for raw/regime/local_bonds_{monthly,ytd}.csv (Dec 2026).
# Ran on working copies in /tmp; the release texts it parsed are saved in raw/regime/sources/local_bond_release_texts.json.
import json,re,sys
N=r'(\d+(?:\.\d+)?)'
def norm(t):
    for a,b in [('—','-'),('－','-'),('–','-'),('，',','),('：',':'),('；',';'),('（','('),('）',')'),('份',''),(' ',''),('　',''),('\xa0','')]: t=t.replace(a,b)
    return re.sub(r'\s+','',t)
def f(p,s):
    m=re.search(p,s); return float(m.group(1)) if m else None
def issuance(s):
    r={}
    r['total']=f(r'发行地方政府债券(?:合计)?'+N+'亿元',s) or f(r'地方政府债券合计'+N+'亿元',s)
    r['new']=f(r'新增(?:地方政府)?债券'+N+'亿元',s)
    r['new_general']=f(r'新增一般债券'+N,s) or f(r'新增(?:地方政府)?债券\d+(?:\.\d+)?亿元(?:\([^)]*\))?,其中(?:发行)?一般债券'+N,s)
    r['new_special']=f(r'新增专项债券'+N,s) or f(r'新增(?:地方政府)?债券\d+(?:\.\d+)?亿元(?:\([^)]*\))?,其中(?:发行)?一般债券\d+(?:\.\d+)?亿元[,、](?:发行)?专项债券'+N,s)
    r['refi']=f(r'(?:置换债券和)?再融资债券(?:\([^)]*\))?'+N+'亿元',s)
    if r['refi'] is None: r['refi']=f(r'置换债券'+N+'亿元',s)
    r['refi_general']=f(r'再融资债券\d+(?:\.\d+)?亿元(?:\([^)]*\))?,其中(?:发行)?一般债券'+N,s)
    r['refi_special']=f(r'再融资债券\d+(?:\.\d+)?亿元(?:\([^)]*\))?,其中(?:发行)?一般债券\d+(?:\.\d+)?亿元[,、](?:发行)?专项债券'+N,s)
    if '全部为再融资债券' in s:
        r['refi']=r['total']; r['new']=0.0
        r['refi_general']=f(r'发行一般债券'+N,s); r['refi_special']=f(r'发行专项债券'+N,s)
    if '全部为新增债券' in s: r['new']=r['total']; r['refi']=0.0
    if '未发行新增债券' in s: r['new']=0.0
    if '全部是置换债券' in s: r['refi']=r['total']; r['new']=0.0
    if '全部是新增债券' in s: r['new']=r['total']; r['refi']=0.0
    return r
def parse(title,txt):
    y,m=map(int,re.search(r'(20\d\d)年(\d{1,2})月',title).groups())
    paras=[norm(x) for x in txt.split('\n')]
    cut=[i for i,x in enumerate(paras) if x.startswith('二、')]
    paras=[x for x in paras[:cut[0] if cut else None] if x]
    mon=dict(year=y,month=m,ytd=False); ytd=dict(year=y,month=m,ytd=True)
    # split into paragraphs by sentence end
    for s in paras:
        if '亿元' not in s or '利息' in s and '偿还本金' not in s: continue
        if '偿还本金' in s or '无地方政府债券到期' in s:
            a=f(r'(?<!当月)到期偿还本金'+N,s)
            if a is not None: ytd.setdefault('maturities',a)
            b=f(r'当月到期偿还本金'+N,s)
            if b is not None: mon.setdefault('maturities',b)
            c=f(r'发行再融资债券偿还本金'+N,s); fz=f(r'安排财政资金等偿还本金'+N,s)
            if c is not None:
                if b is not None and fz is not None and abs(c+fz-b)<2 and abs(c+fz-(a or 0))>=2: mon.setdefault('maturities_by_refi',c)
                else: ytd.setdefault('maturities_by_refi',c)
            if '当月无地方政府债券到期' in s: mon['maturities']=0.0
            continue
        head=re.sub(r'^.*?(?:显示|下同\)?),?','',s)[:25] if '中新社' in s[:30] or '公布的' in s[:60] else s[:25]
        is_ytd=bool(re.search(r'1(?:-|至)\d+月',head)) or '累计' in head
        is_mon=(not is_ytd) and (bool(re.search(r'%d年%d月,'%(y,m),head)) or bool(re.search(r'(?:^|今年|电\)?,?)%d月,?全国'%m,s[:80])) or bool(re.search(r'^%d月,'%m,head)))
        if not (is_ytd or is_mon): continue
        r=issuance(s); tgt=ytd if is_ytd else mon
        for k,v in r.items():
            if v is not None and k not in tgt: tgt[k]=v
    if m==1:
        for k,v in list(mon.items()): ytd.setdefault(k,v)
        for k,v in list(ytd.items()): mon.setdefault(k,v)
    return [mon,ytd]
if __name__=='__main__':
    import pandas as pd
    pages=json.load(open(sys.argv[1])); rows=[]
    for t,v in pages.items():
        if not re.search(r'20\d\d年\d+月地方政府债',t): continue
        for r in parse(t,v['text']): r['src']=v['url']; rows.append(r)
    d=pd.DataFrame(rows).sort_values(['year','month','ytd'])
    d.to_csv(sys.argv[2],index=False)
    pd.set_option('display.width',250)
    print(d.drop(columns=['src']).to_string())
