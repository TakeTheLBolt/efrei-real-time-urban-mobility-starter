#!/bin/sh
# Genere le kubeconfig de Jenkins pour Minikube et l'ecrit en base64 dans .env (KUBECONFIG_B64, ignore par Git).
# Jenkins n'atteint pas 127.0.0.1 de l'hote : on vise l'IP du conteneur Minikube sur le reseau Docker "minikube".
set -eu
cd "$(dirname "$0")/.."
IP=$(docker inspect -f '{{(index .NetworkSettings.Networks "minikube").IPAddress}}' minikube)
CONFIG=$(kubectl config view --raw --flatten --minify --context=minikube | sed "s#server: .*#server: https://${IP}:8443#")
B64=$(printf '%s\n' "$CONFIG" | base64 | tr -d '\n')
touch .env
grep -v '^KUBECONFIG_B64=' .env > .env.tmp || true
printf 'KUBECONFIG_B64=%s\n' "$B64" >> .env.tmp
mv .env.tmp .env
echo "kubeconfig (https://${IP}:8443) ecrit dans .env"
