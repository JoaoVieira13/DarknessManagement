from core.db import connect
conn = connect()
wars = list(conn.execute("SELECT id, state, opponent_name FROM wars ORDER BY id DESC LIMIT 3"))
for w in wars:
    print(dict(w))
opp = list(conn.execute(
    "SELECT name, th_level, map_position FROM war_members WHERE war_id=4 AND side='opponent' ORDER BY map_position LIMIT 5"
))
print("Adversário (top 5):", opp)
