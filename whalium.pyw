# -*- coding: utf-8 -*-
"""
Whalium : une petite baleine de bureau, toujours dans sa flaque d'eau.

  Clic gauche ...... la caresser (elle saute et souffle)
  Glisser .......... la déplacer ; lâchée de haut, elle fissure l'écran
  Clic droit ....... menu : tâches, pomodoro, rappels, notes, favoris, rangement, infos du PC, jeux

Lancement : double-clic sur ce fichier (Python 3 requis).
Les trois fichiers whalium.pyw, whalium_coeur.py et whalium_outils.py doivent rester ensemble.
Tes données (tâches, notes, rappels, favoris) sont dans Documents\\Whalium.
"""

import os
import random
import subprocess
import time
import tkinter as tk

import whalium_maj as maj
from whalium_cerveau import MODELES, Cerveau
import whalium_systeme as systeme
from whalium_coeur import (BAVARDAGES, BRAVOS, CARESSES, CLE, COULEURS, H, IMAGES_PAR_SECONDE, RAPPEL_MINUTES,
                           RAPPELS_PAUSE, U, VITESSE, W, Bulle, Fissures, Inondation, construire,
                           zone_de_travail)
from whalium_outils import Badge, Outils, Panneau, Stockage, appliquer_style, dossier_donnees
import whalium_vie as vie_pc
from whalium_vie import Vie
from whalium_extras import (Agenda, FenetreGardeRobe, FenetrePersonnalite, FenetreRecherche,
                            FenetreSouvenirs, Jeu)

REGLAGES_DEFAUT = {
    "suivre_souris": True,
    "rappels_pause": True,
    "inonder_pomodoro": True,
    "alertes_pc": True,
    "accueil_fait": False,
}


class Whalium:
    def __init__(self):
        self.root = root = tk.Tk()
        root.title("Whalium")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", CLE)
        root.config(bg=CLE)
        appliquer_style(root)

        self.cache = {}
        self.label = tk.Label(root, bg=CLE, bd=0, highlightthickness=0, cursor="hand2")
        self.label.pack()
        self.bulle = Bulle(root)
        self.badge = Badge(root)

        maintenant = time.monotonic()
        self.zone = zone_de_travail(root)
        self.x = float(random.randint(self.zone[0], self.zone[2] - W))
        self.y = float(self.zone[1])            # arrive en tombant du haut
        self.vx = self.vy = 0.0
        self.sens = 1
        self.etat, self.fin_etat = "chute", 1e18
        self.arrivee = True                     # pas de fissure à l'arrivée
        self.fracasse = False
        self.dernier_bain = -10.0
        self.cible = self.x
        self.prochain_clignement = maintenant + 3
        self.fin_clignement = 0.0
        self.debut_souffle = -10.0
        self.prochain_souffle = maintenant + 6
        self.prochain_rappel = maintenant + RAPPEL_MINUTES * 60
        self.prochaine_zone = maintenant + 5
        self.prochain_zzz = 0.0
        self.appui = None
        self.glisse = False
        self.caresses = 0
        self.image_actuelle = None
        self.pos_actuelle = None
        self.inondation = None
        self.fissures = []
        self.nb_fissures = 0

        # réglages gardés d'une fois sur l'autre
        self.store_reglages = Stockage("reglages.json", REGLAGES_DEFAUT)
        valeurs = self.store_reglages.lire()
        self.reglages = {}
        for cle in REGLAGES_DEFAUT:
            var = tk.BooleanVar(value=bool(valeurs.get(cle, REGLAGES_DEFAUT[cle])))
            var.trace_add("write", lambda *a: self.sauver_reglages())
            self.reglages[cle] = var
        couleur = valeurs.get("couleur", "bleu")
        self.couleur = tk.StringVar(value=couleur if couleur in COULEURS else "bleu")
        version_vue = valeurs.get("version_vue")
        self.maj = maj.MiseAJour(self)

        self.outils = Outils(self)
        self.agenda = Agenda(self)
        self.vie = Vie(self)
        self.cerveau = Cerveau(self)
        self.cache_pc = False           # caché pendant un jeu ou une vidéo en plein écran
        self.frottements = 0            # caresses à la souris, sans cliquer
        self.fin_frottement = 0.0
        self.prochaine_danse = 0.0
        dire = self.bulle.dire

        def dire_et_parler(texte, *args, **kwargs):
            dire(texte, *args, **kwargs)
            if not texte.startswith("Zzz"):
                self.vie.parler(texte)
        self.bulle.dire = dire_et_parler
        self.demarrage_windows = tk.BooleanVar(value=systeme.demarrage_actif())
        self.construire_menu()
        root.iconphoto(True, self.image(("base", False, 0, 0, 1, self.couleur.get(), 0)))
        if version_vue and maj.version_tuple(version_vue) < maj.version_tuple(maj.VERSION):
            root.after(7000, lambda: self.annoncer(
                f"Mise à jour terminée ! Je suis maintenant en version {maj.VERSION}.", 6))
        if version_vue != maj.VERSION:
            self.sauver_reglages()
        if not self.reglage("accueil_fait"):
            root.after(1500, lambda: systeme.FenetreAccueil(self))
        else:
            try:
                systeme.actualiser_demarrage()
            except OSError:
                pass

        self.label.bind("<ButtonPress-1>", self.sur_appui)
        self.label.bind("<B1-Motion>", self.sur_mouvement)
        self.label.bind("<ButtonRelease-1>", self.sur_relache)
        self.label.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.label.bind("<Motion>", self.sur_survol)
        self.label.bind("<Double-Button-1>", lambda e: self.chatouille())

        self.dessiner(maintenant)
        self.placer()
        root.after(500, lambda: self.bulle.dire(
            "Salut, moi c'est Whalium !\nClique-moi, ou clic droit pour le menu.", 6))
        root.after(0, self.boucle)

    # ---------- menu et réglages
    def construire_menu(self):
        o = self.outils
        m = self.menu = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Discuter avec moi…", command=self.cerveau.ouvrir)
        m.add_separator()
        m.add_command(label="Mes tâches…", command=o.taches.ouvrir)
        m.add_command(label="Mon agenda…", command=self.agenda.ouvrir)
        m.add_command(label="Ma journée", command=lambda: self.annoncer(self.vie.bonjour(), 14, sauter=False))

        pomo = tk.Menu(m, tearoff=0, postcommand=lambda: self.remplir_pomodoro(pomo))
        m.add_cascade(label="Pomodoro", menu=pomo)
        m.add_command(label="Nouveau rappel…", command=o.rappels.ouvrir)

        notes = tk.Menu(m, tearoff=0)
        notes.add_command(label="Écrire une note…", command=o.notes.ouvrir)
        notes.add_command(label="Voir toutes mes notes", command=o.notes.ouvrir_fichier)
        m.add_cascade(label="Notes", menu=notes)

        favoris = tk.Menu(m, tearoff=0, postcommand=lambda: o.lanceur.remplir_menu(favoris))
        m.add_cascade(label="Ouvrir", menu=favoris)
        m.add_command(label="Chercher un fichier…",
                      command=lambda: Panneau.ramener("recherche") or FenetreRecherche(self))
        m.add_command(label="Ranger un dossier…", command=o.rangement.ouvrir)

        pc = tk.Menu(m, tearoff=0)
        pc.add_command(label="Infos du PC", command=lambda: self.annoncer(o.infos.resume(), 8, sauter=False))
        pc.add_command(label="Monter le son", command=vie_pc.volume_plus)
        pc.add_command(label="Baisser le son", command=vie_pc.volume_moins)
        pc.add_command(label="Couper / remettre le son", command=vie_pc.couper_son)
        pc.add_separator()
        pc.add_command(label="Capture d'écran", command=lambda: os.startfile("ms-screenclip:"))
        pc.add_command(label="Réglages Wi-Fi", command=lambda: os.startfile("ms-settings:network-wifi"))
        pc.add_command(label="Réglages Bluetooth", command=lambda: os.startfile("ms-settings:bluetooth"))
        pc.add_command(label="Vider la corbeille…", command=self.vider_corbeille)
        pc.add_separator()
        pc.add_command(label="Éteindre l'écran", command=lambda: self.root.after(500, vie_pc.ecran_veille))
        pc.add_command(label="Verrouiller le PC", command=vie_pc.verrouiller)
        m.add_cascade(label="Mon PC", menu=pc)
        m.add_separator()

        jeux = tk.Menu(m, tearoff=0)
        jeux.add_command(label="La pêche au krill (mini-jeu)…",
                         command=lambda: Panneau.ramener("jeu") or Jeu(self))
        jeux.add_separator()
        jeux.add_command(label="Souffle !", command=self.caresser)
        jeux.add_command(label="Inonde l'écran !", command=self.inonder)
        jeux.add_command(label="Coup de queue ! (fissures)", command=self.coup_de_queue)
        jeux.add_command(label="Dis quelque chose", command=self.bavarder)
        jeux.add_command(label="Fais dodo", command=self.dormir)
        m.add_cascade(label="Jouer", menu=jeux)

        couleurs = tk.Menu(m, tearoff=0)
        for cle, (nom, _) in COULEURS.items():
            couleurs.add_radiobutton(label=nom, value=cle, variable=self.couleur,
                                     command=self.changer_couleur)
        m.add_cascade(label="Couleur", menu=couleurs)
        m.add_command(label="Ma garde-robe…", command=lambda: Panneau.ramener("garderobe") or FenetreGardeRobe(self))
        m.add_command(label="Ma personnalité…",
                      command=lambda: Panneau.ramener("personnalite") or FenetrePersonnalite(self))

        reg = tk.Menu(m, tearoff=0, postcommand=lambda: self.demarrage_windows.set(systeme.demarrage_actif()))
        reg.add_checkbutton(label="Lancer au démarrage de Windows", variable=self.demarrage_windows,
                            command=self.basculer_demarrage)
        reg.add_command(label="Créer un raccourci sur le bureau", command=self.raccourci_bureau)
        if systeme.peut_installer():
            reg.add_command(label="Installer Whalium sur ce PC…",
                            command=lambda: Panneau.ramener("accueil") or systeme.FenetreAccueil(self))
        reg.add_command(label="Montrer le fichier Whalium.exe (pour le partager)" if systeme.FIGE
                        else "Montrer le fichier de Whalium", command=systeme.montrer_fichier)
        reg.add_separator()
        reg.add_checkbutton(label="Suivre la souris", variable=self.reglages["suivre_souris"])
        reg.add_checkbutton(label=f"Rappels de pause (toutes les {RAPPEL_MINUTES} min)",
                            variable=self.reglages["rappels_pause"])
        reg.add_checkbutton(label="Inonder l'écran à chaque pause pomodoro",
                            variable=self.reglages["inonder_pomodoro"])
        reg.add_checkbutton(label="Alertes batterie, mémoire et processeur",
                            variable=self.reglages["alertes_pc"])
        reg.add_separator()
        reg.add_command(label="Ouvrir le dossier de mes données",
                        command=lambda: os.startfile(dossier_donnees()))
        cerveau = tk.Menu(reg, tearoff=0, postcommand=lambda: self.remplir_cerveau(cerveau))
        reg.add_cascade(label="Mon cerveau (IA)", menu=cerveau)
        m.add_cascade(label="Réglages", menu=reg)

        apropos = tk.Menu(m, tearoff=0, postcommand=lambda: self.remplir_apropos(apropos))
        m.add_cascade(label="Mises à jour", menu=apropos)
        m.add_separator()
        m.add_command(label="Au revoir", command=self.quitter)

    def remplir_cerveau(self, menu):
        c = self.cerveau
        menu.delete(0, "end")
        if c.actif:
            taille = next((m["go"] for m in MODELES.values() if m["nom"] == c.modele), None)
            menu.add_command(label=f"Cerveau actif : {c.modele}", state="disabled")
            menu.add_command(label="Mettre mon cerveau en veille", command=c.desactiver)
            menu.add_command(label=f"Supprimer mon cerveau (libère {taille} Go)" if taille else
                             "Supprimer mon cerveau", command=lambda: c.desactiver(supprimer=True))
        else:
            menu.add_command(label="Activer mon cerveau…", command=c.ouvrir)
        menu.add_separator()
        menu.add_command(label=f"Mes souvenirs ({len(c.souvenirs)})…",
                         command=lambda: Panneau.ramener("souvenirs") or FenetreSouvenirs(self))

    def remplir_pomodoro(self, menu):
        p = self.outils.pomodoro
        menu.delete(0, "end")
        if p.etat in ("focus", "pause"):
            menu.add_command(label=f"En cours : {p.texte()}", state="disabled")
            menu.add_command(label="Arrêter le pomodoro", command=p.arreter)
        else:
            menu.add_command(label=f"Démarrer un focus ({p.FOCUS} min)", command=p.demarrer)
            if p.etat == "attente":
                menu.add_command(label="Arrêter pour aujourd'hui", command=p.arreter)
        menu.add_separator()
        menu.add_command(label="Choisir une tâche dans ma liste…", command=self.outils.taches.ouvrir)

    def remplir_apropos(self, menu):
        menu.delete(0, "end")
        menu.add_command(label=f"Whalium version {maj.VERSION}", state="disabled")
        if self.maj.dispo:
            menu.add_command(label=f"Installer la version {self.maj.dispo['version']}",
                             command=self.maj.installer)
        menu.add_command(label="Chercher une mise à jour", command=lambda: self.maj.verifier(manuel=True))
        if maj.site():
            menu.add_command(label="Ouvrir le site de Whalium", command=lambda: os.startfile(maj.site()))

    def reglage(self, cle):
        return self.reglages[cle].get()

    def marquer_accueil(self):
        self.reglages["accueil_fait"].set(True)

    def basculer_demarrage(self):
        actif = self.demarrage_windows.get()
        try:
            systeme.regler_demarrage(actif)
        except OSError as e:
            self.annoncer(f"Je n'ai pas pu changer le démarrage automatique : {e}", 6, sauter=False)
            return
        self.annoncer("Je me lancerai au démarrage de Windows !" if actif
                      else "D'accord, je ne me lancerai plus tout seul au démarrage.", 4, sauter=False)

    def raccourci_bureau(self):
        try:
            systeme.creer_raccourci(systeme.BUREAU)
            self.annoncer("Raccourci posé sur ton bureau !", 3)
        except Exception as e:
            self.annoncer(f"Je n'ai pas pu créer le raccourci : {e}", 6, sauter=False)

    def relancer(self, exe):
        """Redémarre Whalium depuis un autre exe (après l'installation)."""
        systeme.lacher_verrou()
        subprocess.Popen([str(exe)], cwd=str(exe.parent),
                         env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
        self.root.destroy()

    def sauver_reglages(self):
        valeurs = {k: v.get() for k, v in self.reglages.items()}
        valeurs["couleur"] = self.couleur.get()
        valeurs["version_vue"] = maj.VERSION
        self.store_reglages.ecrire(valeurs)

    def changer_couleur(self):
        couleur = self.couleur.get()
        self.sauver_reglages()
        self.cache.clear()
        self.image_actuelle = None
        self.root.iconphoto(True, self.image(("base", False, 0, 0, 1, couleur, 0)))
        phrases = {
            "bleu": "Retour au bleu océan. Classique !",
            "rose": "Me voilà toute rose ! Comme une baleine-bonbon.",
            "vert": "Vert algue ! Je me fonds dans le décor marin.",
            "rouge": "Rouge corail ! Attention, baleine de feu.",
            "jaune": "Jaune soleil ! Je rayonne sur ton bureau.",
            "violet": "Violet mystère... une baleine des abysses.",
            "dore": "Je brille de mille feux ! Une baleine en or, rien que ça.",
        }
        self.annoncer(phrases.get(couleur, "Nouvelle couleur !"), 4)

    # ---------- images
    def image(self, cle):
        img = self.cache.get(cle)
        if img is None:
            img = self.cache[cle] = construire(*cle)
        return img

    # ---------- parole et humeur
    def annoncer(self, texte, secondes=4, sauter=True, action=None):
        """Ce que les outils utilisent pour parler : bulle, souffle et petit saut."""
        self.bulle.dire(texte, secondes, action=action)
        self.souffler()
        if self.etat == "dodo":
            self.changer("repos", 1)
        if sauter:
            self.sauter()

    def feliciter(self):
        self.annoncer(random.choice(BRAVOS), 3)

    # ---------- états
    def changer(self, etat, duree):
        self.etat = etat
        self.fin_etat = time.monotonic() + duree

    def sauter(self, force=11):
        if self.etat in ("saut", "chute", "glisse"):
            return
        self.vy, self.vx = -force * U, 0.0
        self.changer("saut", 1e9)

    def souffler(self):
        t = time.monotonic()
        self.debut_souffle = t
        self.prochain_souffle = t + random.uniform(8, 20)

    def dormir(self):
        self.changer("dodo", random.uniform(20, 45))
        self.prochain_zzz = 0.0

    def bavarder(self):
        self.bulle.dire(random.choice(BAVARDAGES), 5)

    def caresser(self):
        if self.outils.pomodoro.etat == "attente":
            self.outils.pomodoro.demarrer()
            return
        self.caresses += 1
        self.vie.interaction("caresse", 3)
        if self.etat == "dodo":
            self.bulle.dire("Hein ? Je dormais pas, j'écoutais les vagues !", 3)
        elif self.caresses % 10 == 0:
            self.bulle.dire(f"{self.caresses} caresses ! Je suis la baleine la plus gâtée de l'océan.", 3)
        else:
            self.bulle.dire(random.choice(CARESSES), 3)
        self.souffler()
        self.sauter()

    def chatouille(self):
        self.vie.interaction("caresse", 4)
        self.bulle.dire(random.choice(["Hihihi ! Arrête, ça chatouille !", "Pas les nageoires, pas les nageoires !",
                                       "Glouhahaha !"]), 3)
        self.souffler()
        self.sauter(force=14)

    def sur_survol(self, e):
        """Passer la souris sur elle sans cliquer, plusieurs fois : une caresse douce."""
        t = time.monotonic()
        if self.appui or self.etat in ("saut", "chute", "glisse") or t < self.fin_frottement:
            return
        self.frottements += 1
        if self.frottements >= 60:
            self.frottements = 0
            self.fin_frottement = t + 20
            self.vie.interaction("caresse", 5)
            self.bulle.dire(random.choice(["Mmmh... des caresses. Je ronronne en ultrasons.",
                                           "Oh oui, juste là, derrière l'évent.", "Glou... trop bien."]), 3)
            self.changer("content", 2)

    def evenement(self, raison):
        """Appelé par les outils : tâche terminée, pomodoro fini..."""
        self.vie.interaction(raison, 6)

    def plein_ecran(self, plein):
        """Un jeu ou une vidéo en plein écran : je me cache, puis je reviens."""
        if plein == self.cache_pc:
            return
        self.cache_pc = plein
        if plein:
            self.bulle.cacher()
            self.bulle.visible = False
            for w in (self.root, self.bulle.win, self.badge.win):
                w.withdraw()
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            if self.badge.texte is not None:
                self.badge.win.deiconify()
            self.root.after(800, lambda: self.bulle.dire(random.choice(
                ["Je reviens ! C'était bien ?", "Coucou, de retour dans ma flaque.", "Fini, l'écran géant ?"]), 3))

    def vider_corbeille(self):
        if vie_pc.vider_corbeille():
            self.annoncer("Corbeille vidée ! Plus léger qu'une plume de mouette.", 4, sauter=False)

    def inonde(self):
        return self.inondation is not None and not self.inondation.fini

    def inonder(self, silencieux=False):
        if self.inonde():
            if not silencieux:
                self.bulle.dire("C'est déjà la mer, ici !", 2.5)
            return
        self.inondation = Inondation(self.root)
        self.remonter()
        if self.etat == "dodo":
            self.changer("repos", 1)
        if not silencieux:
            self.bulle.dire("Glou glou... Tout le monde à l'eau !", 4)
        self.souffler()

    def coup_de_queue(self):
        if self.inonde():
            self.bulle.dire("Dans l'eau, ça fait juste des vagues !", 3)
            self.sauter()
            return
        if self.etat in ("saut", "chute", "glisse"):
            return
        self.bulle.dire("Attention... COUP DE QUEUE !", 2)
        self.fracasse = True
        self.sauter(force=17)

    def fissurer(self):
        self.fissures = [f for f in self.fissures if not f.fini]
        while len(self.fissures) >= 3:
            self.fissures.pop(0).fermer()
        self.fissures.append(Fissures(self.root, self.x + W / 2, self.y + H * 0.78))
        self.nb_fissures += 1
        self.remonter()
        self.bulle.dire(random.choice(["BOUM !", "Oups... j'ai cassé ton écran.",
                                       "Une baleine, ça pèse lourd !"]), 3)

    def remonter(self):
        """Garde la baleine, sa bulle et son badge au-dessus des calques d'effets."""
        self.root.lift()
        if self.bulle.visible:
            self.bulle.win.lift()
        if self.badge.texte is not None:
            self.badge.win.lift()

    def decider(self):
        mode = self.vie.mode
        choix = ["marche"] * 8 + ["repos"] * 6 + ["dodo"] + ["bavarde"] * (3 if mode == "bavard" else 1)
        if mode in ("discret", "concentre"):
            choix = ["marche"] * 3 + ["repos"] * 10 + ["dodo"] * 2
        if self.reglage("suivre_souris") and mode != "concentre":
            choix += ["suit"] * 3
        c = random.choice(choix)
        if c == "marche":
            gauche, _, droite, _ = self.zone
            self.cible = random.uniform(gauche, droite - W)
            self.sens = 1 if self.cible > self.x else -1
            self.changer("marche", 25)
        elif c == "suit":
            self.changer("suit", 8)
        elif c == "dodo" and not self.inonde() and self.outils.pomodoro.etat != "focus":
            self.dormir()
        else:
            if (c == "bavarde" and self.vie.bavardage_permis() and random.random() < self.vie.proba_bavardage()
                    and self.outils.pomodoro.etat != "focus"):
                self.bavarder()
            self.changer("repos", random.uniform(2, 5))

    def quitter(self):
        self.bulle.dire("Je retourne à l'océan. À plus !", 2)
        self.root.after(1100, self.vie.ecoute.fermer)
        self.root.after(1200, self.root.destroy)

    # ---------- souris
    def sur_appui(self, e):
        self.appui = (e.x_root, e.y_root, e.x_root - self.x, e.y_root - self.y)
        self.glisse = False

    def sur_mouvement(self, e):
        if not self.appui:
            return
        x0, y0, ox, oy = self.appui
        if not self.glisse and abs(e.x_root - x0) + abs(e.y_root - y0) > 5 * U:
            self.glisse = True
            self.vx = self.vy = 0.0
            self.changer("glisse", 1e9)
            if random.random() < 0.4:
                self.bulle.dire("Hé ! Repose-moi dans l'eau !", 2)
        if self.glisse:
            self.x, self.y = e.x_root - ox, e.y_root - oy
            self.placer()

    def sur_relache(self, e):
        if self.glisse:
            self.glisse = False
            self.vy = 0.0
            self.changer("chute", 1e9)
        elif self.appui:
            self.caresser()
        self.appui = None

    # ---------- boucle
    def boucle(self):
        try:
            self.etape()
        finally:
            self.root.after(int(1000 / IMAGES_PAR_SECONDE), self.boucle)

    def sol(self, t):
        """Hauteur où se pose la baleine : la barre des tâches, ou la surface de l'eau."""
        base = self.zone[3] - H
        if self.inonde():
            return min(base, self.inondation.surface(self.x + W / 2, t) - H * 0.72)
        return base

    def etape(self):
        t = time.monotonic()
        if t > self.prochaine_zone:
            self.zone = zone_de_travail(self.root)
            self.prochaine_zone = t + 5
        if self.inondation is not None:
            self.dernier_bain = t
            self.inondation.etape(t)
            if self.inondation.fini:
                self.inondation = None
                if self.etat not in ("glisse", "saut", "chute") and self.outils.pomodoro.etat != "pause":
                    self.bulle.dire("Bon... j'ai tout bu.", 3)
        for f in self.fissures:
            f.etape(t)
        self.fissures = [f for f in self.fissures if not f.fini]
        self.outils.etape(t)
        self.maj.etape(t)
        self.cerveau.etape(t)
        self.agenda.etape(t)
        self.vie.etape(t)
        if systeme.signal_recu():
            self.annoncer("Je suis là ! Une seule baleine suffit, non ?", 4)

        gauche, _, droite, _ = self.zone
        sol = self.sol(t)
        v = VITESSE * U
        e = self.etat

        if e in ("saut", "chute"):
            self.vy += 0.9 * U
            self.x += self.vx
            self.y += self.vy
            if self.y >= sol:
                vitesse = self.vy
                self.y, self.vy, self.vx = sol, 0.0, 0.0
                dans_eau = self.inonde() and sol < self.zone[3] - H - 1
                if dans_eau:
                    if vitesse > 8 * U:
                        self.bulle.dire(random.choice(["Plouf !", "SPLASH !"]), 1.5)
                elif self.fracasse or (vitesse > 20 * U and not self.arrivee
                                       and t - self.dernier_bain > 3):
                    self.fissurer()
                self.fracasse = self.arrivee = False
                self.changer("content" if e == "saut" else "repos", 1.2)
        elif e == "marche":
            self.y = sol
            self.x += v * self.sens
            arrive = (self.x >= self.cible) if self.sens > 0 else (self.x <= self.cible)
            if arrive or t > self.fin_etat:
                self.changer("repos", random.uniform(2, 5))
        elif e == "suit":
            self.y = sol
            mx, _ = self.root.winfo_pointerxy()
            ecart = (mx - W / 2) - self.x
            if abs(ecart) <= v * 2:
                self.changer("content", 1.5)
                if random.random() < 0.5:
                    self.bulle.dire(random.choice(["Coucou !", "Te voilà !", "Bloup !"]), 2.5)
            else:
                self.sens = 1 if ecart > 0 else -1
                self.x += v * 1.6 * self.sens
                if t > self.fin_etat:
                    self.changer("repos", 2)
        elif e in ("repos", "content", "dodo"):
            self.y = sol
            # de la musique : petits sauts en rythme
            if (e == "repos" and self.vie.musique and self.vie.mode != "concentre"
                    and t > self.prochaine_danse and not self.inonde()):
                self.prochaine_danse = t + random.uniform(0.6, 1.1)
                if random.random() < 0.5:
                    self.sens = -self.sens
                self.sauter(force=5)
                self.arrivee = True
            if e == "dodo" and t > self.prochain_zzz:
                self.bulle.dire("Zzz... bloup...", 2.5)
                self.prochain_zzz = t + 3
            if t > self.fin_etat:
                if e == "dodo":
                    self.bulle.dire("*bâille*", 2)
                self.decider()

        if self.etat != "glisse":
            self.x = min(max(self.x, gauche), droite - W)

        # le rappel de pause général se tait pendant un pomodoro
        if not self.reglage("rappels_pause") or self.outils.pomodoro.etat is not None:
            self.prochain_rappel = t + RAPPEL_MINUTES * 60
        elif t > self.prochain_rappel and self.etat != "glisse":
            self.prochain_rappel = t + RAPPEL_MINUTES * 60
            self.annoncer(random.choice(RAPPELS_PAUSE), 10)

        self.dessiner(t)
        self.placer()

    def dessiner(self, t):
        e = self.etat
        queue = False
        if e in ("glisse", "chute"):
            expr = "surpris"
        elif e in ("saut", "content"):
            expr = "content"
        elif e == "dodo":
            expr = "cligne"
        elif e in ("marche", "suit"):
            expr = "base"
            queue = int(t * 5) % 2 == 1
        else:
            if t > self.prochain_clignement:
                self.fin_clignement = t + 0.15
                self.prochain_clignement = t + random.uniform(2, 6)
            expr = "cligne" if t < self.fin_clignement else "base"
            if self.cerveau.reponse:
                expr = "pense"
            elif expr == "base":
                expr = self.vie.expression_repos() or ("content" if self.vie.musique else "base")
            if t > self.prochain_souffle:
                self.souffler()
        s = t - self.debut_souffle
        souffle = 1 if s < 0.12 else 2 if s < 0.9 else 1 if s < 1.1 else 0
        couleur = self.couleur.get()
        etincelle = int(t * 3) % 4 if couleur == "dore" else 0
        cle = (expr, queue, souffle, int(t * 4) % 4, self.sens, couleur, etincelle,
               self.vie.tenue(), self.vie.decor())
        if cle != self.image_actuelle:
            self.label.config(image=self.image(cle))
            self.image_actuelle = cle

    def placer(self):
        pos = (int(self.x), int(self.y))
        if pos != self.pos_actuelle:
            self.root.geometry(f"{W}x{H}+{pos[0]}+{pos[1]}")
            self.pos_actuelle = pos
        self.bulle.suivre(self.x + W / 2, self.y, self.zone)
        self.badge.montrer(self.outils.pomodoro.texte(), self.x, self.y, self.zone)


def main():
    if not systeme.prendre_verrou():
        systeme.appeler_baleine()      # la baleine déjà là saute et dit coucou
        return
    systeme.ecouter_signal()
    Whalium().root.mainloop()


if __name__ == "__main__":
    main()
