# -*- coding: utf-8 -*-
"""
Tout ce que Whalium dit, rangé par situation, et la fenêtre pour le personnaliser.
Les phrases modifiées sont gardées dans Documents\\Whalium\\dialogues.json.
"""

import random
import tkinter as tk
from tkinter import messagebox, ttk

from whalium_coeur import BAVARDAGES, BRAVOS, CARESSES, LUMIERE, OR, RAPPELS_PAUSE, U
from whalium_outils import Panneau, Stockage, boutons

# (groupe, clé, nom affiché, quand elle le dit, phrases d'origine)
DIALOGUES = [
    ("Quand tu t'occupes d'elle", "accueil", "Quand elle arrive",
     "Au lancement de Whalium.",
     ["Salut, moi c'est Whalium !\nClique-moi, ou clic droit pour le menu."]),
    ("Quand tu t'occupes d'elle", "caresse", "Caresse (clic)",
     "Quand tu cliques sur elle.",
     list(CARESSES)),
    ("Quand tu t'occupes d'elle", "caresses_compte", "Caresses en série",
     "Toutes les 10 caresses. {n} est remplacé par le nombre de caresses.",
     ["{n} caresses ! Je suis la baleine la plus gâtée de l'océan."]),
    ("Quand tu t'occupes d'elle", "chatouille", "Chatouilles (double-clic)",
     "Quand tu double-cliques sur elle.",
     ["Hihihi ! Arrête, ça chatouille !", "Pas les nageoires, pas les nageoires !", "Glouhahaha !"]),
    ("Quand tu t'occupes d'elle", "caresse_douce", "Caresse à la souris",
     "Quand tu passes doucement la souris sur elle, sans cliquer.",
     ["Mmmh... des caresses. Je ronronne en ultrasons.", "Oh oui, juste là, derrière l'évent.", "Glou... trop bien."]),
    ("Quand tu t'occupes d'elle", "souleve", "Quand tu la soulèves",
     "Quand tu la déplaces en la faisant glisser (pas à chaque fois).",
     ["Hé ! Repose-moi dans l'eau !"]),
    ("Quand tu t'occupes d'elle", "reveil", "Réveillée par une caresse",
     "Quand tu la caresses pendant sa sieste.",
     ["Hein ? Je dormais pas, j'écoutais les vagues !"]),
    ("Quand tu t'occupes d'elle", "suit", "Quand elle te rejoint",
     "Quand elle nage jusqu'à ta souris.",
     ["Coucou !", "Te voilà !", "Bloup !"]),
    ("Quand tu t'occupes d'elle", "solitude", "Quand elle s'ennuie",
     "Quand tu ne t'es pas occupé d'elle depuis longtemps.",
     ["Tu m'as un peu oubliée...", "Une petite caresse ? Glou...", "Je m'ennuie dans ma flaque."]),
    ("Quand tu t'occupes d'elle", "garde_robe", "Nouvel accessoire",
     "Quand tu lui mets un accessoire dans sa garde-robe.",
     ["Ça me va bien, non ?", "Trop la classe !", "Je me sens élégante."]),

    ("Toute seule", "bavardage", "Bavardages",
     "De temps en temps, quand elle se balade (sauf en mode discret ou concentré).",
     list(BAVARDAGES)),
    ("Toute seule", "dodo", "Pendant la sieste",
     "Toutes les 3 secondes pendant qu'elle dort.",
     ["Zzz... bloup..."]),
    ("Toute seule", "baille", "Au réveil",
     "Quand elle se réveille toute seule.",
     ["*bâille*"]),
    ("Toute seule", "musique", "Quand tu mets de la musique",
     "Quand un nouveau morceau commence. {titre} est remplacé par le titre du morceau.",
     ["Oh, « {titre} » ! Je danse.", "J'adore ce morceau !", "De la musique ! Mes nageoires bougent toutes seules."]),
    ("Toute seule", "retour", "Après un plein écran",
     "Quand elle revient après un jeu ou une vidéo en plein écran.",
     ["Je reviens ! C'était bien ?", "Coucou, de retour dans ma flaque.", "Fini, l'écran géant ?"]),
    ("Toute seule", "deja_la", "Si tu la relances",
     "Quand tu ouvres Whalium alors qu'elle est déjà là.",
     ["Je suis là ! Une seule baleine suffit, non ?"]),
    ("Toute seule", "au_revoir", "Au revoir",
     "Quand tu la fermes.",
     ["Je retourne à l'océan. À plus !"]),

    ("Tes journées", "bonjour", "Bonjour",
     "La première phrase de son bonjour quotidien (la suite parle de tes tâches et de ton agenda).",
     ["Contente de te revoir."]),
    ("Tes journées", "bravo", "Tâche terminée",
     "Quand tu coches une tâche.",
     list(BRAVOS)),
    ("Tes journées", "bilan", "Fin du bilan du soir",
     "La phrase qui termine le bilan de la journée.",
     ["Repose-toi bien ce soir."]),
    ("Tes journées", "pause", "Rappels de pause",
     "Toutes les 45 minutes, si les rappels de pause sont activés.",
     list(RAPPELS_PAUSE)),
    ("Tes journées", "midi", "Midi",
     "Une fois par jour, entre 12 h et 14 h.",
     ["C'est l'heure de manger ! Moi, ce sera du krill.", "Pause déjeuner ? Ton cerveau a besoin de carburant."]),
    ("Tes journées", "gouter", "Goûter",
     "Une fois par jour, entre 16 h et 17 h.",
     ["L'heure du goûter ! Un verre d'eau aussi, ça compte."]),
    ("Tes journées", "nuit", "Il est tard",
     "Une fois par nuit, après 23 h. Elle s'endort ensuite.",
     ["Il se fait tard... Tu devrais penser à dormir.",
      "Il est plus de 23 h. Même les baleines dorment, tu sais."]),

    ("Ses jeux", "inondation", "Début d'inondation",
     "Quand elle inonde l'écran.",
     ["Glou glou... Tout le monde à l'eau !"]),
    ("Ses jeux", "inondation_deja", "Déjà inondé",
     "Quand tu demandes une inondation alors que l'écran est déjà sous l'eau.",
     ["C'est déjà la mer, ici !"]),
    ("Ses jeux", "inondation_fin", "Fin d'inondation",
     "Quand l'eau redescend.",
     ["Bon... j'ai tout bu."]),
    ("Ses jeux", "coup_de_queue", "Coup de queue",
     "Juste avant son grand saut.",
     ["Attention... COUP DE QUEUE !"]),
    ("Ses jeux", "coup_dans_eau", "Coup de queue dans l'eau",
     "Quand tu demandes un coup de queue pendant une inondation.",
     ["Dans l'eau, ça fait juste des vagues !"]),
    ("Ses jeux", "fissure", "Écran fissuré",
     "Quand elle retombe lourdement et fissure l'écran.",
     ["BOUM !", "Oups... j'ai cassé ton écran.", "Une baleine, ça pèse lourd !"]),
    ("Ses jeux", "plouf", "Plongeon",
     "Quand elle retombe dans l'eau pendant une inondation.",
     ["Plouf !", "SPLASH !"]),

    ("Selon l'appli ouverte", "appli_code", "Tu codes",
     "Quand tu ouvres un éditeur de code (VS Code, PyCharm...).",
     ["Tu codes ? Si tu bloques, colle-moi ton code dans « Discuter avec moi ».",
      "Une erreur bizarre ? Mon cerveau aime bien les énigmes de code."]),
    ("Selon l'appli ouverte", "appli_texte", "Tu écris",
     "Quand tu ouvres Word ou un traitement de texte.",
     ["Tu écris ? Je peux t'aider à reformuler un passage, clic droit puis « Discuter avec moi ».",
      "Un document en cours ! Pense à enregistrer de temps en temps."]),
    ("Selon l'appli ouverte", "appli_mail", "Tes mails",
     "Quand tu ouvres Outlook ou Thunderbird.",
     ["Un mail délicat à écrire ? Je peux t'en proposer une version."]),
    ("Selon l'appli ouverte", "appli_tableur", "Un tableur",
     "Quand tu ouvres Excel.",
     ["Des tableaux ! Je préfère les tableaux de corail, mais je compatis."]),
    ("Selon l'appli ouverte", "appli_discussion", "Une messagerie",
     "Quand tu ouvres Discord, WhatsApp, Teams ou Slack.",
     ["Dis bonjour de ma part !"]),
]

PAR_CLE = {cle: (groupe, nom, aide, phrases) for groupe, cle, nom, aide, phrases in DIALOGUES}
_store = None
_perso = None


def _charger():
    global _store, _perso
    if _store is None:
        _store = Stockage("dialogues.json", {})
        _perso = _store.lire()
    return _perso


def phrases(cle):
    """Les phrases en vigueur pour cette situation (les tiennes, sinon celles d'origine)."""
    perso = _charger().get(cle)
    return perso if perso else PAR_CLE[cle][3]


def phrase(cle, **valeurs):
    """Une phrase au hasard pour cette situation, avec {n}, {titre}... remplacés."""
    texte = random.choice(phrases(cle))
    for k, v in valeurs.items():
        texte = texte.replace("{" + k + "}", str(v))
    return texte


def modifier(cle, liste):
    perso = _charger()
    if liste and liste != PAR_CLE[cle][3]:
        perso[cle] = liste
    else:
        perso.pop(cle, None)
    _store.ecrire(perso)


def est_modifie(cle):
    return cle in _charger()


# ================================================================== la fenêtre

class FenetreDialogues(Panneau):
    def __init__(self, app):
        super().__init__(app, "dialogues", "Ses dialogues", 900, 640)
        self.win.minsize(int(760 * U), int(520 * U))
        c = self.cadre
        ttk.Label(c, text="Ses dialogues", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text="Choisis une situation à gauche, puis écris ce qu'elle dit : une phrase par ligne. "
                          "Elle en choisit une au hasard à chaque fois.", style="Aide.TLabel",
                  wraplength=int(840 * U), justify="left").pack(anchor="w", pady=(4, 12))

        corps = ttk.Frame(c)
        corps.pack(fill="both", expand=True)

        # à gauche : les situations, rangées par groupe
        gauche = ttk.Frame(corps)
        gauche.pack(side="left", fill="y")
        ttk.Style(self.win).configure("Dialogues.Treeview", rowheight=int(32 * U), font=("Segoe UI", 11))
        self.arbre = a = ttk.Treeview(gauche, show="tree", selectmode="browse", style="Dialogues.Treeview")
        a.column("#0", width=int(270 * U))
        a.tag_configure("groupe", foreground=LUMIERE, font=("Segoe UI Semibold", 10))
        a.tag_configure("modifie", foreground=OR)
        defil = ttk.Scrollbar(gauche, orient="vertical", command=a.yview)
        a.configure(yscrollcommand=defil.set)
        a.pack(side="left", fill="y")
        defil.pack(side="left", fill="y")
        groupes = {}
        for groupe, cle, nom, _, _ in DIALOGUES:
            if groupe not in groupes:
                groupes[groupe] = a.insert("", "end", iid="g:" + groupe, text=groupe, open=True, tags=("groupe",))
            a.insert(groupes[groupe], "end", iid=cle, text=nom)
        a.bind("<<TreeviewSelect>>", self.choisir)

        # à droite : la situation choisie
        droite = ttk.Frame(corps, padding=(int(18 * U), 0, 0, 0))
        droite.pack(side="left", fill="both", expand=True)
        self.nom = ttk.Label(droite, text="", style="Gras.TLabel", font=("Segoe UI Semibold", 13))
        self.nom.pack(anchor="w")
        self.aide = ttk.Label(droite, text="", style="Aide.TLabel", wraplength=int(520 * U), justify="left")
        self.aide.pack(anchor="w", pady=(2, 8))
        bas = ttk.Frame(droite)
        bas.pack(side="bottom", fill="x", pady=(10, 0))
        self.etat = ttk.Label(droite, text="", style="Aide.TLabel")
        self.etat.pack(side="bottom", anchor="w", pady=(6, 0))
        self.zone = tk.Text(droite, wrap="word", relief="flat", bd=0, highlightthickness=1, undo=True,
                            padx=int(12 * U), pady=int(10 * U), font=("Segoe UI", 12), spacing1=4, spacing3=4)
        self.zone.pack(fill="both", expand=True)
        self.zone.bind("<<Modified>>", self.modifie)
        r, (self.b_enregistrer, self.b_essayer, self.b_origine) = boutons(
            bas, ("Enregistrer", self.enregistrer, "Accent.TButton"), ("L'entendre", self.essayer),
            ("Revenir aux phrases d'origine", self.origine))
        r.pack(side="left")
        self.win.bind("<Control-s>", lambda e: self.enregistrer())

        self.cle = None
        self.sale = False
        self.marquer()
        premier = DIALOGUES[0][1]
        a.selection_set(premier)
        a.focus(premier)

    # ---------- affichage
    def marquer(self):
        for _, cle, nom, _, _ in DIALOGUES:
            self.arbre.item(cle, text=("✎ " if est_modifie(cle) else "") + nom,
                            tags=("modifie",) if est_modifie(cle) else ())

    def choisir(self, e=None):
        sel = self.arbre.selection()
        if not sel or sel[0].startswith("g:"):
            if sel and sel[0].startswith("g:"):
                enfants = self.arbre.get_children(sel[0])
                if enfants:
                    self.arbre.selection_set(enfants[0])
            return
        cle = sel[0]
        if cle == self.cle:
            return
        if self.sale and self.cle and not self.demander_enregistrer():
            self.arbre.selection_set(self.cle)
            return
        self.cle = cle
        _, nom, aide, _ = PAR_CLE[cle]
        self.nom.config(text=nom)
        self.aide.config(text=aide)
        self.zone.delete("1.0", "end")
        self.zone.insert("1.0", "\n".join(p.replace("\n", " / ") for p in phrases(cle)))
        self.zone.edit_reset()
        self.zone.edit_modified(False)
        self.sale = False
        self.maj_etat()

    def maj_etat(self):
        if self.sale:
            texte = "Modifications pas encore enregistrées (Ctrl+S)."
        elif est_modifie(self.cle):
            texte = "Ce sont tes phrases."
        else:
            texte = "Ce sont les phrases d'origine."
        self.etat.config(text=texte)

    def modifie(self, e=None):
        if self.zone.edit_modified():
            self.sale = True
            self.maj_etat()

    def lignes(self):
        texte = self.zone.get("1.0", "end")
        return [l.strip().replace(" / ", "\n") for l in texte.splitlines() if l.strip()]

    # ---------- actions
    def demander_enregistrer(self):
        rep = messagebox.askyesnocancel("Whalium", "Enregistrer les phrases que tu viens de modifier ?",
                                        parent=self.win)
        if rep is None:
            return False
        if rep:
            self.enregistrer()
        self.sale = False
        return True

    def enregistrer(self):
        if not self.cle:
            return
        liste = self.lignes()
        if not liste:
            messagebox.showinfo("Whalium", "Écris au moins une phrase. Pour reprendre celles d'origine, "
                                "clique sur « Revenir aux phrases d'origine ».", parent=self.win)
            return
        modifier(self.cle, liste)
        self.zone.edit_modified(False)
        self.sale = False
        self.marquer()
        self.maj_etat()
        self.app.bulle.dire("C'est noté, je dirai ça maintenant !", 2.5)

    def essayer(self):
        liste = self.lignes() or phrases(self.cle)
        texte = random.choice(liste).replace("{n}", "10").replace("{titre}", "Chanson des vagues")
        self.app.annoncer(texte, 4, sauter=False)

    def origine(self):
        if not self.cle:
            return
        modifier(self.cle, [])
        self.cle, ancien = None, self.cle
        self.sale = False
        self.marquer()
        self.arbre.selection_set(ancien)
        self.choisir()

    def fermer(self):
        if self.sale and not self.demander_enregistrer():
            return
        super().fermer()
