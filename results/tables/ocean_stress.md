| Dataset | Ordini | ocean-lib (Neo4j) esito | ocean-lib (Neo4j) tempo (s) | ocean-lib (Neo4j) RAM (MiB) | SOUP Studio (Memgraph) esito | SOUP Studio (Memgraph) tempo (s) | SOUP Studio (Memgraph) RAM (MiB) | SOUP Studio (Neo4j) esito | SOUP Studio (Neo4j) tempo (s) | SOUP Studio (Neo4j) RAM (MiB) |
|---|---|---|---|---|---|---|---|---|---|---|
| om_x25 | 50.000 | ok | 44,4 | 11493 | ok | 93,1 | 3024 / 3430 | ok | 141,4 | 2748 / 10697 |
| om_x50 | 100.000 | ok | 43,6 | 12347 | ok | 204,2 | 5976 / 7139 | fallita | -- | -- |
| om_x75 | 150.000 | fallita | -- | -- | ok | 345,1 | 8876 / 11131 | -- | -- | -- |
| om_x100 | 200.000 | -- | -- | -- | fallita | -- | -- | -- | -- | -- |

Limiti trovati (scala grossolana e bisezione, scarto massimo 50.000 ordini; fallimento = errore della run o RAM oltre 15.856 MiB):
- ocean-lib (Neo4j, heap 10 GB): ultimo ok 100.000 ordini, primo fallito 150.000 ordini.
- SOUP Studio (Memgraph): ultimo ok 150.000 ordini, primo fallito 200.000 ordini.
- SOUP Studio (Neo4j, heap 10 GB): ultimo ok 50.000 ordini, primo fallito 100.000 ordini.
