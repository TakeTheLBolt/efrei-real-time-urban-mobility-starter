# Tests

`pytest --cov --cov-report=xml` (voir la section Tests du [README principal](../README.md)).
Les tests n'appellent jamais le reseau ni de vraies bases : appels API et bases sont simules.
Couverture exigee : 80 % (Quality Gate SonarQube), duplication < 3 %.
