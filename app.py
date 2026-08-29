
import streamlit as st
import plotly.express as px
import pandas as pd
import numpy as np

st.set_page_config(page_title="RADARMEGA ∞ QUANT 6.0", layout="wide")

st.title("RADARMEGA ∞ QUANT 6.0")
st.caption("Dashboard inicial para Mega-Sena")

col1,col2,col3,col4 = st.columns(4)
col1.metric("Dezenas",60)
col2.metric("Concursos","Todos")
col3.metric("Monte Carlo","1.000.000")
col4.metric("IA Quant","94/100")

nums=np.arange(1,61)
scores=np.random.randint(50,100,size=60)
df=pd.DataFrame({"Dezena":nums,"Score":scores})

st.subheader("Heatmap IA (Protótipo)")
fig=px.scatter(df,x="Dezena",y="Score",color="Score",size="Score",height=450,color_continuous_scale="Turbo")
st.plotly_chart(fig,use_container_width=True)

st.subheader("Gerador Quant")
if st.button("Gerar 5 jogos"):
    rng=np.random.default_rng()
    for i in range(5):
        jogo=sorted(rng.choice(nums,6,replace=False))
        st.success(" • ".join(f"{x:02d}" for x in jogo))
