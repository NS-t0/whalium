# -*- coding: utf-8 -*-
"""
Les fenêtres en plus : agenda, recherche de fichiers, mini-jeu du krill,
garde-robe (accessoires et décor), personnalité et souvenirs.
"""

import math
import os
import random
import re
import subprocess
import threading
import time
import tkinter as tk
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk

from whalium_coeur import (ABYSSE, ACCESSOIRES, BRUME, COURANT, DECORS, ECUME, FOSSE, LUMIERE, OR, U,
                           construire)
from whalium_outils import JOURS, Panneau, Stockage, bip, boutons, lire_echeance
from whalium_vie import CARACTERES, MODES, seuil

# ================================================================== agenda


def lire_heure(bas):
    m = re.search(r"(?:\bà|\bvers|\bdès|\bde)?\s*\b(\d{1,2})\s*(?:h|:)\s*(\d{2})?\b", bas)
    if m and int(m[1]) < 24 and int(m[2] or 0) < 60:
        return f"{int(m[1]):02d}:{int(m[2] or 0):02d}"
    if re.search(r"\bmidi\b", bas):
        return "12:00"
    return None


def titre_propre(texte):
    """« Réunion demain à 9h » -> « Réunion » : le jour et l'heure sont déjà affichés à côté."""
    t = re.sub(r"(?i)\s*(?:\b(?:à|a|vers|dès|le)\s+)?\b\d{1,2}\s*(?:h|:)\s*(?:\d{2})?\b", " ", texte)
    t = re.sub(r"(?i)\s*(?:\ble\s+)?\b\d{1,2}[/.]\d{1,2}(?:[/.]\d{2,4})?\b", " ", t)
    t = re.sub(r"(?i)\s*\b(?:aujourd['’]hui|apr[èe]s-demain|demain|ce soir|ce matin|cet apr[èe]s-midi|"
               r"(?:ce\s+)?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?:\s+prochain)?)\b", " ", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,;-")
    return t or texte.strip()


class Agenda:
    AVANCE = 30         # minutes : je préviens avant chaque rendez-vous

    def __init__(self, app):
        self.app = app
        self.store = Stockage("agenda.json", [])
        self.liste = self.store.lire()
        self.prochain_test = 0.0
        self.nettoyer()

    def sauver(self):
        self.liste.sort(key=lambda e: (e["date"], e.get("heure") or "00:00"))
        self.store.ecrire(self.liste)

    def nettoyer(self):
        limite = (date.today() - timedelta(days=30)).isoformat()
        avant = len(self.liste)
        self.liste = [e for e in self.liste if e["date"] >= limite]
        if len(self.liste) != avant:
            self.sauver()

    def ajouter(self, texte, auj=None):
        auj = auj or date.today()
        bas = texte.lower()
        jour = lire_echeance(bas, auj) or auj
        heure = lire_heure(bas)
        e = {"id": uuid.uuid4().hex, "titre": titre_propre(texte), "date": jour.isoformat(), "heure": heure,
             "prevenu": False, "annonce": False}
        self.liste.append(e)
        self.sauver()
        return e

    def supprimer(self, ident):
        self.liste = [e for e in self.liste if e["id"] != ident]
        self.sauver()

    def du_jour(self, jour):
        return [e for e in self.liste if e["date"] == jour.isoformat()]

    def prochains(self, jours):
        debut, fin = date.today().isoformat(), (date.today() + timedelta(days=jours)).isoformat()
        return [e for e in self.liste if debut <= e["date"] <= fin]

    def libelle(self, e, avec_jour=False):
        d = date.fromisoformat(e["date"])
        jour = ""
        if avec_jour:
            jour = ("aujourd'hui" if d == date.today() else "demain" if d == date.today() + timedelta(days=1)
                    else f"{JOURS[d.weekday()]} {d:%d/%m}") + " "
        return f"{jour}{'à ' + e['heure'] + ' ' if e.get('heure') else ''}{e['titre']}".strip()

    def moment(self, e):
        if not e.get("heure"):
            return None
        return datetime.fromisoformat(f"{e['date']}T{e['heure']}")

    def etape(self, t):
        if t < self.prochain_test:
            return
        self.prochain_test = t + 15
        maintenant = datetime.now()
        change = False
        for e in self.liste:
            m = self.moment(e)
            if m is None:
                continue
            if not e.get("prevenu") and m - timedelta(minutes=self.AVANCE) <= maintenant < m:
                e["prevenu"] = change = True
                minutes = max(1, int((m - maintenant).total_seconds() // 60))
                bip()
                self.app.annoncer(f"Dans {minutes} min : {e['titre']}", 20)
            elif not e.get("annonce") and m <= maintenant < m + timedelta(minutes=10):
                e["annonce"] = e["prevenu"] = change = True
                bip()
                self.app.annoncer(f"C'est l'heure : {e['titre']} !", 20)
            elif m + timedelta(minutes=10) <= maintenant and not e.get("annonce"):
                e["annonce"] = e["prevenu"] = change = True
        if change:
            self.sauver()

    def ouvrir(self):
        if not Panneau.ramener("agenda"):
            FenetreAgenda(self.app, self)


class FenetreAgenda(Panneau):
    def __init__(self, app, agenda):
        super().__init__(app, "agenda", "Agenda", 560, 500)
        self.agenda = agenda
        c = self.cadre
        ttk.Label(c, text="Mon agenda", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text="Écris un rendez-vous avec son jour et son heure, comme tu le dirais.",
                  style="Aide.TLabel").pack(anchor="w", pady=(4, 2))
        ttk.Label(c, text="Exemples : « Dentiste jeudi à 14h30 », « Anniversaire de Léa 12/03 », "
                          "« Réunion demain 9h »", style="Aide.TLabel", wraplength=int(520 * U),
                  justify="left").pack(anchor="w", pady=(0, 6))
        self.saisie = ttk.Entry(c)
        self.saisie.pack(fill="x")
        self.saisie.focus_set()
        self.saisie.bind("<Return>", lambda e: self.ajouter())
        r, _ = boutons(c, ("Ajouter à l'agenda", self.ajouter, "Accent.TButton"))
        r.pack(anchor="w", pady=(8, 12))
        ttk.Label(c, text="À venir", style="Gras.TLabel").pack(anchor="w")
        self.arbre = a = ttk.Treeview(c, columns=("quand", "quoi"), show="headings", height=8)
        a.heading("quand", text="Quand", anchor="w")
        a.heading("quoi", text="Quoi", anchor="w")
        a.column("quand", width=int(150 * U), stretch=False)
        a.column("quoi", width=int(330 * U))
        a.pack(fill="both", expand=True, pady=(4, 6))
        r2, _ = boutons(c, ("Supprimer", self.supprimer))
        r2.pack(anchor="w")
        ttk.Label(c, text=f"Je te préviens {Agenda.AVANCE} min avant, puis à l'heure pile.",
                  style="Aide.TLabel").pack(anchor="w", pady=(8, 0))
        self.rafraichir()

    def rafraichir(self, choisi=None):
        a = self.arbre
        a.delete(*a.get_children())
        auj = date.today().isoformat()
        for e in self.agenda.liste:
            if e["date"] < auj:
                continue
            d = date.fromisoformat(e["date"])
            jour = ("aujourd'hui" if d == date.today() else "demain" if d == date.today() + timedelta(days=1)
                    else f"{JOURS[d.weekday()][:3]}. {d:%d/%m}")
            a.insert("", "end", iid=e["id"], values=(f"{jour} {e.get('heure') or ''}".strip(), e["titre"]))
        if choisi and a.exists(choisi):
            a.selection_set(choisi)
            a.see(choisi)

    def ajouter(self):
        texte = self.saisie.get().strip()
        if not texte:
            return
        e = self.agenda.ajouter(texte)
        self.saisie.delete(0, "end")
        self.rafraichir(e["id"])
        self.app.annoncer(f"Noté dans l'agenda : {self.agenda.libelle(e, True)}.", 5, sauter=False)

    def supprimer(self):
        sel = self.arbre.selection()
        if sel:
            self.agenda.supprimer(sel[0])
            self.rafraichir()


# ================================================================== recherche de fichiers

def dossiers_perso():
    maison = Path.home()
    vus, res = set(), []
    for nom in ("Desktop", "Bureau", "Documents", "Downloads", "Téléchargements", "Pictures", "Images",
                "Music", "Musique", "Videos", "Vidéos"):
        for base in (maison, maison / "OneDrive"):
            p = base / nom
            try:
                if p.is_dir() and p.resolve() not in vus:
                    vus.add(p.resolve())
                    res.append(p)
            except OSError:
                pass
    return res


def chercher(mots, arret, trouve, maximum=200):
    """Cherche dans les dossiers perso les fichiers dont le nom contient tous les mots."""
    mots = [m for m in mots.lower().split() if m]
    n = 0
    for racine in dossiers_perso():
        pile = [racine]
        while pile:
            if arret.is_set() or n >= maximum:
                return
            dossier = pile.pop()
            try:
                with os.scandir(dossier) as it:
                    for f in it:
                        nom = f.name
                        if nom.startswith(".") or nom in ("node_modules", "AppData", "$RECYCLE.BIN"):
                            continue
                        try:
                            if f.is_dir(follow_symlinks=False):
                                pile.append(f.path)
                                continue
                        except OSError:
                            continue
                        bas = nom.lower()
                        if all(m in bas for m in mots):
                            n += 1
                            trouve(f.path)
                            if n >= maximum:
                                return
            except OSError:
                continue


class FenetreRecherche(Panneau):
    def __init__(self, app):
        super().__init__(app, "recherche", "Chercher un fichier", 640, 480)
        c = self.cadre
        ttk.Label(c, text="Chercher un fichier", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text="Je cherche par nom dans ton Bureau, tes Documents, Téléchargements, Images, "
                          "Musique et Vidéos.", style="Aide.TLabel", wraplength=int(600 * U),
                  justify="left").pack(anchor="w", pady=(4, 6))
        ligne = ttk.Frame(c)
        ligne.pack(fill="x")
        self.saisie = ttk.Entry(ligne)
        self.saisie.pack(side="left", fill="x", expand=True)
        self.saisie.bind("<Return>", lambda e: self.lancer())
        ttk.Button(ligne, text="Chercher", style="Accent.TButton", command=self.lancer).pack(
            side="left", padx=(6, 0))
        self.saisie.focus_set()
        self.etat = ttk.Label(c, text="", style="Aide.TLabel")
        self.etat.pack(anchor="w", pady=(8, 2))
        self.arbre = a = ttk.Treeview(c, columns=("nom", "dossier"), show="headings", height=10)
        a.heading("nom", text="Fichier", anchor="w")
        a.heading("dossier", text="Dossier", anchor="w")
        a.column("nom", width=int(220 * U), stretch=False)
        a.column("dossier", width=int(360 * U))
        a.pack(fill="both", expand=True, pady=(2, 6))
        a.bind("<Double-1>", lambda e: self.ouvrir())
        r, _ = boutons(c, ("Ouvrir", self.ouvrir, "Accent.TButton"), ("Montrer dans le dossier", self.montrer))
        r.pack(anchor="w")
        self.arret = threading.Event()
        self.trouves = []
        self.chemins = {}
        self.en_cours = False

    def lancer(self):
        mots = self.saisie.get().strip()
        if not mots:
            return
        self.arret.set()
        self.arret = arret = threading.Event()
        self.trouves = []
        self.chemins = {}
        self.arbre.delete(*self.arbre.get_children())
        self.etat.config(text="Je cherche...")
        self.en_cours = True
        debut = time.monotonic()

        def travail():
            chercher(mots, arret, self.trouves.append)
            if not arret.is_set():
                self.trouves.append(None)        # fin
        threading.Thread(target=travail, daemon=True).start()
        self.suivre(arret, debut)

    def suivre(self, arret, debut, deja=0):
        if arret.is_set() or not self.win.winfo_exists():
            return
        fini = False
        for chemin in self.trouves[deja:]:
            if chemin is None:
                fini = True
                continue
            p = Path(chemin)
            iid = self.arbre.insert("", "end", values=(p.name, str(p.parent)))
            self.chemins[iid] = chemin
        deja = len(self.trouves)
        n = len(self.chemins)
        if fini:
            self.en_cours = False
            self.etat.config(text=(f"{n} fichier{'s' if n > 1 else ''} trouvé{'s' if n > 1 else ''} "
                                   f"en {time.monotonic() - debut:.1f} s." if n else
                                   "Rien trouvé. Essaie avec un autre mot du nom."))
            return
        self.etat.config(text=f"Je cherche... {n} trouvé{'s' if n > 1 else ''}")
        self.win.after(150, lambda: self.suivre(arret, debut, deja))

    def choisi(self):
        sel = self.arbre.selection()
        return self.chemins.get(sel[0]) if sel else None

    def ouvrir(self):
        chemin = self.choisi()
        if chemin:
            try:
                os.startfile(chemin)
            except OSError as e:
                messagebox.showinfo("Whalium", f"Je n'arrive pas à l'ouvrir : {e}", parent=self.win)

    def montrer(self):
        chemin = self.choisi()
        if chemin:
            subprocess.Popen(["explorer", "/select,", chemin])

    def fermer(self):
        self.arret.set()
        super().fermer()


# ================================================================== mini-jeu : la pêche au krill

class Jeu(Panneau):
    """La baleine nage en bas ; attrape le krill et les étoiles, évite les déchets."""
    DUREE = 45

    def __init__(self, app):
        super().__init__(app, "jeu", "La pêche au krill", 560, 520)
        self.vie = app.vie
        c = self.cadre
        haut = ttk.Frame(c)
        haut.pack(fill="x")
        ttk.Label(haut, text="La pêche au krill", style="Titre.TLabel").pack(side="left")
        self.score_txt = ttk.Label(haut, text="", style="Gras.TLabel")
        self.score_txt.pack(side="right")
        self.lw, self.lh = int(520 * U), int(360 * U)
        self.can = tk.Canvas(c, width=self.lw, height=self.lh, bg="#0A2540", highlightthickness=1,
                             highlightbackground=COURANT)
        self.can.pack(pady=(8, 6))
        self.aide = ttk.Label(c, text="Flèches ← → (ou la souris) pour nager. Krill : +1, étoile : +5, "
                                      "déchet : -3.", style="Aide.TLabel")
        self.aide.pack(anchor="w")
        r, (self.bouton,) = boutons(c, ("Jouer", self.demarrer, "Accent.TButton"))
        r.pack(anchor="w", pady=(6, 0))
        self.image = construire("content", False, 0, 0, 1, app.couleur.get(), 0, (), ())
        self.image = self.image.subsample(2)
        self.iw, self.ih = self.image.width(), self.image.height()
        self.bx = self.lw / 2
        self.gauche = self.droite = False
        self.objets = []
        self.en_cours = False
        self.win.bind("<KeyPress-Left>", lambda e: setattr(self, "gauche", True))
        self.win.bind("<KeyRelease-Left>", lambda e: setattr(self, "gauche", False))
        self.win.bind("<KeyPress-Right>", lambda e: setattr(self, "droite", True))
        self.win.bind("<KeyRelease-Right>", lambda e: setattr(self, "droite", False))
        self.can.bind("<Motion>", self.souris)
        self.win.bind("<space>", lambda e: None if self.en_cours else self.demarrer())
        self.dessiner_fond()
        self.baleine = self.can.create_image(self.bx, self.lh - self.ih / 2 - 4, image=self.image)
        meilleur = self.vie.d.get("meilleur_jeu", 0)
        self.titre = self.can.create_text(self.lw / 2, self.lh / 2 - 30, fill=ECUME,
                                          font=("Segoe UI Semibold", 16), text="Prête à pêcher ?")
        self.sous = self.can.create_text(self.lw / 2, self.lh / 2 + 4, fill=BRUME, font=("Segoe UI", 10),
                                         text=f"Meilleur score : {meilleur}" if meilleur else
                                         "Appuie sur Jouer (ou Espace)")
        self.maj_score()
        self.win.focus_force()

    def dessiner_fond(self):
        for i in range(14):
            x, y = random.uniform(0, self.lw), random.uniform(0, self.lh)
            r = random.uniform(1, 3)
            self.can.create_oval(x - r, y - r, x + r, y + r, outline="#1F5378")
        self.can.create_rectangle(0, self.lh - 10, self.lw, self.lh, fill="#123A5C", width=0)

    def souris(self, e):
        if self.en_cours:
            self.bx = min(max(e.x, self.iw / 2), self.lw - self.iw / 2)

    def maj_score(self, score=0, reste=None):
        self.score_txt.config(text=f"Score : {score}" + (f"   ·   {reste} s" if reste is not None else ""))

    def demarrer(self):
        self.can.itemconfigure(self.titre, text="")
        self.can.itemconfigure(self.sous, text="")
        for o in self.objets:
            self.can.delete(o["id"])
        self.objets = []
        self.score = 0
        self.fin = time.monotonic() + self.DUREE
        self.prochain = 0.0
        self.en_cours = True
        self.bouton.state(["disabled"])
        self.win.focus_force()
        self.boucle()

    def creer(self):
        r = random.random()
        x = random.uniform(16, self.lw - 16)
        if r < 0.12:
            sorte, pts, coul, forme = "etoile", 5, OR, "etoile"
        elif r < 0.32:
            sorte, pts, coul, forme = "dechet", -3, "#8B98A5", "dechet"
        else:
            sorte, pts, coul, forme = "krill", 1, "#FF8FA3", "krill"
        if forme == "etoile":
            pts_xy = []
            for i in range(10):
                a = -1.5708 + i * 0.6283
                rr = 10 if i % 2 == 0 else 4.5
                pts_xy += [x + rr * math.cos(a), -12 + rr * math.sin(a)]
            ident = self.can.create_polygon(pts_xy, fill=coul, outline="")
        elif forme == "dechet":
            ident = self.can.create_rectangle(x - 7, -20, x + 7, -4, fill=coul, outline="#5C6975", width=2)
        else:
            ident = self.can.create_oval(x - 6, -16, x + 6, -8, fill=coul, outline="")
        vitesse = random.uniform(2.2, 3.6) * U * (1 + 0.6 * (1 - max(0, self.fin - time.monotonic()) / self.DUREE))
        self.objets.append({"id": ident, "pts": pts, "v": vitesse, "sorte": sorte})

    def boucle(self):
        if not self.en_cours or not self.win.winfo_exists():
            return
        t = time.monotonic()
        reste = self.fin - t
        if reste <= 0:
            self.terminer()
            return
        v = 7 * U
        if self.gauche:
            self.bx -= v
        if self.droite:
            self.bx += v
        self.bx = min(max(self.bx, self.iw / 2), self.lw - self.iw / 2)
        by = self.lh - self.ih / 2 - 4
        self.can.coords(self.baleine, self.bx, by)
        if t > self.prochain:
            self.creer()
            self.prochain = t + random.uniform(0.35, 0.7)
        for o in list(self.objets):
            self.can.move(o["id"], 0, o["v"])
            x0, y0, x1, y1 = self.can.bbox(o["id"])
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            if cy > by - self.ih * 0.35 and abs(cx - self.bx) < self.iw * 0.42 and cy < self.lh:
                self.score = max(0, self.score + o["pts"])
                self.eclat(cx, cy, o)
                self.can.delete(o["id"])
                self.objets.remove(o)
            elif y0 > self.lh:
                self.can.delete(o["id"])
                self.objets.remove(o)
        self.maj_score(self.score, int(reste) + 1)
        self.win.after(16, self.boucle)

    def eclat(self, x, y, o):
        texte = f"+{o['pts']}" if o["pts"] > 0 else str(o["pts"])
        coul = OR if o["sorte"] == "etoile" else LUMIERE if o["pts"] > 0 else "#FF7B7B"
        i = self.can.create_text(x, y - 10, text=texte, fill=coul, font=("Segoe UI Semibold", 11))
        self.win.after(450, lambda: self.can.delete(i) if self.win.winfo_exists() else None)

    def terminer(self):
        self.en_cours = False
        for o in self.objets:
            self.can.delete(o["id"])
        self.objets = []
        meilleur = self.vie.d.get("meilleur_jeu", 0)
        record = self.score > meilleur
        if record:
            self.vie.d["meilleur_jeu"] = self.score
        xp = min(30, self.score // 2)
        self.vie.gagner("jeu", xp)
        self.vie.interaction(humeur=8)
        self.can.itemconfigure(self.titre, text=f"{self.score} point{'s' if self.score > 1 else ''} !")
        self.can.itemconfigure(self.sous, text=("Nouveau record ! " if record else f"Record : {meilleur}. ")
                               + (f"+{xp} d'expérience." if xp else ""))
        self.maj_score(self.score)
        self.bouton.state(["!disabled"])
        self.bouton.config(text="Rejouer")
        if record and self.score >= 10:
            self.app.annoncer(f"Record battu : {self.score} ! Je suis repue.", 4)

    def fermer(self):
        self.en_cours = False
        super().fermer()


# ================================================================== garde-robe

class FenetreGardeRobe(Panneau):
    def __init__(self, app):
        super().__init__(app, "garderobe", "Ma garde-robe", 560, 560)
        self.vie = vie = app.vie
        c = self.cadre
        n, xp, total = vie.progression()
        ttk.Label(c, text="Ma garde-robe", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text=f"Niveau {n}  ·  {xp} / {total} points vers le niveau {n + 1}",
                  style="Gras.TLabel").pack(anchor="w", pady=(4, 2))
        barre = ttk.Progressbar(c, style="Cerveau.Horizontal.TProgressbar", maximum=total, value=xp)
        barre.pack(fill="x", pady=(2, 4))
        ttk.Label(c, text="Je gagne de l'expérience quand tu termines une tâche (+10) ou un pomodoro (+15), "
                          "quand on joue ensemble, quand on discute et quand tu me caresses.",
                  style="Aide.TLabel", wraplength=int(520 * U), justify="left").pack(anchor="w", pady=(0, 8))

        self.apercu = tk.Label(c, bg=ABYSSE, bd=0)
        self.apercu.pack(pady=(0, 8))
        cols = ttk.Frame(c)
        cols.pack(fill="both", expand=True)
        g = ttk.Frame(cols)
        g.pack(side="left", fill="both", expand=True)
        d = ttk.Frame(cols)
        d.pack(side="left", fill="both", expand=True)
        ttk.Label(g, text="Accessoires", style="Gras.TLabel").pack(anchor="w")
        self.vars = {}
        for cle, a in sorted(ACCESSOIRES.items(), key=lambda x: x[1]["niveau"]):
            v = tk.BooleanVar(value=cle in vie.d["tenue"])
            self.vars[cle] = v
            ok = n >= a["niveau"]
            ttk.Checkbutton(g, text=a["nom"] if ok else f"{a['nom']} (niveau {a['niveau']})", variable=v,
                            state="normal" if ok else "disabled",
                            command=lambda k=cle: self.accessoire(k)).pack(anchor="w", pady=1)
        ttk.Label(d, text="Décor de ma flaque", style="Gras.TLabel").pack(anchor="w")
        for cle, dd in sorted(DECORS.items(), key=lambda x: x[1]["niveau"]):
            v = tk.BooleanVar(value=cle in vie.d["decor"])
            self.vars["d_" + cle] = v
            ok = n >= dd["niveau"]
            ttk.Checkbutton(d, text=dd["nom"] if ok else f"{dd['nom']} (niveau {dd['niveau']})", variable=v,
                            state="normal" if ok else "disabled",
                            command=lambda k=cle: self.decor(k)).pack(anchor="w", pady=1)
        self.rafraichir()

    def rafraichir(self):
        for cle in ACCESSOIRES:
            self.vars[cle].set(cle in self.vie.d["tenue"])
        for cle in DECORS:
            self.vars["d_" + cle].set(cle in self.vie.d["decor"])
        self.img = construire("content", False, 0, 1, 1, self.app.couleur.get(), 0,
                              self.vie.tenue(), self.vie.decor())
        self.apercu.config(image=self.img)
        self.app.image_actuelle = None
        self.app.cache.clear()

    def accessoire(self, cle):
        if self.vars[cle].get():
            self.vie.porter(cle)
            self.app.annoncer(random.choice(["Ça me va bien, non ?", "Trop la classe !", "Je me sens élégante."]),
                              3)
        else:
            self.vie.enlever(ACCESSOIRES[cle]["place"])
        self.rafraichir()

    def decor(self, cle):
        self.vie.basculer_decor(cle)
        self.rafraichir()


# ================================================================== personnalité

class FenetrePersonnalite(Panneau):
    def __init__(self, app):
        super().__init__(app, "personnalite", "Ma personnalité", 560, 620)
        self.vie = vie = app.vie
        c = self.cadre
        ttk.Label(c, text="Ma personnalité", style="Titre.TLabel").pack(anchor="w")

        ttk.Label(c, text="Mode", style="Gras.TLabel").pack(anchor="w", pady=(10, 2))
        self.mode = tk.StringVar(value=vie.mode)
        for cle, nom in MODES.items():
            ttk.Radiobutton(c, text=nom, value=cle, variable=self.mode, command=self.sauver).pack(anchor="w")

        ttk.Label(c, text="Caractère (pour mes réponses quand j'ai un cerveau)", style="Gras.TLabel").pack(
            anchor="w", pady=(12, 2))
        self.caractere = tk.StringVar(value=vie.d.get("caractere", "espiegle"))
        for cle, (nom, _) in CARACTERES.items():
            ttk.Radiobutton(c, text=nom, value=cle, variable=self.caractere, command=self.sauver).pack(anchor="w")

        ttk.Label(c, text="Voix et réactions", style="Gras.TLabel").pack(anchor="w", pady=(12, 2))
        self.voix = tk.BooleanVar(value=vie.d.get("voix", False))
        ttk.Checkbutton(c, text="Parler à voix haute (voix française de Windows)", variable=self.voix,
                        command=self.sauver).pack(anchor="w")
        self.reactions = tk.BooleanVar(value=vie.d.get("reactions_pc", True))
        ttk.Checkbutton(c, text="Réagir à la musique, aux jeux en plein écran et aux applis ouvertes",
                        variable=self.reactions, command=self.sauver).pack(anchor="w")
        self.fenetre = tk.BooleanVar(value=vie.d.get("voir_fenetre", False))
        ttk.Checkbutton(c, text="Mon cerveau peut voir le titre de la fenêtre ouverte (pour mieux t'aider)",
                        variable=self.fenetre, command=self.sauver).pack(anchor="w")
        ttk.Label(c, text="Rien ne sort de ton PC : la voix, la musique et le titre des fenêtres sont lus "
                          "par Windows, et mon cerveau tourne sur ton ordinateur.", style="Aide.TLabel",
                  wraplength=int(520 * U), justify="left").pack(anchor="w", pady=(6, 8))
        r, _ = boutons(c, ("Essayer ma voix", self.essayer))
        r.pack(anchor="w")

    def sauver(self):
        d = self.vie.d
        ancien_mode = d.get("mode")
        d["mode"] = self.mode.get()
        d["caractere"] = self.caractere.get()
        d["voix"] = self.voix.get()
        d["reactions_pc"] = self.reactions.get()
        d["voir_fenetre"] = self.fenetre.get()
        self.vie.sauver()
        if not d["voix"]:
            self.vie.ecoute.taire()
        if not d["reactions_pc"] and self.vie.cache_plein_ecran:
            self.vie.cache_plein_ecran = False
            self.app.plein_ecran(False)
        if d["mode"] != ancien_mode:
            self.app.annoncer({"normal": "Mode normal : je suis là, comme d'habitude.",
                               "discret": "Mode discret : je me fais toute petite.",
                               "bavard": "Mode bavard ! J'ai plein de choses à te raconter.",
                               "concentre": "Mode concentré : je ne te dérange plus, sauf pour tes rappels."}
                              [d["mode"]], 4, sauter=False)

    def essayer(self):
        self.vie.ecoute.dire("Coucou, c'est Whalium ! Voilà ma voix. Glou glou.")


# ================================================================== souvenirs

class FenetreSouvenirs(Panneau):
    def __init__(self, app):
        super().__init__(app, "souvenirs", "Mes souvenirs", 520, 440)
        self.cerveau = app.cerveau
        c = self.cadre
        ttk.Label(c, text="Ce que je sais de toi", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text="Dans la discussion, écris « retiens que ... » pour m'apprendre quelque chose. "
                          "Je m'en sers dans mes réponses.", style="Aide.TLabel", wraplength=int(480 * U),
                  justify="left").pack(anchor="w", pady=(4, 8))
        self.liste = tk.Listbox(c, height=10, relief="flat", bd=0, highlightthickness=1,
                                highlightbackground=COURANT, selectbackground="#1D5A7A",
                                font=("Segoe UI", 10), activestyle="none")
        self.liste.pack(fill="both", expand=True)
        r, _ = boutons(c, ("Oublier celui-ci", self.oublier), ("Tout oublier", self.tout))
        r.pack(anchor="w", pady=(8, 0))
        self.rafraichir()

    def rafraichir(self):
        self.liste.delete(0, "end")
        for s in self.cerveau.souvenirs:
            self.liste.insert("end", s)
        if not self.cerveau.souvenirs:
            self.liste.insert("end", "(rien pour l'instant)")

    def oublier(self):
        sel = self.liste.curselection()
        if sel and self.cerveau.souvenirs:
            self.cerveau.oublier_souvenir(self.cerveau.souvenirs[sel[0]])
            self.rafraichir()

    def tout(self):
        if self.cerveau.souvenirs and messagebox.askyesno("Whalium", "J'oublie tout ce que je sais de toi ?",
                                                          parent=self.win):
            self.cerveau.souvenirs = []
            self.cerveau.sauver()
            self.rafraichir()
