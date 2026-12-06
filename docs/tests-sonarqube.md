# Tests, couverture et SonarQube

```bash
pip install -r requirements-dev.txt
pytest --cov --cov-report=xml
```

| Fichier | Couvre |
|---|---|
| `tests/test_transform.py` | transformations ETL, regles metier (batterie, disponibilite), rejets, doublons |
| `tests/test_pipeline.py` | ingestion complete avec bases simulees, nouvelles tentatives, creation des schemas |
| `tests/test_backend.py` | endpoints, filtres, validation, erreurs 404/422/503, metriques |
| `tests/test_frontend_helpers.py` | couleurs, statuts, formats du dashboard |
| `tests/test_dott_api.py`, `tests/test_weather_api.py` | clients des API publiques |

Les tests n'appellent ni le reseau ni de vraies bases.

## Couverture et perimetre

- 42 tests, couverture de 92,7 % dans SonarQube (seuil exige : 80 %), duplication 0 %.
- Exclus de la couverture (`.coveragerc` et `sonar-project.properties`) : `starter/main.py` (demo du starter),
  `frontend/app.py` (assemblage Streamlit, la logique testable est dans `helpers.py`), `tests/`, `ci/`, `jenkins/`, `sonar/`.
- Le rapport `coverage.xml` utilise des chemins relatifs a la racine pour que SonarQube rattache chaque fichier.

## Quality Gate

`python sonar/setup.py` cree le projet `urban-mobility`, un token d'analyse (ecrit dans `.env`) et le gate `mobility-gate` :
couverture >= 80 %, duplication < 3 %, 0 bug, 0 vulnerabilite. Le scanner attend le verdict
(`sonar.qualitygate.wait=true`) et fait echouer le pipeline si le gate est rouge.

SonarQube : http://localhost:9000, projet `urban-mobility`.
