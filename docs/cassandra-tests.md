# Tests de replication et de coherence Cassandra (RF=3)

Cluster : 3 pods `cassandra-0..2` (StatefulSet, Minikube), keyspace `consistency_test` en `NetworkTopologyStrategy`
`datacenter1: 3`, table `kv (id int PRIMARY KEY, val text)`. Executes le 06/12/2026 avec `scripts/cassandra_consistency.sh`
(sorties brutes reproduites ci-dessous, tronquees aux lignes utiles).

Rappel : **RF** = nombre de copies de chaque donnee (3, fixe, defini sur le keyspace). **CL** = nombre de replicas qui doivent
repondre a une operation (ONE = 1, QUORUM = 2, ALL = 3), choisi a chaque requete. Avec RF=3, QUORUM tolere 1 noeud en panne,
ONE en tolere 2, ALL aucun.

## Topologie

Commande : `scripts/cassandra_consistency.sh topology`
(`nodetool status`, `nodetool describecluster`, `nodetool getendpoints consistency_test kv 1`)

```
UN  10.244.0.10  418.9 KiB  16  100.0%  351f943b-...  rack1
UN  10.244.0.9   448.39 KiB 16  100.0%  c6f910ad-...  rack1
UN  10.244.0.3   453.82 KiB 16  100.0%  74c37943-...  rack1
Stats for all nodes: Live: 3, Unreachable: 0
consistency_test -> NetworkTopologyStrategy {datacenter1=3}
mobility         -> NetworkTopologyStrategy {datacenter1=3}
getendpoints (id=1): 10.244.0.9, 10.244.0.3, 10.244.0.10
```

Interpretation : 3 noeuds `UN`, chaque noeud possede 100 % des donnees ("Owns (effective)" = 100 %), et la cle `id=1` est
presente sur les 3 noeuds : la replication est reelle (RF=3 sur 3 noeuds distincts).

## Scenario 1 : cluster sain

- Commande : `scripts/cassandra_consistency.sh s1` (pour chaque CL : `INSERT` puis `SELECT` sur la meme cle, via `cqlsh`)
- Etat des noeuds : 3 UN
- Resultat :

| CL | ecriture (cle 1) | lecture |
|---|---|---|
| ONE | OK | `write-ONE` |
| QUORUM | OK | `write-QUORUM` |
| ALL | OK | `write-ALL` |

- Interpretation : avec tous les replicas disponibles, les trois niveaux reussissent et chaque lecture retourne la derniere
  valeur ecrite. Les niveaux ne different que par le nombre d'accuses attendus (latence), pas par le resultat.

## Scenario 2 : un noeud indisponible

- Commande : `kubectl -n mobility scale statefulset cassandra --replicas=2` (arrete `cassandra-2`), puis `scripts/cassandra_consistency.sh s2`
- Etat des noeuds : 2 UN, 1 DN (`nodetool status`)
- Resultat (cle 2) :

| CL | ecriture | lecture |
|---|---|---|
| ONE | OK | `write-ONE` |
| QUORUM | OK | `write-QUORUM` |
| ALL | **echec** `Unavailable` | **echec** `Unavailable` |

- Interpretation : il reste 2 replicas sur 3. ONE (1) et QUORUM (2) sont satisfaits. ALL exige les 3 replicas : Cassandra
  refuse l'operation avant meme de l'executer (`Unavailable`). ALL est le plus strict et le moins tolerant aux pannes.

## Scenario 3 : retour du noeud

- Commande : `kubectl -n mobility scale statefulset cassandra --replicas=3`, puis `scripts/cassandra_consistency.sh s3`
  (attend le rollout, `nodetool status`, `nodetool repair consistency_test`, lecture CL=ALL)
- Etat des noeuds : 3 UN (le noeud revient avec le meme Host ID `351f943b-...`, nouvelle IP `10.244.0.24`)
- Resultat : `Repair completed successfully` ; lecture CL=ALL :

```
 id | val
  1 |    write-ALL
  2 | write-QUORUM
```

- Interpretation : le noeud est reintegre et sert a nouveau les lectures ALL. La cle 2, ecrite pendant son absence,
  lui est parvenue (hinted handoff puis reparation) : le cluster a converge.

## Scenario 4 : deux noeuds indisponibles

- Commande : `kubectl -n mobility scale statefulset cassandra --replicas=1` (reste `cassandra-0`), puis `scripts/cassandra_consistency.sh s4`
- Etat des noeuds : 1 UN, 2 arretes
- Resultat (cle 4) :

| CL | ecriture | lecture |
|---|---|---|
| ONE | OK | `write-ONE` |
| QUORUM | **echec** `Unavailable` | **echec** `Unavailable` |
| ALL | **echec** `Unavailable` | **echec** `Unavailable` |

- Interpretation : avec un seul replica, seul ONE reste disponible. QUORUM (2 sur 3) et ALL (3 sur 3) ne peuvent pas etre
  satisfaits. On echange donc de la disponibilite contre de la coherence : ONE reste disponible mais une lecture ONE
  pourrait ne pas voir une ecriture recente faite ailleurs.
- Retour a 3 noeuds : `scripts/cassandra_consistency.sh s3` (rejoue apres ce scenario) : 3 UN, reparation reussie, lecture
  CL=ALL des cles 1, 2 et 4 : la valeur `write-ONE` de la cle 4, ecrite avec un seul noeud, est presente sur les 3 noeuds.

## Scenario 5 : coherence apres ecritures a differents niveaux

- Commande : `scripts/cassandra_consistency.sh s5` : `INSERT` (cle 5) en CL=ONE, puis `SELECT` en QUORUM puis en ALL
- Etat des noeuds : 3 UN
- Resultat : lecture QUORUM `one`, lecture ALL `one`
- Interpretation : l'ecriture en ONE n'est attendue que d'un replica, mais le coordinateur l'envoie aux 3 ; en cluster sain
  elle se propage tout de suite et les lectures QUORUM et ALL la voient. La garantie formelle de lecture de la derniere
  ecriture est `R + W > RF` : QUORUM + QUORUM (2 + 2 > 3) l'assure ; ONE + QUORUM (1 + 2 = 3) ne l'assure pas en cas de
  panne ou de retard de propagation. L'observation ici est donc vraie en conditions saines, pas une garantie.

## Limite

Les niveaux de coherence ne remplacent pas une strategie applicative de gestion des conflits : en cas d'ecritures
concurrentes sur la meme cle, Cassandra applique "last write wins" selon l'horodatage.
