# Plano: Dashboard de gestão de clã (Clash of Clans)

Objetivo: dar ao líder do clã o que o jogo não dá: histórico, tendências e alertas de gestão.

Princípio central: **a API só devolve o estado atual**. Todo o valor do projeto vem de guardar snapshots ao longo do tempo e analisá-los.

## Stack

| Camada | Escolha | Porquê |
|---|---|---|
| Linguagem | Python 3.10+ | Ecossistema de dados + Streamlit |
| API | `requests` direto à API oficial | Menos dependências na Fase 1; `coc.py` entra na Fase 4 (eventos em tempo real) |
| Base de dados | SQLite | Um clã são poucos MB; zero administração |
| Dashboard | Streamlit + pandas | Rápido de construir e iterar |
| Agendamento | cron / Task Scheduler / `--every` | Snapshot a cada ~6 h |

## Fases

### Fase 1: Fundações (feita)
Entregáveis:
- [x] Coletor que guarda snapshots do clã e de cada membro (inclui nível de TH, troféus, donativos, estrelas de guerra, contribuições da Capital)
- [x] Deteção de entradas e saídas de membros
- [x] Dashboard com: tabela de membros, donativos e rácio, inatividade, histórico do clã, entradas/saídas
- [x] Teste automático com API simulada

Critério de conclusão: correr `collect.py` duas vezes e ver no dashboard a tabela de membros e a atividade.

### Fase 2: Guerras (Clan War + CWL) (feita)
- [x] Tabelas `wars`, `war_members`, `war_attacks`, `cwl_tags`; coletor `collect_wars.py` para a guerra atual (`/clans/{tag}/currentwar`) e a CWL (`/currentwar/leaguegroup` + `/clanwarleagues/wars/{tag}`)
- [x] Ataques e defesas guardados e atualizados no sítio até a guerra terminar (idempotente)
- [x] Separador Guerras: guerra atual com quem ainda não atacou, ataques usados vs. disponíveis por jogador, média de estrelas e % de destruição, ataques a subir/iguais/a descer, histórico de vitórias/derrotas
- [x] War log privado (403) tratado: o coletor avisa em vez de falhar
- Nota: só guerras terminadas contam para "ataques falhados". O CWL só é apanhado se o coletor correr durante a CWL (a API deixa de a devolver depois)
- Fica para depois: defesas por jogador e alinhamento recomendado (precisa de mais histórico)

### Fase 3: Capital, Clan Games e score de contribuição (feita)
- Raid weekends (`/clans/{tag}/capitalraidseasons`): ataques e capital loot por jogador
- Clan Games: pontos por evento a partir da diferença de achievements entre snapshots
- Score composto configurável (pesos para guerra, capital, jogos, donativos) para suportar decisões de promoção e expulsão
- Página de "candidatos a promover" e "candidatos a remover"

### Fase 4: Alertas e automação
- Webhook de Discord: aviso quando alguém ainda não atacou com X horas para o fim da guerra, ou quando um membro fica inativo N dias
- Resumo semanal automático
- Opcional: `coc.py` com `EventsClient` para eventos em tempo real
- Opcional: alojamento numa VPS pequena / Raspberry Pi, com autenticação no dashboard

## Modelo de dados

Fase 1:
- `snapshots`: uma linha por recolha (data, nível/pontos do clã, vitórias/derrotas)
- `member_snapshots`: uma linha por membro por recolha (a série temporal)
- `members`: estado atual de cada jogador conhecido (primeira/última vez visto, se está no clã)
- `member_events`: entradas e saídas

Fase 2:
- `wars`: uma linha por guerra (normal ou CWL), com estado, resultado e totais
- `war_members`: alinhamento dos dois lados (TH e posição no mapa)
- `war_attacks`: cada ataque (atacante, defensor, estrelas, destruição)
- `cwl_tags`: guerras da CWL já inspecionadas, para não repetir pedidos

## Decisões e riscos

- **IP da chave**: a chave da API está ligada a um IP. Se mudares de rede, gera nova chave, ou usa o proxy da RoyaleAPI (`COC_API_BASE`).
- **Reset de donativos**: os donativos reiniciam a cada temporada, por isso a inatividade usa apenas *aumentos* entre snapshots, nunca valores absolutos.
- **Privacidade**: guarda só dados que a API já expõe publicamente. Não partilhes o dashboard sem autenticação.
- **Frequência**: 6 h dá resolução suficiente para donativos e atividade sem abusar do rate limit. Para guerras (Fase 2) subir para 1 h durante a guerra.
