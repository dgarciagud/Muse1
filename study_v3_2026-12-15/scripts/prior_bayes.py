"""Prior bayesiano con OSAP 1972-07..2011-12 (sin microcaps), cubierto de mercado. No lee nada posterior a 2011."""
import sys
from pathlib import Path
import numpy as np, pandas as pd, yfinance as yf
sys.path.insert(0,'/home/claude'); import contraste_osap as co
_, g = co.descarga_osap(Path(__file__).resolve().parents[2]/'study_2026-12-14'/'data'/'osap')
H='BM EP PayoutYield RoE GP IdioVolAHT Mom12m High52 EarningsSurprise RevenueSurprise Accruals AssetGrowth grcapx3y NetDebtFinance'.split()
V='NOA LRreversal ChAssetTurnover Investment GrSaleToGrOverhead ChNWC PS ChTax PctAcc MomSeason Coskewness ReturnSkew VolumeTrend PriceDelaySlope Illiquidity'.split()
F=H+V; w=g.loc['1972-07':'2011-12',F].apply(pd.to_numeric,errors='coerce')
m=yf.download('^GSPC',start='1972-05-01',end='2012-01-05',progress=False,auto_adjust=False)['Close'].squeeze()
m=(m.groupby(m.index.to_period('M')).last().pct_change()*100).reindex(w.index); print('meses',len(w),'mercado',m.notna().sum())
b=w.apply(lambda x:x.cov(m)/m.var()); r=w-np.outer(m,b); C=r.corr(); n=len(r)
print('max corr 1972-2011',C.abs().where(~np.eye(len(F),dtype=bool)).max().max())
e=np.linalg.eigvalsh(C.values); print('n efectivo',e.sum()**2/(e**2).sum())
sr=r.mean()/r.std()*12**.5; se=(12/n)**.5; tau2=max(sr.var()-se**2,0); k=tau2/(tau2+se**2)
eb=sr.mean()+k*(sr-sr.mean()); pri=.5*eb; sd=np.hypot(.5*se*k**.5,.15)
print('se',se,'k',k,'media SR',sr.mean(),'sd prior',sd)
R=.5*C.values+.5*np.eye(len(F))
def pesos(mu,R):
    x=np.clip(np.linalg.solve(R,mu),0,None)
    for _ in range(200):
        x/=x.sum(); y=np.minimum(x,.10)
        if abs(y.sum()-1)<1e-12: break
        l=y<.10; y[l]+=(1-y.sum())*(y[l]/y[l].sum() if y[l].sum()>0 else 1/l.sum()); x=y
    return x
def informe(S,l):
    i=[F.index(a) for a in S]; x=pesos(pri.values[i],R[np.ix_(i,i)]); P=C.values[np.ix_(i,i)]
    print(l,'pesos>0:',(x>0).sum(),'SR prior compuesto',round(x@pri.values[i]/np.sqrt(x@P@x),2)); return pd.Series(x,S)
x=informe(F,'29'); y=informe([a for a in F if a not in('GP','Accruals','NetDebtFinance')],'26')
print(pd.DataFrame({'sr':sr,'prior':pri,'w29':x,'w26':y}).round(3).sort_values('w29',ascending=False).to_string())
T=14.9; print('peso del dato tras 15 anos', sd**2/(sd**2+1/T))
