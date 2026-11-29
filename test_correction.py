"""On vérifie nos solveurs contre la FORCE BRUTE sur 3000 petites formules au hasard."""
import itertools
import random

from cdcl import CDCL
from dpll import dpll, verifier


def force_brute(n, clauses):
    """Essaie TOUTES les combinaisons possibles (2 puissance n). Lent, mais jamais faux."""
    for valeurs in itertools.product([False, True], repeat=n):
        modele = {v + 1: valeurs[v] for v in range(n)}
        if verifier(clauses, modele):
            return True          # une combinaison marche : SAT
    return False                 # aucune ne marche : UNSAT


rng = random.Random(0)
for essai in range(3000):
    # une petite formule au hasard : 1 à 10 variables, 1 à 40 clauses
    n = rng.randint(1, 10)
    clauses = [[rng.choice([-1, 1]) * rng.randint(1, n) for _ in range(rng.randint(1, 4))]
               for _ in range(rng.randint(1, 40))]

    bonne_reponse = force_brute(n, clauses)

    reponse_dpll = dpll(clauses, {}, {"decisions": 0, "conflits": 0, "propagations": 0})
    reponse_cdcl = CDCL(n, clauses).resoudre()

    for nom, modele in [("DPLL", reponse_dpll), ("CDCL", reponse_cdcl)]:
        assert (modele is not None) == bonne_reponse, f"{nom} se trompe sur : {clauses}"
        if modele is not None:
            for v in range(1, n + 1):
                modele.setdefault(v, False)
            assert verifier(clauses, modele), f"{nom} donne une fausse solution : {clauses}"

print("✅ 3000 formules testées : DPLL et CDCL donnent toujours la même réponse que la force brute.")