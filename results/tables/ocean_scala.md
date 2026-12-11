| Dataset | Eventi | Modo | ocean-lib (Neo4j) tempo (s) | ocean-lib (Neo4j) RAM (MiB) | SOUP Studio (Memgraph) tempo (s) | SOUP Studio (Memgraph) RAM (MiB) | SOUP Studio (Neo4j) tempo (s) | SOUP Studio (Neo4j) RAM (MiB) |
|---|---|---|---|---|---|---|---|---|
| om_x1 | 21.008 | cold | 2,69 | 1955 | 3,02 | 290,8 / 252,1 | 39,9 | 183,8 / 4090 |
| om_x1 | 21.008 | warm | 1,85 | 2402 | 2,88 | 316,6 / 263,1 | 35,6 | 221,4 / 4804 |
| om_x5 | 105.040 | cold | 9,10 | 4062 | 16,0 | 717,2 / 834,8 | 33,0 | 617,8 / 5787 |
| om_x5 | 105.040 | warm | 7,79 | 5236 | 15,7 | 788,2 / 853,0 | 27,1 | 671,4 / 6405 |
| om_x10 | 210.080 | cold | 17,4 | 6007 | 33,4 | 1288 / 1451 | 60,4 | 1112 / 7238 |
| om_x10 | 210.080 | warm | 16,4 | 6363 | 33,5 | 1377 / 1563 | 53,9 | 1187 / 7863 |
| om_x25 | 525.200 | cold | 44,4 | 11493 | 93,1 | 3024 / 3430 | 141,4 | 2748 / 10697 |
| om_x25 | 525.200 | warm | 43,7 | 12384 | 93,1 | 3095 / 3641 | 132,7 | 2835 / 11713 |
| om_x50 | 1.050.400 | cold | 43,6 | 12347 | 204,2 | 5976 / 7139 | fallita | -- |
| om_x50 | 1.050.400 | warm | 44,4 | 13717 | 206,9 | 6052 / 7139 | -- | -- |
| ocean_p2p | 14.671 | cold | 1,71 | 1136 | 1,66 | 204,0 / 147,3 | 36,6 | 114,9 / 4853 |
| ocean_p2p | 14.671 | warm | 0,81 | 1515 | 1,42 | 222,8 / 136,1 | 21,8 | 135,2 / 4032 |

Media dei tempi in secondi e dei picchi di RAM in MiB (run per cella: [5]); Tempo: ocean-lib = TOTAL + RELATIONSHIPS (aggregazione); SOUP Studio = import + chiamata ocean. RAM: ocean-lib = picco di Neo4j; SOUP Studio = picco del motore / picco del database. Warm di Memgraph: serie con pausa di 150 s.
