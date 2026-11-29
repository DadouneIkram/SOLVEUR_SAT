def verifier(clauses, modele):
    """Vérifie que la solution respecte TOUTES les règles."""
    for clause in clauses:
        if not any(modele.get(abs(l)) == (l > 0) for l in clause):
            return False
    return True


def simplifier(clauses, lit):
    """On décide que lit est VRAI : on met à jour les règles."""
    nouvelles = []
    for clause in clauses:
        if lit in clause:
            continue                      # règle déjà respectée : on l'enlève
        reste = [l for l in clause if l != -lit]   # on retire ce qui est devenu faux
        if not reste:
            return None                   # règle impossible : CONFLIT
        nouvelles.append(reste)
    return nouvelles


def dpll(clauses, modele, stats):
    # 1. PROPAGATION : une règle avec un seul choix possible -> on est obligé
    while True:
        unitaires = [c[0] for c in clauses if len(c) == 1]
        if not unitaires:
            break
        lit = unitaires[0]
        modele[abs(lit)] = lit > 0
        stats["propagations"] += 1
        clauses = simplifier(clauses, lit)
        if clauses is None:
            stats["conflits"] += 1
            return None

    # 2. Plus aucune règle à respecter -> on a trouvé une solution
    if not clauses:
        return modele

    # 3. DÉCISION : on choisit une valeur, et si ça échoue on essaie l'autre
    lit = -min(abs(l) for c in clauses for l in c)
    for essai in (lit, -lit):
        stats["decisions"] += 1
        copie = dict(modele)
        copie[abs(essai)] = essai > 0
        nouvelles = simplifier(clauses, essai)
        if nouvelles is None:
            stats["conflits"] += 1
            continue
        resultat = dpll(nouvelles, copie, stats)
        if resultat is not None:
            return resultat
    return None                           # les deux valeurs échouent -> retour arrière