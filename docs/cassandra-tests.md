# Tests de replication et de coherence Cassandra (RF=3)

Cluster : 3 conteneurs `cassandra1..3` (Docker Compose), keyspace `consistency_test` en `NetworkTopologyStrategy`
`datacenter1: 3`. Les commandes sont dans `scripts/cassandra_consistency.sh`.

Rappel : ONE = 1 replica doit repondre, QUORUM = 2 sur 3, ALL = 3 sur 3.

> Les colonnes "Resultat" et "Interpretation" sont a remplir avec les sorties reelles apres execution
> sur le cluster. Aucun resultat n'est pre-rempli volontairement.

## Topologie (avant les scenarios)

Commande : `scripts/cassandra_consistency.sh topology`
(`nodetool status`, `nodetool describecluster`, `nodetool getendpoints consistency_test kv 1`)

Resultat : _a coller_ (attendu : 3 noeuds `UN`, 3 endpoints pour la cle).

## Scenarios

| # | Scenario | Commande | Etat des noeuds | Comportement attendu |
|---|---|---|---|---|
| 1 | Cluster sain | `s1` | 3 UN | ONE, QUORUM, ALL reussissent (lecture et ecriture) |
| 2 | Un noeud arrete | `s2` | 2 UN, 1 DN | ONE et QUORUM reussissent, ALL echoue (`Unavailable`) |
| 3 | Retour du noeud | `s3` | 3 UN apres reintegration | tout reussit ; `nodetool repair` puis lecture ALL coherente |
| 4 | Deux noeuds arretes | `s4` | 1 UN, 2 DN | ONE reussit, QUORUM et ALL echouent |
| 5 | Coherence | `s5` | 3 UN | ecriture ONE puis lecture QUORUM et ALL : meme valeur |

Pour chaque scenario, consigner ci-dessous : commande, niveau de coherence, etat des noeuds
(`nodetool status`), resultat obtenu, interpretation.

### Scenario 1
- Commande :
- CL :
- Etat des noeuds :
- Resultat :
- Interpretation :

### Scenario 2
- Commande :
- CL :
- Etat des noeuds :
- Resultat :
- Interpretation :

### Scenario 3
- Commande :
- CL :
- Etat des noeuds :
- Resultat :
- Interpretation :

### Scenario 4
- Commande :
- CL :
- Etat des noeuds :
- Resultat :
- Interpretation :

### Scenario 5
- Commande :
- CL :
- Etat des noeuds :
- Resultat :
- Interpretation :

## Limite

Les niveaux de coherence ne remplacent pas une strategie applicative de gestion des conflits
(Cassandra resout les conflits par "last write wins" selon l'horodatage).
