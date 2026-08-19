import itertools, math, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests
import streamlit as st

st.set_page_config(page_title='Lotofácil Radar ∞ Quant', page_icon='🎯', layout='wide')
API='https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil'
DATA=Path('data/lotofacil.csv')
NUMS=list(range(1,26))

def parse_json(j):
    dezenas=j.get('listaDezenas') or j.get('dezenas') or j.get('dezenasSorteadasOrdemSorteio')
    concurso=j.get('numero') or j.get('concurso') or j.get('numeroConcurso')
    if not dezenas or not concurso: return None
    nums=sorted(int(str(x)) for x in dezenas)
    if len(nums)!=15 or len(set(nums))!=15 or not all(1<=x<=25 for x in nums): return None
    return {'concurso':int(concurso),'data':str(j.get('dataApuracao') or j.get('data') or j.get('dataSorteio') or ''),**{f'n{i+1}':nums[i] for i in range(15)}}

@st.cache_data(ttl=3600)
def latest():
    r=requests.get(API,timeout=20,headers={'User-Agent':'LotofacilRadarQuant/1.0','Accept':'application/json'})
    r.raise_for_status(); return parse_json(r.json())

def get_one(c):
    try:
        r=requests.get(f'{API}/{c}',timeout=15,headers={'User-Agent':'LotofacilRadarQuant/1.0','Origin':'https://loterias.caixa.gov.br','Accept':'application/json'})
        return parse_json(r.json()) if r.ok else None
    except Exception: return None

def get_recent(n):
    last=latest()['concurso']; rows=[]
    for c in range(max(1,last-n+1),last+1):
        x=get_one(c)
        if x: rows.append(x)
    return pd.DataFrame(rows).sort_values('concurso').reset_index(drop=True)

def normalize(df):
    low={str(c).strip().lower():c for c in df.columns}
    cc=next((low[k] for k in ['concurso','numero'] if k in low),None)
    dc=next((low[k] for k in ['data','datasorteio','data_sorteio'] if k in low),None)
    if cc is None: raise ValueError("CSV precisa de uma coluna 'concurso'.")
    ncols=[low[f'n{i}'] for i in range(1,16)] if all(f'n{i}' in low for i in range(1,16)) else None
    if ncols:
        out=pd.DataFrame({'concurso':pd.to_numeric(df[cc],errors='coerce'),'data':df[dc].astype(str) if dc else ''})
        for i,c in enumerate(ncols,1): out[f'n{i}']=pd.to_numeric(df[c],errors='coerce')
    else:
        zc=next((low[k] for k in ['dezenas','numeros','números'] if k in low),None)
        if zc is None: raise ValueError('Use n1..n15 ou uma coluna dezenas.')
        rows=[]
        for _,r in df.iterrows():
            raw=str(r[zc]).replace(',',' ').replace(';',' ').split(); nums=[int(x) for x in raw if x.isdigit()]
            if len(nums)==15 and len(set(nums))==15 and all(1<=x<=25 for x in nums):
                nums=sorted(nums); rows.append({'concurso':int(r[cc]),'data':str(r[dc]) if dc else '',**{f'n{i+1}':nums[i] for i in range(15)}})
        out=pd.DataFrame(rows)
    if out.empty: raise ValueError('Nenhum concurso válido encontrado.')
    out=out.dropna(subset=['concurso']).copy(); out['concurso']=out['concurso'].astype(int)
    for i in range(1,16): out[f'n{i}']=pd.to_numeric(out[f'n{i}'],errors='coerce')
    out=out.dropna().copy()
    for i in range(1,16): out[f'n{i}']=out[f'n{i}'].astype(int)
    return out.sort_values('concurso').drop_duplicates('concurso').reset_index(drop=True)

def features(df):
    rows=[]; prev=set()
    for _,r in df.iterrows():
        ns=[int(r[f'n{i}']) for i in range(1,16)]; runs=[]; cur=1; mx=1
        for a,b in zip(ns,ns[1:]):
            if b==a+1: cur+=1; mx=max(mx,cur)
            else: cur=1
        rows.append({'concurso':int(r.concurso),'soma':sum(ns),'impares':sum(x%2 for x in ns),'baixos':sum(x<=12 for x in ns),'repetidos_anterior':len(set(ns)&prev) if prev else np.nan,'maior_sequencia':mx,'gap_medio':float(np.mean(np.diff(ns)))})
        prev=set(ns)
    return pd.DataFrame(rows)

def freq(df,window=None):
    d=df.tail(window) if window else df; counts={n:0 for n in NUMS}
    for _,r in d.iterrows():
        for i in range(1,16): counts[int(r[f'n{i}'])]+=1
    total=len(d); exp=total*.6
    rows=[]
    for n in NUMS:
        z=(counts[n]-exp)/math.sqrt(total*.6*.4) if total else 0
        rows.append({'dezena':n,'freq':counts[n],'freq_rel':counts[n]/total if total else 0,'esperada':exp,'z':z})
    return pd.DataFrame(rows)

def delays(df):
    last={n:None for n in NUMS}; d=df.sort_values('concurso').reset_index(drop=True)
    for idx in range(len(d)-1,-1,-1):
        ns={int(d.loc[idx,f'n{i}']) for i in range(1,16)}
        for n in NUMS:
            if last[n] is None and n in ns: last[n]=len(d)-1-idx
    return pd.DataFrame({'dezena':NUMS,'atraso':[last[n] for n in NUMS]})

def score(df):
    a=freq(df,min(20,len(df))).rename(columns={'freq':'f20','z':'z20'})
    b=freq(df,min(50,len(df))).rename(columns={'freq':'f50','z':'z50'})
    c=freq(df).rename(columns={'freq':'fall','z':'zall'})
    x=a.merge(b,on='dezena').merge(c,on='dezena').merge(delays(df),on='dezena')
    # Descriptive score only; it is deliberately conservative and not a probability.
    x['raw']=.45*x.z20+.30*x.z50+.15*x.zall-.10*(x.atraso.clip(upper=10)/10)
    x['score']=(50+10*x.raw).clip(0,100)
    x['status']=pd.cut(x.score,[-1,40,60,75,100],labels=['fraca','neutra','interessante','alta'])
    return x.sort_values('score',ascending=False)

def mc(n,seed):
    rng=np.random.default_rng(seed); sums=[]; odds=[]; lows=[]
    for _ in range(n):
        a=np.sort(rng.choice(NUMS,15,replace=False)); sums.append(a.sum()); odds.append(np.sum(a%2)); lows.append(np.sum(a<=12))
    return pd.DataFrame({'soma':sums,'impares':odds,'baixos':lows})

def games(sc,n,seed):
    rng=np.random.default_rng(seed); w=np.array([max(.1,float(sc.set_index('dezena').loc[x,'score'])-30) for x in NUMS]); w/=w.sum(); c=[]
    for _ in range(30000):
        ns=tuple(sorted(rng.choice(NUMS,15,replace=False,p=w))); s=np.mean([sc.set_index('dezena').loc[x,'score'] for x in ns]);
        if sum(x%2 for x in ns) in (5,10): s-=2
        if sum(x<=12 for x in ns) in (3,12): s-=2
        if not 160<=sum(ns)<=230: s-=2
        c.append((ns,s))
    c.sort(key=lambda x:x[1],reverse=True); out=[]
    for ns,s in c:
        if all(len(set(ns)&set(o[0]))<=12 for o in out): out.append((ns,s))
        if len(out)>=n: break
    return pd.DataFrame([{'jogo':i+1,'dezenas':' '.join(f'{x:02d}' for x in ns),'score':round(s,2),'soma':sum(ns),'impares':sum(x%2 for x in ns),'baixos':sum(x<=12 for x in ns)} for i,(ns,s) in enumerate(out)])

st.title('🎯 LOTORADAR ∞ QUANT')
st.caption('Dashboard de pesquisa estatística da Lotofácil. O score não é probabilidade garantida.')
with st.sidebar:
    st.header('1 — Dados')
    source=st.radio('Fonte',['API pública da CAIXA','CSV'],index=0)
    if source=='API pública da CAIXA':
        n=st.slider('Concursos recentes',20,500,100,10)
        if st.button('🔄 Atualizar dados'):
            try:
                with st.spinner('Consultando resultados...'):
                    df=get_recent(n); DATA.parent.mkdir(exist_ok=True); df.to_csv(DATA,index=False); st.session_state.df=df
                st.success(f'{len(df)} concursos carregados.')
            except Exception as e: st.error(f'Falha na consulta: {e}')
    else:
        up=st.file_uploader('CSV',type=['csv'])
        if up:
            try:
                df=normalize(pd.read_csv(up)); DATA.parent.mkdir(exist_ok=True); df.to_csv(DATA,index=False); st.session_state.df=df
            except Exception as e: st.error(str(e))
    df=st.session_state.get('df',normalize(pd.read_csv(DATA)) if DATA.exists() else pd.DataFrame())
    if df.empty: st.info('Clique em Atualizar dados ou envie um CSV.'); st.stop()
    st.header('2 — Configuração')
    sims=st.select_slider('Simulações',options=[10000,50000,100000,250000,500000],value=100000)
    ng=st.slider('Jogos',1,50,10)
    seed=st.number_input('Seed',0,999999,42)

st.success(f'Base ativa: {len(df)} concursos | {df.concurso.min()} → {df.concurso.max()}')
t1,t2,t3,t4,t5,t6=st.tabs(['🏠 Visão','🔢 Dezenas','📊 Estrutura','🎲 Monte Carlo','🧪 Backtest','🎯 Jogos'])
cf=features(df); sc=score(df)
with t1:
    a,b,c,d=st.columns(4); a.metric('Concursos',len(df)); b.metric('Último',int(df.concurso.max())); c.metric('Soma média',f'{cf.soma.mean():.2f}'); d.metric('Ímpares médios',f'{cf.impares.mean():.2f}')
    st.line_chart(cf.set_index('concurso')['soma']); st.dataframe(df.tail(10),use_container_width=True,hide_index=True)
with t2:
    st.dataframe(sc[['dezena','f20','f50','fall','atraso','score','status']],use_container_width=True,hide_index=True); st.bar_chart(sc.set_index('dezena')['score'].sort_index())
with t3:
    st.subheader('Pares/ímpares'); st.bar_chart(cf.impares.value_counts().sort_index()); st.subheader('Baixos/altos'); st.bar_chart(cf.baixos.value_counts().sort_index()); st.subheader('Repetição'); st.bar_chart(cf.repetidos_anterior.dropna().value_counts().sort_index()); st.subheader('Maior sequência'); st.bar_chart(cf.maior_sequencia.value_counts().sort_index())
with t4:
    if st.button('🎲 Rodar Monte Carlo'):
        sim=mc(int(sims),int(seed)); st.dataframe(pd.DataFrame({'métrica':['soma','ímpares','baixos'],'histórico':[cf.soma.mean(),cf.impares.mean(),cf.baixos.mean()],'simulação':[sim.soma.mean(),sim.impares.mean(),sim.baixos.mean()]}),use_container_width=True,hide_index=True); st.line_chart(pd.DataFrame({'histórico':cf.soma.value_counts().sort_index(),'simulação':sim.soma.value_counts().sort_index()}).fillna(0))
with t5:
    st.caption('Backtest simples: o ranking é recalculado somente com dados anteriores ao concurso testado.')
    if st.button('🧪 Rodar backtest'):
        start=min(50,len(df)-1); res=[]; od=df.sort_values('concurso').reset_index(drop=True)
        for i in range(start,len(od)):
            tr=od.iloc[:i]; actual={int(od.iloc[i][f'n{k}']) for k in range(1,16)}; top=set(score(tr).head(15).dezena); rnd=set(np.random.default_rng(int(seed)+i).choice(NUMS,15,replace=False)); res.append({'concurso':int(od.iloc[i].concurso),'radar':len(top&actual),'random':len(rnd&actual)})
        bt=pd.DataFrame(res); st.metric('Média radar',f'{bt.radar.mean():.3f}'); st.metric('Média random',f'{bt.random.mean():.3f}'); st.line_chart(bt.set_index('concurso')[['radar','random']]); st.dataframe(bt.tail(50),use_container_width=True,hide_index=True)
with t6:
    if st.button('🎯 Gerar carteira'):
        g=games(sc,ng,int(seed)); st.dataframe(g,use_container_width=True,hide_index=True); st.download_button('⬇️ Baixar CSV',g.to_csv(index=False).encode(),'lotofacil_jogos.csv','text/csv'); st.warning('Carteira estatística; não há garantia de prêmio.')
