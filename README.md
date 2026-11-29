# Mini solveur SAT : DPLL et CDCL

Exposé « Les solveurs SAT modernes ».

Application Streamlit qui compare DPLL et CDCL :
- **DPLL contre CDCL** sur la même formule, avec la trace de CDCL (conflit, 1er UIP, clause apprise, saut) ;
- **Grosses formules** : 3-SAT aléatoire au seuil 4,26, nombre de conflits de chaque solveur ;
- **Sudoku** traduit en SAT (729 variables, 12 011 clauses).

## Lancer en local
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Vérifier les solveurs
```bash
python test_correction.py
```
Compare DPLL et CDCL à la force brute sur 3 000 petites formules aléatoires.

## Fichiers
- `dpll.py` : DPLL (propagation unitaire, pari, retour arrière chronologique)
- `cdcl.py` : CDCL (1er UIP, apprentissage, backjump, VSIDS, phase saving, redémarrages)
- `app.py` : l'application Streamlit