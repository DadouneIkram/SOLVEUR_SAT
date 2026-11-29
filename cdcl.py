def nom(lit):
    """3 -> 'x3'   et   -3 -> '¬x3'"""
    return f"x{lit}" if lit > 0 else f"¬x{-lit}"


class CDCL:
    def __init__(self, n, clauses, vsids=True, redemarrages=True, avec_trace=False):
        self.n = n
        self.clauses = [list(dict.fromkeys(c)) for c in clauses]  # enlève les doublons
        self.valeur = [None] * (n + 1)   # None = pas encore décidé
        self.niveau = [0] * (n + 1)      # à quel pari la valeur a été donnée
        self.raison = [None] * (n + 1)   # quelle règle l'a forcée (None = c'est un pari)
        self.trail = []                  # l'historique, dans l'ordre
        self.niveau_actuel = 0           # combien de paris on a faits
        self.debut_niveau = []           # où commence chaque niveau dans le trail
        self.stats = {"decisions": 0, "conflits": 0, "propagations": 0,
                      "appris": 0, "redemarrages": 0}

        # Techniques modernes
        self.vsids = vsids                       # choisir les variables "à problème"
        self.redemarrages = redemarrages         # recommencer de temps en temps
        self.activite = [0.0] * (n + 1)          # les points VSIDS de chaque variable
        self.bonus = 1.0                         # combien de points on donne
        self.phase = [False] * (n + 1)           # dernière valeur connue (phase saving)

        # Pour afficher ce qui se passe (seulement sur les petits exemples)
        self.avec_trace = avec_trace
        self.trace = []

    # ---------------------------------------------------------------- le cahier
    def noter(self, texte):
        if self.avec_trace:
            self.trace.append("      " * self.niveau_actuel + texte)

    def valeur_lit(self, lit):
        """Est-ce que ce littéral est vrai, faux, ou pas encore connu ?"""
        v = self.valeur[abs(lit)]
        if v is None:
            return None
        return v if lit > 0 else not v

    def affecter(self, lit, raison):
        """On note dans le cahier : lit devient vrai."""
        v = abs(lit)
        self.valeur[v] = lit > 0
        self.niveau[v] = self.niveau_actuel
        self.raison[v] = raison
        self.trail.append(lit)

    def texte_clause(self, i):
        return "(" + " ∨ ".join(nom(l) for l in self.clauses[i]) + ")"

    # ------------------------------------------------------------- propagation
    def propager(self):
        """Applique toutes les obligations. Renvoie le numéro de la règle en conflit, ou None."""
        change = True
        while change:
            change = False
            for i, clause in enumerate(self.clauses):
                libres = []
                satisfaite = False
                for lit in clause:
                    val = self.valeur_lit(lit)
                    if val is True:
                        satisfaite = True
                        break
                    if val is None:
                        libres.append(lit)
                if satisfaite:
                    continue
                if len(libres) == 0:
                    return i                      # CONFLIT : la règle i est impossible
                if len(libres) == 1:
                    self.affecter(libres[0], i)   # obligé ! et la raison, c'est la règle i
                    self.stats["propagations"] += 1
                    self.noter(f"propagation {nom(libres[0])}   (à cause de c{i + 1} {self.texte_clause(i)})")
                    change = True
        return None

    # ------------------------------------------------------ analyse du conflit
    def analyser(self, i):
        """Remonte les raisons du conflit jusqu'au 1er UIP.
        Renvoie (règle apprise, niveau où revenir)."""
        appris = []          # les littéraux des niveaux d'avant
        vus = set()          # variables déjà regardées
        a_traiter = 0        # variables du niveau actuel pas encore remontées
        idx = len(self.trail) - 1
        clause = self.clauses[i]
        p = None
        while True:
            for lit in clause:
                if lit == p:
                    continue
                v = abs(lit)
                if v in vus or self.niveau[v] == 0:
                    continue
                vus.add(v)
                self.augmenter(v)                  # VSIDS : cette variable pose problème
                if self.niveau[v] == self.niveau_actuel:
                    a_traiter += 1                 # à remonter encore
                else:
                    appris.append(lit)             # niveau d'avant : va dans la règle apprise
            # on cherche, en remontant l'historique, la prochaine variable à remonter
            while abs(self.trail[idx]) not in vus:
                idx -= 1
            p = self.trail[idx]
            idx -= 1
            a_traiter -= 1
            if a_traiter == 0:
                break                              # p est le 1er UIP !
            clause = self.clauses[self.raison[abs(p)]]
        appris.insert(0, -p)
        niveau_retour = max((self.niveau[abs(l)] for l in appris[1:]), default=0)
        self.noter(f"1er UIP = {nom(p)}  →  on apprend ({' ∨ '.join(nom(l) for l in appris)})"
                   f"  →  retour au niveau {niveau_retour}")
        return appris, niveau_retour

    # ------------------------------------------------------------ retour arrière
    def retour_arriere(self, niveau):
        """Efface tout ce qui a été fait après le niveau donné."""
        if self.niveau_actuel <= niveau:
            return
        debut = self.debut_niveau[niveau]
        for lit in self.trail[debut:]:
            v = abs(lit)
            self.phase[v] = self.valeur[v]     # phase saving : on se souvient de la valeur
            self.valeur[v] = None
            self.raison[v] = None
            self.niveau[v] = 0
        del self.trail[debut:]
        del self.debut_niveau[niveau:]
        self.niveau_actuel = niveau

    # ------------------------------------------------------------------- VSIDS
    def augmenter(self, v):
        self.activite[v] += self.bonus
        if self.activite[v] > 1e100:           # éviter des nombres trop grands
            self.activite = [a * 1e-100 for a in self.activite]
            self.bonus *= 1e-100

    def choisir(self):
        """Choisit la prochaine variable à décider (None = toutes sont décidées)."""
        libres = [v for v in range(1, self.n + 1) if self.valeur[v] is None]
        if not libres:
            return None
        if self.vsids:
            return max(libres, key=lambda v: self.activite[v])   # la plus "à problème"
        return libres[0]                                          # sinon la première

    # ------------------------------------------------------- la boucle principale
    def resoudre(self):
        limite = 100          # nombre de conflits avant un redémarrage
        depuis = 0
        while True:
            i = self.propager()

            if i is not None:                              # ---- CONFLIT
                self.stats["conflits"] += 1
                depuis += 1
                self.noter(f"CONFLIT sur c{i + 1} {self.texte_clause(i)}")
                if self.niveau_actuel == 0:
                    self.noter("conflit sans aucun pari : la formule est INSATISFIABLE")
                    return None
                appris, niv = self.analyser(i)
                self.retour_arriere(niv)
                self.clauses.append(appris)
                self.stats["appris"] += 1
                self.affecter(appris[0], len(self.clauses) - 1)
                self.noter(f"propagation {nom(appris[0])}   (à cause de la règle apprise)")
                self.bonus *= 1.05                         # les conflits récents comptent plus
                if self.redemarrages and depuis >= limite:
                    self.retour_arriere(0)
                    self.stats["redemarrages"] += 1
                    self.noter("REDÉMARRAGE (on garde les règles apprises)")
                    depuis = 0
                    limite = int(limite * 1.5)

            else:                                          # ---- PAS DE CONFLIT
                v = self.choisir()
                if v is None:
                    return {u: self.valeur[u] for u in range(1, self.n + 1)}
                self.stats["decisions"] += 1
                self.debut_niveau.append(len(self.trail))
                self.niveau_actuel += 1
                lit = v if self.phase[v] else -v
                self.noter(f"pari {nom(lit)}   [niveau {self.niveau_actuel}]")
                self.affecter(lit, None)