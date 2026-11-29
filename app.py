import html
import random
import time

import altair as alt
import pandas as pd
import streamlit as st

from cdcl import CDCL
from dpll import dpll, verifier

# =============================================================================
#  CONFIGURATION ET STYLE
# =============================================================================
st.set_page_config(page_title="Mini solveur SAT", page_icon="🧩", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 2rem; max-width: 1200px;}
.hero {background: #1d2b4f; color: #fff; border-radius: 16px; padding: 28px 32px; margin-bottom: 24px;}
.hero h1 {color: #fff; margin: 0; font-size: 2.1rem;}
.hero p {color: #c9d4ee; margin: 6px 0 0 0; font-size: 1.05rem;}
.hero .tag {display: inline-block; background: #2a78d6; color: #fff; border-radius: 999px;
            padding: 3px 12px; font-size: .8rem; margin-right: 6px; margin-top: 12px;}
.carte {border: 1px solid #e3e7ef; border-radius: 12px; padding: 18px 20px; background: #fff;}
.titre-dpll {border-left: 5px solid #eb6834; padding-left: 10px; font-weight: 600; font-size: 1.25rem;}
.titre-cdcl {border-left: 5px solid #2a78d6; padding-left: 10px; font-weight: 600; font-size: 1.25rem;}
.puce {display: inline-block; border-radius: 6px; padding: 2px 8px; margin: 2px; font-family: monospace; font-size: .9rem;}
.vrai {background: #e3f4ea; color: #1b6b3a;}
.faux {background: #eef0f4; color: #5b6272;}
.trace {background: #f7f8fb; border: 1px solid #e3e7ef; border-radius: 12px; padding: 14px 16px;
        font-family: monospace; font-size: .92rem; line-height: 1.75;}
.t-pari {color: #6b3fc4; font-weight: 600;}
.t-prop {color: #4a5263;}
.t-conflit {color: #c62828; font-weight: 700;}
.t-uip {color: #9a5b00; font-weight: 700; background: #fff4dc; border-radius: 4px; padding: 1px 4px;}
.t-restart {color: #2a78d6; font-weight: 600;}
.sudoku {border-collapse: collapse; margin: 8px auto;}
.sudoku td {width: 42px; height: 42px; text-align: center; font-size: 1.25rem; border: 1px solid #c9cfdb;}
.sudoku tr:nth-child(3n) td {border-bottom: 3px solid #1d2b4f;}
.sudoku tr:first-child td {border-top: 3px solid #1d2b4f;}
.sudoku td:nth-child(3n) {border-right: 3px solid #1d2b4f;}
.sudoku td:first-child {border-left: 3px solid #1d2b4f;}
.donne {font-weight: 700; color: #1d2330; background: #f3f5f9;}
.trouve {color: #2a78d6;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>🧩 Mini solveur SAT</h1>
  <p>De DPLL à CDCL : comment les solveurs modernes apprennent de leurs erreurs.</p>
  <span class="tag">Ikram Dadoune</span><span class="tag">Rania Debbihi</span>
  <span class="tag">Exposé du 1er décembre 2026</span>
</div>
""", unsafe_allow_html=True)

# =============================================================================
#  OUTILS
# =============================================================================
EXEMPLES = {
    "Exemple du tableau (Rania)": "p cnf 7 5\n1 3 4 0\n-4 5 0\n-4 6 0\n-5 -6 1 0\n2 7 0",
    "La soirée (Ali, Sara, Yanis, Lina)": "p cnf 4 4\n1 2 0\n-1 3 0\n-1 -3 0\n-2 4 0",
    "Formule insatisfiable": "p cnf 2 3\n1 0\n-1 2 0\n-2 0",
}


def lire_texte(texte):
    """Transforme un texte DIMACS en (nombre de variables, liste de clauses)."""
    n, clauses, courante = 0, [], []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("c"):
            continue
        if ligne.startswith("p"):
            n = int(ligne.split()[2])
            continue
        for tok in ligne.split():
            lit = int(tok)
            if lit == 0:
                clauses.append(courante)
                courante = []
            else:
                courante.append(lit)
    return n, clauses


def joli(lit):
    return f"x{lit}" if lit > 0 else f"¬x{-lit}"


def afficher_solution(modele, n, clauses):
    """Message vert/rouge + la solution sous forme de petites pastilles."""
    if modele is None:
        st.error("**INSATISFIABLE** : aucune solution possible.", icon="❌")
        return
    for v in range(1, n + 1):
        modele.setdefault(v, False)
    st.success(f"**SATISFIABLE** — solution vérifiée : {verifier(clauses, modele)}", icon="✅")
    puces = "".join(f'<span class="puce {"vrai" if modele[v] else "faux"}">x{v} = {int(modele[v])}</span>'
                    for v in range(1, n + 1))
    st.markdown(puces, unsafe_allow_html=True)


def afficher_trace(lignes):
    """Affiche la trace de CDCL avec une couleur par type d'événement."""
    morceaux = []
    for ligne in lignes:
        retrait = (len(ligne) - len(ligne.lstrip())) // 6      # 6 espaces = 1 niveau
        texte = html.escape(ligne.strip())
        if texte.startswith("pari"):
            classe = "t-pari"
        elif texte.startswith("CONFLIT") or "INSATISFIABLE" in texte:
            classe = "t-conflit"
        elif texte.startswith("1er UIP"):
            classe = "t-uip"
        elif texte.startswith("REDÉMARRAGE"):
            classe = "t-restart"
        else:
            classe = "t-prop"
        morceaux.append(f'<div style="padding-left:{retrait * 28}px"><span class="{classe}">{texte}</span></div>')
    st.markdown(f'<div class="trace">{"".join(morceaux)}</div>', unsafe_allow_html=True)


# =============================================================================
#  BARRE LATÉRALE : LA FORMULE
# =============================================================================
with st.sidebar:
    st.header("📝 La formule")
    choix = st.selectbox("Choisir un exemple", list(EXEMPLES.keys()))
    texte = st.text_area("Format DIMACS", value=EXEMPLES[choix], height=200)
    try:
        n, clauses = lire_texte(texte)
    except ValueError:
        st.error("Formule invalide : seuls des nombres entiers sont autorisés.")
        st.stop()
    c1, c2 = st.columns(2)
    c1.metric("Variables", n)
    c2.metric("Clauses", len(clauses))
    st.markdown("**Lecture :**")
    for i, c in enumerate(clauses, 1):
        st.markdown(f"`c{i}`  {' ∨ '.join(joli(l) for l in c)}")

    st.divider()
    st.header("⚙️ Options de CDCL")
    vsids = st.toggle("VSIDS (choix des variables)", value=True)
    redemarrages = st.toggle("Redémarrages", value=True)

# =============================================================================
#  LES ONGLETS
# =============================================================================
onglet1, onglet2, onglet3 = st.tabs(["⚔️  DPLL contre CDCL", "📈  Grosses formules", "🔢  Sudoku"])

# ----------------------------------------------------------- ONGLET 1 : DUEL
with onglet1:
    st.write("On résout **la même formule** avec les deux algorithmes, côte à côte.")
    if st.button("▶  Résoudre avec les deux", type="primary"):
        gauche, droite = st.columns(2, gap="large")

        with gauche:
            st.markdown('<div class="titre-dpll">DPLL (1962)</div>', unsafe_allow_html=True)
            st.caption("Propagation + retour arrière chronologique")
            stats = {"decisions": 0, "conflits": 0, "propagations": 0}
            debut = time.time()
            modele = dpll(clauses, {}, stats)
            duree = time.time() - debut
            afficher_solution(modele, n, clauses)
            m1, m2, m3 = st.columns(3)
            m1.metric("Décisions", stats["decisions"], border=True)
            m2.metric("Conflits", stats["conflits"], border=True)
            m3.metric("Propagations", stats["propagations"], border=True)
            st.caption(f"⏱ {duree * 1000:.2f} ms")

        with droite:
            st.markdown('<div class="titre-cdcl">CDCL (moderne)</div>', unsafe_allow_html=True)
            st.caption("Apprentissage de clauses + retour arrière non chronologique")
            solveur = CDCL(n, clauses, vsids=vsids, redemarrages=redemarrages, avec_trace=True)
            debut = time.time()
            modele = solveur.resoudre()
            duree = time.time() - debut
            afficher_solution(modele, n, clauses)
            m1, m2, m3 = st.columns(3)
            m1.metric("Décisions", solveur.stats["decisions"], border=True)
            m2.metric("Conflits", solveur.stats["conflits"], border=True)
            m3.metric("Règles apprises", solveur.stats["appris"], border=True)
            st.caption(f"⏱ {duree * 1000:.2f} ms")

        st.subheader("🔎 Ce que CDCL a fait, étape par étape")
        st.markdown(
            '<span class="t-pari">pari</span> · <span class="t-prop">propagation</span> · '
            '<span class="t-conflit">conflit</span> · <span class="t-uip">apprentissage</span> · '
            '<span class="t-restart">redémarrage</span>', unsafe_allow_html=True)
        afficher_trace(solveur.trace[:300])
        if len(solveur.trace) > 300:
            st.caption(f"(trace coupée : {len(solveur.trace)} lignes au total)")

# -------------------------------------------------- ONGLET 2 : COMPARAISON
with onglet2:
    def generer_3sat(nb_var, graine):
        """Formule 3-SAT au hasard : 4,26 × n règles de 3 littéraux."""
        rng = random.Random(graine)
        resultat = []
        for _ in range(round(4.26 * nb_var)):
            variables = rng.sample(range(1, nb_var + 1), 3)
            resultat.append([v if rng.random() < 0.5 else -v for v in variables])
        return resultat

    st.write("Formules **3-SAT aléatoires** au seuil de difficulté (4,26 règles par variable).")
    TAILLES = [20, 40, 60, 80, 100]
    r1, r2 = st.columns(2)
    taille_max = r1.select_slider("Taille maximale (variables)", options=TAILLES, value=60)
    nb = r2.slider("Formules par taille", 1, 5, 3)

    if st.button("▶  Lancer la comparaison", type="primary"):
        tailles = [t for t in TAILLES if t <= taille_max]
        lignes = []
        barre = st.progress(0.0, text="Calcul en cours...")
        fait = 0
        for t in tailles:
            for g in range(nb):
                cl = generer_3sat(t, graine=1000 * t + g)
                stats = {"decisions": 0, "conflits": 0, "propagations": 0}
                debut = time.time()
                dpll(cl, {}, stats)
                lignes.append({"Variables": t, "Solveur": "DPLL",
                               "Conflits": stats["conflits"], "Temps (s)": time.time() - debut})
                s = CDCL(t, cl, vsids=vsids, redemarrages=redemarrages)
                debut = time.time()
                s.resoudre()
                lignes.append({"Variables": t, "Solveur": "CDCL",
                               "Conflits": s.stats["conflits"], "Temps (s)": time.time() - debut})
                fait += 1
                barre.progress(fait / (len(tailles) * nb), text=f"{t} variables, formule {g + 1}/{nb}")
        barre.empty()

        resume = pd.DataFrame(lignes).groupby(["Variables", "Solveur"], as_index=False).median()
        resume["Conflits (graphique)"] = resume["Conflits"].clip(lower=1)   # log(0) impossible
        plus_grand = resume[resume["Variables"] == tailles[-1]].set_index("Solveur")
        k1, k2, k3 = st.columns(3)
        k1.metric(f"Conflits DPLL ({tailles[-1]} var.)", f"{plus_grand.loc['DPLL', 'Conflits']:.0f}", border=True)
        k2.metric(f"Conflits CDCL ({tailles[-1]} var.)", f"{plus_grand.loc['CDCL', 'Conflits']:.0f}", border=True)
        rapport = plus_grand.loc["DPLL", "Conflits"] / max(plus_grand.loc["CDCL", "Conflits"], 1)
        k3.metric("Conflits en moins avec CDCL", f"÷ {rapport:.1f}", border=True)

        graphique = alt.Chart(resume).mark_line(point=alt.OverlayMarkDef(size=90), strokeWidth=3).encode(
            x=alt.X("Variables:Q", title="Nombre de variables", axis=alt.Axis(values=tailles)),
            y=alt.Y("Conflits (graphique):Q", title="Conflits (médiane, échelle log)", scale=alt.Scale(type="log")),
            color=alt.Color("Solveur:N", scale=alt.Scale(domain=["CDCL", "DPLL"], range=["#2a78d6", "#eb6834"]),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=["Solveur", "Variables", "Conflits", alt.Tooltip("Temps (s):Q", format=".3f")],
        ).properties(height=380)
        st.altair_chart(graphique, width="stretch")

        with st.expander("Voir le tableau des chiffres"):
            tableau = resume.pivot(index="Variables", columns="Solveur", values=["Conflits", "Temps (s)"])
            st.dataframe(tableau.style.format("{:.3f}", subset=["Temps (s)"])
                         .format("{:.0f}", subset=["Conflits"]), width="stretch")

# ------------------------------------------------------- ONGLET 3 : SUDOKU
with onglet3:
    SUDOKU = """1 0 0 0 0 7 0 9 0
0 3 0 0 2 0 0 0 8
0 0 9 6 0 0 5 0 0
0 0 5 3 0 0 9 0 0
0 1 0 0 8 0 0 0 2
6 0 0 0 0 4 0 0 0
3 0 0 0 0 0 0 1 0
0 4 0 0 0 0 0 0 7
0 0 7 0 0 0 3 0 0"""

    def x(l, c, k):
        """Numéro de la variable « la case (l, c) contient le chiffre k »."""
        return 81 * l + 9 * c + k

    def sudoku_en_sat(grille):
        regles = []
        for l in range(9):
            for c in range(9):
                regles.append([x(l, c, k) for k in range(1, 10)])
                for k1 in range(1, 10):
                    for k2 in range(k1 + 1, 10):
                        regles.append([-x(l, c, k1), -x(l, c, k2)])
        groupes = [[(l, c) for c in range(9)] for l in range(9)]
        groupes += [[(l, c) for l in range(9)] for c in range(9)]
        groupes += [[(3 * a + i, 3 * b + j) for i in range(3) for j in range(3)]
                    for a in range(3) for b in range(3)]
        for groupe in groupes:
            for k in range(1, 10):
                regles.append([x(l, c, k) for l, c in groupe])
                for i in range(9):
                    for j in range(i + 1, 9):
                        (l1, c1), (l2, c2) = groupe[i], groupe[j]
                        regles.append([-x(l1, c1, k), -x(l2, c2, k)])
        for l in range(9):
            for c in range(9):
                if grille[l][c] != 0:
                    regles.append([x(l, c, grille[l][c])])
        return regles

    def dessiner_grille(grille, solution=None):
        lignes_html = ""
        for l in range(9):
            cases = ""
            for c in range(9):
                if grille[l][c] != 0:
                    cases += f'<td class="donne">{grille[l][c]}</td>'
                elif solution:
                    cases += f'<td class="trouve">{solution[l][c]}</td>'
                else:
                    cases += "<td></td>"
            lignes_html += f"<tr>{cases}</tr>"
        st.markdown(f'<table class="sudoku">{lignes_html}</table>', unsafe_allow_html=True)

    gauche, droite = st.columns([1, 1.3], gap="large")
    with gauche:
        st.write("Un Sudoku réputé **parmi les plus difficiles** (« AI Escargot »). 0 = case vide.")
        texte_sudoku = st.text_area("Grille", value=SUDOKU, height=250, label_visibility="collapsed")
        try:
            grille = [[int(t) for t in ligne.split()] for ligne in texte_sudoku.strip().splitlines()]
            assert len(grille) == 9 and all(len(ligne) == 9 for ligne in grille)
        except (ValueError, AssertionError):
            st.error("La grille doit avoir 9 lignes de 9 chiffres.")
            st.stop()
        lancer = st.button("▶  Résoudre avec CDCL", type="primary")

    with droite:
        if lancer:
            regles = sudoku_en_sat(grille)
            solveur = CDCL(729, regles, vsids=vsids, redemarrages=redemarrages)
            debut = time.time()
            modele = solveur.resoudre()
            duree = time.time() - debut
            if modele is None:
                st.error("Ce Sudoku n'a pas de solution.", icon="❌")
                dessiner_grille(grille)
            else:
                solution = [[next(k for k in range(1, 10) if modele[x(l, c, k)]) for c in range(9)]
                            for l in range(9)]
                dessiner_grille(grille, solution)
                s1, s2, s3 = st.columns(3)
                s1.metric("Règles SAT", f"{len(regles):,}".replace(",", " "), border=True)
                s2.metric("Conflits", solveur.stats["conflits"], border=True)
                s3.metric("Temps", f"{duree:.2f} s", border=True)
        else:
            dessiner_grille(grille)
            st.caption("Gras = chiffres donnés · bleu = chiffres trouvés par le solveur")
