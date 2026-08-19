# LOTORADAR ∞ QUANT

Dashboard local para análise estatística da Lotofácil.

## Incluído
- busca automática dos concursos recentes pelo endpoint público de resultados da CAIXA;
- importação CSV como fallback;
- frequência, frequência relativa, atraso, soma, pares/ímpares, baixos/altos;
- repetição, sequências, gaps, faixas e entropia;
- Monte Carlo;
- baseline aleatório;
- backtest simples;
- ranking das 25 dezenas;
- geração e exportação de carteira de jogos;
- base de dados local em CSV.

## Windows
1. Instale Python 3.11+.
2. Abra o Prompt de Comando nesta pasta.
3. Rode: `python -m venv .venv`
4. Rode: `.venv\\Scripts\\activate`
5. Rode: `pip install -r requirements.txt`
6. Rode: `streamlit run app.py`

O navegador abrirá o dashboard.

## Internet
Você pode subir `app.py` e `requirements.txt` para o Streamlit Community Cloud. O app também aceita CSV se a hospedagem bloquear o endpoint da CAIXA.

## CSV
Formato: `concurso,data,n1,...,n15` ou `concurso,data,dezenas`.

## Importante
O score é um ranking interno para pesquisa. Não é uma probabilidade garantida nem uma promessa de previsão.

Fonte oficial para conferência: https://loterias.caixa.gov.br/Paginas/lotofacil.aspx
