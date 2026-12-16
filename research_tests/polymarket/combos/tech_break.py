import pandas as pd, gzip, json, re
g=pd.read_pickle('tech/combos.pkl')
P=pd.DataFrame([{k:v for k,v in json.loads(l).items() if k!='legs'} for l in gzip.open('tech/combo_pos.jsonl.gz','rt')]).set_index('combo_condition_id')
g['status']=P.status.reindex(g.index).fillna('GONE')
g['miss']=(g.nred==0)&(g.status=='GONE')
ES=("Counter-Strike","Dota","LoL","League of Legends","Valorant","Call of Duty","Rainbow","Overwatch","Honor of Kings","Mobile Legends","StarCraft","Rocket League")
def legs(t): return [s.strip() for s in t.split(" AND ")]
def is_tennis(l): return (": " in l) and re.search(r" vs (?!\.)", l) and " vs. " not in l and not l.startswith(ES) and "(BO" not in l
g['nlegs']=g.title.map(lambda t: len(legs(t)))
g['ten']=g.title.map(lambda t: sum(bool(is_tennis(l)) for l in legs(t)))
g['cls']=g.apply(lambda r: 'all tennis' if r.ten==r.nlegs else ('some tennis' if r.ten>0 else 'no tennis'),axis=1)
k=g[~g.miss & (g.status!='OPEN')].copy(); k['pnl']=k.red+k.sell-k.buy
k['m']=k['first'].dt.strftime('%Y-%m')
def s(x): return pd.Series({'combos':len(x),'cost':x.buy.sum(),'pnl':x.pnl.sum(),'pct':100*x.pnl.sum()/x.buy.sum(),'c_per_share':100*x.pnl.sum()/x.sh.sum()})
print(k.groupby('m').apply(s).round(2).to_string())
print(k.groupby('cls').apply(s).round(2).to_string())
print(k.groupby(['m','cls']).apply(s).round(2).to_string())
k['lb']=pd.cut(k.nlegs,[1,2,3,5,10,60]); print(k.groupby('lb').apply(s).round(2).to_string())
# weekly
k['w']=k['first'].dt.to_period('W').astype(str); print(k[k['first']>='2026-10-01'].groupby('w').apply(s).round(2).to_string())
print(g[g.cls!='no tennis'].title.sample(5,random_state=1).str[:160].to_string())
