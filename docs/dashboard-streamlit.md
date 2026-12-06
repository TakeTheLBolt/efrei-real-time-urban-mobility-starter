# Dashboard (Streamlit)

Code : `frontend/app.py` (interface) et `frontend/helpers.py` (couleurs, statuts, formats, testes). Toutes les donnees
viennent de l'API (`API_URL`), rien n'est code en dur.

- **Indicateurs** : vehicules, disponibles, batterie moyenne, critiques (< 20 %), desactives, reserves, autonomie moyenne.
- **Graphiques** : niveaux de batterie, distribution des autonomies, repartition des statuts, evolution de la batterie
  moyenne et du nombre de vehicules critiques (historique Cassandra).
- **Carte** : Folium, marqueurs rouge (< 20 %), orange (20 a < 40 %) ou vert (>= 40 %), fiche du vehicule au clic.
- **Filtres** : batterie, autonomie minimale, disponibilite, type de vehicule, periode de l'historique, et le bouton
  "Batterie < 20 % uniquement" pour afficher les vehicules critiques.
- **Actualisation** : automatique toutes les 60 secondes (desactivable) ou manuelle ; date de derniere ingestion affichee.

```bash
API_URL=http://localhost:8000 streamlit run frontend/app.py
```

Le dashboard metier montre l'etat de la flotte. La sante de la plateforme est suivie dans Grafana (voir `monitoring.md`).
