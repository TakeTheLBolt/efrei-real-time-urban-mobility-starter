#!/usr/bin/env bash
# Scenarios ONE/QUORUM/ALL sur le cluster Cassandra Docker (RF=3). Lancer depuis la VM.
# Usage : scripts/cassandra_consistency.sh topology|s1|s2|s3|s4|s5   (voir docs/cassandra-tests.md)
set -uo pipefail
cql() { docker exec cassandra1 cqlsh -e "$1"; }
nt() { docker exec "$1" nodetool "${@:2}"; }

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
  topology) setup; nt cassandra1 status; nt cassandra1 describecluster
            nt cassandra1 getendpoints consistency_test kv 1 ;;
  s1) setup; rw 1 ;;
  s2) docker stop cassandra3; sleep 20; nt cassandra1 status; rw 2 ;;
  s3) docker start cassandra3
      until docker exec cassandra3 cqlsh -e "select now() from system.local" >/dev/null 2>&1; do sleep 5; done
      nt cassandra1 status
      nt cassandra3 repair consistency_test
      cql "CONSISTENCY ALL; SELECT * FROM consistency_test.kv;" ;;
  s4) docker stop cassandra2 cassandra3; sleep 20; nt cassandra1 status; rw 4 ;;
  s5) cql "CONSISTENCY ONE; INSERT INTO consistency_test.kv (id, val) VALUES (5, 'one');
           CONSISTENCY QUORUM; SELECT * FROM consistency_test.kv WHERE id=5;
           CONSISTENCY ALL; SELECT * FROM consistency_test.kv WHERE id=5;" ;;
  *) echo "usage: $0 topology|s1|s2|s3|s4|s5"; exit 1 ;;
esac
