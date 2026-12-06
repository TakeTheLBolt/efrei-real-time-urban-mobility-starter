#!/usr/bin/env bash
# Scenarios ONE/QUORUM/ALL sur le cluster Cassandra (RF=3). A lancer avec kubectl configure.
# Usage : scripts/cassandra_consistency.sh <scenario>   (voir docs/cassandra-tests.md)
set -euo pipefail
NS=mobility
cql() { kubectl -n $NS exec cassandra-0 -- cqlsh -e "$1"; }

setup() {
  cql "CREATE KEYSPACE IF NOT EXISTS consistency_test WITH replication = {'class':'NetworkTopologyStrategy','datacenter1':3};
       CREATE TABLE IF NOT EXISTS consistency_test.kv (id int PRIMARY KEY, val text);"
}

rw() {  # ecrit puis lit une cle avec chaque niveau
  for cl in ONE QUORUM ALL; do
    echo "--- CL=$cl"
    cql "CONSISTENCY $cl; INSERT INTO consistency_test.kv (id, val) VALUES ($1, 'write-$cl');" || echo "ECHEC ecriture $cl"
    cql "CONSISTENCY $cl; SELECT * FROM consistency_test.kv WHERE id=$1;" || echo "ECHEC lecture $cl"
  done
}

case "${1:-}" in
  topology) kubectl -n $NS exec cassandra-0 -- nodetool status
            kubectl -n $NS exec cassandra-0 -- nodetool describecluster
            kubectl -n $NS exec cassandra-0 -- nodetool getendpoints consistency_test kv 1 ;;
  s1) setup; rw 1 ;;
  s2) kubectl -n $NS scale statefulset cassandra --replicas=2   # arrete cassandra-2
      kubectl -n $NS wait --for=delete pod/cassandra-2 --timeout=120s
      kubectl -n $NS exec cassandra-0 -- nodetool status; rw 2 ;;
  s3) kubectl -n $NS scale statefulset cassandra --replicas=3
      kubectl -n $NS rollout status statefulset/cassandra --timeout=600s
      kubectl -n $NS exec cassandra-0 -- nodetool status
      kubectl -n $NS exec cassandra-2 -- nodetool repair consistency_test
      cql "CONSISTENCY ALL; SELECT * FROM consistency_test.kv;" ;;
  s4) kubectl -n $NS scale statefulset cassandra --replicas=1   # reste cassandra-0 seul
      kubectl -n $NS wait --for=delete pod/cassandra-1 --timeout=120s
      kubectl -n $NS wait --for=delete pod/cassandra-2 --timeout=120s
      rw 4 ;;
  s5) cql "CONSISTENCY ONE; INSERT INTO consistency_test.kv (id, val) VALUES (5, 'one');
           CONSISTENCY QUORUM; SELECT * FROM consistency_test.kv WHERE id=5;
           CONSISTENCY ALL; SELECT * FROM consistency_test.kv WHERE id=5;" ;;
  *) echo "usage: $0 topology|s1|s2|s3|s4|s5"; exit 1 ;;
esac
