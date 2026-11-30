def verifier(clauses, modele):
    """elle regarde chaque clause, et si une clause n'a aucun littéral vrai, la solution est fausse."""
    for clause in clauses:
        if not any(modele.get(abs(l)) == (l > 0) for l in clause): #aucun n'est vrai
            return False
    return True


def simplifier(clauses, lit):
    """on décide que lit est vrai, alors on enlève les clauses déjà respectées et on barre ce qui est devenu faux"""
    nouvelles = []
    for clause in clauses:
        if lit in clause:
            continue                      # règle déjà respectée : on l'enlève
        reste = [l for l in clause if l != -lit]   # on retire ce qui est devenu faux
        if not reste:
            return None                   # règle vide impossible : CONFLIT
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

    # 2. sinn on a trouvé une solution
    if not clauses:
        return modele

    # 3. DÉCISION : on choisit une valeur, et si ça échoue on essaie l'autre

    lit = -min(abs(l) for c in clauses for l in c) #plus petite variable restante, avec la valeur 0
    for essai in (lit, -lit): #0 puis 1
        stats["decisions"] += 1
        copie = dict(modele)
        copie[abs(essai)] = essai > 0
        nouvelles = simplifier(clauses, essai)
        if nouvelles is None:
            stats["conflits"] += 1
            continue
        resultat = dpll(nouvelles, copie, stats) #recursive
        if resultat is not None:
            return resultat
    return None                           # les deux valeurs échouent -> retour arrière