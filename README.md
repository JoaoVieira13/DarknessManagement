# Dashboard de gestão de clã (Clash of Clans)

Guarda snapshots do teu clã e mostra o que o jogo não mostra: donativos, inatividade, tendências, entradas e saídas.
O plano completo, por fases, está em [PLANO.md](PLANO.md).

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # e preenche COC_TOKEN e CLAN_TAG
```

A chave da API cria-se em <https://developer.clashofclans.com> e fica associada ao teu IP público.

## Uso

```bash
python collect.py            # snapshot dos membros + raid weekends da Capital
python collect_wars.py       # guerra atual + CWL (ataques, estrelas)
streamlit run dashboard.py   # abre o dashboard
```

Para ter histórico, agenda as recolhas:

```cron
0 */6 * * * cd /caminho/para/coc-dashboard && .venv/bin/python collect.py
5 * * * *   cd /caminho/para/coc-dashboard && .venv/bin/python collect_wars.py
```

Os membros bastam de 6 em 6 horas, mas as guerras devem ser recolhidas **de hora a hora**: os dados de uma guerra desaparecem da API quando começa a seguinte, e quanto mais espaçadas as recolhas, mais ataques de última hora podes perder.

Em alternativa, deixa `python collect.py --every 6` e `python collect_wars.py --every 1` a correr.

**War log público:** a API só devolve a guerra atual se o war log do clã estiver público (Definições do clã no jogo). Se estiver privado, o coletor avisa e o separador Guerras fica vazio.

## Testes

```bash
pytest -q
```

Usam uma API simulada, por isso não precisam de chave.

## Estrutura

| Ficheiro | Função |
|---|---|
| `config.py` | Variáveis de ambiente |
| `coc_api.py` | Cliente da API oficial |
| `db.py` | Schema SQLite |
| `collect.py` | Recolha de snapshots e deteção de entradas/saídas |
| `collect_wars.py` | Recolha da guerra atual e da CWL (ataques, defesas, resultado) |
| `analytics.py` | Cálculos (inatividade, rácio de donativos, estatísticas de guerra) |
| `score.py` | Capital, Jogos do Clã e score de contribuição |
| `dashboard.py` | Interface Streamlit |

## Notas

- Se mudares de IP, gera uma chave nova (ou usa o proxy da RoyaleAPI com `COC_API_BASE`).
- A inatividade mede *aumentos* de donativos, ataques ganhos, estrelas de guerra e contribuições da Capital entre snapshots. É uma aproximação: um jogador que só joga o modo Base do Construtor pode parecer inativo.
