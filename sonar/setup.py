"""Configure SonarQube local : mot de passe admin, token d'analyse, Quality Gate, webhook Jenkins.

Usage : python sonar/setup.py   (SonarQube demarre sur http://localhost:9000)
Ecrit SONAR_TOKEN dans .env (ignore par Git). Le mot de passe admin vient de SONAR_ADMIN_PASSWORD (.env).
"""
import os
import sys
import time
from pathlib import Path

import requests

URL = os.getenv("SONAR_URL", "http://localhost:9000")
ENV = Path(__file__).resolve().parent.parent / ".env"


def env_value(key: str, default: str = "") -> str:
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1]
    return os.getenv(key, default)


def set_env(key: str, value: str) -> None:
    lines = [l for l in (ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else [])
             if not l.startswith(key + "=")]
    ENV.write_text("\n".join(lines + [f"{key}={value}"]) + "\n", encoding="utf-8")


def wait_ready() -> None:
    for _ in range(90):
        try:
            if requests.get(f"{URL}/api/system/status", timeout=5).json().get("status") == "UP":
                return
        except requests.RequestException:
            pass
        time.sleep(5)
    sys.exit("SonarQube ne repond pas")


def main() -> None:
    wait_ready()
    new_pwd = env_value("SONAR_ADMIN_PASSWORD")
    if not new_pwd:
        sys.exit("Definir SONAR_ADMIN_PASSWORD dans .env (12 caracteres minimum avec majuscule, chiffre).")
    auth = ("admin", new_pwd)
    if requests.get(f"{URL}/api/authentication/validate", auth=auth).json().get("valid") is not True:
        r = requests.post(f"{URL}/api/users/change_password", auth=("admin", "admin"),
                          data={"login": "admin", "previousPassword": "admin", "password": new_pwd})
        r.raise_for_status()
    s = requests.Session()
    s.auth = auth

    s.post(f"{URL}/api/projects/create", data={"project": "urban-mobility", "name": "Real-Time Urban Mobility"})

    s.post(f"{URL}/api/user_tokens/revoke", data={"name": "jenkins"})
    token = s.post(f"{URL}/api/user_tokens/generate", data={"name": "jenkins"}).json()["token"]
    set_env("SONAR_TOKEN", token)

    # Quality Gate : couverture >= 80 %, duplication < 3 %, pas de nouveau bug ni vulnerabilite.
    s.post(f"{URL}/api/qualitygates/create", data={"name": "mobility-gate"})
    for metric, op, error in (("coverage", "LT", "80"), ("duplicated_lines_density", "GT", "3"),
                              ("bugs", "GT", "0"), ("vulnerabilities", "GT", "0")):
        s.post(f"{URL}/api/qualitygates/create_condition",
               data={"gateName": "mobility-gate", "metric": metric, "op": op, "error": error})
    s.post(f"{URL}/api/qualitygates/select", data={"gateName": "mobility-gate", "projectKey": "urban-mobility"})

    s.post(f"{URL}/api/webhooks/create",
           data={"name": "jenkins", "url": "http://jenkins:8080/sonarqube-webhook/"})
    print("SonarQube configure. SONAR_TOKEN ecrit dans .env : relancer Jenkins (docker compose ... up -d).")


if __name__ == "__main__":
    main()
