# Dashboard (Streamlit)

`app.py` : interface, `helpers.py` : fonctions pures (couleurs, statuts, formats), testees dans `tests/test_frontend_helpers.py`.
Les donnees viennent uniquement de l'API (`API_URL`).

- Indicateurs : vehicules, disponibles, batterie moyenne, critiques (< 20 %), desactives, reserves, autonomie moyenne.
- Graphiques : niveaux de batterie, distribution des autonomies, statuts, evolution de la batterie moyenne et des critiques.
- Carte Folium coloree selon la batterie (rouge < 20 %, orange < 40 %, vert), fiche au clic.
- Filtres : batterie, autonomie, disponibilite, type, periode ; bouton "Batterie < 20 % uniquement".
- Actualisation automatique (60 s) ou manuelle, date de derniere ingestion affichee.
- Lancement : `API_URL=http://localhost:8000 streamlit run frontend/app.py`.
