# -*- coding: utf-8 -*-
"""
Les outils utiles de Whalium :
tâches triées, pomodoro, rappels, notes rapides, infos du PC, lanceur de favoris, rangement de dossier.
Les données sont gardées dans Documents\\Whalium.
"""

import ctypes
import json
import os
import re
import shutil
import time
import tkinter as tk
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

try:
    import winsound
except ImportError:
    winsound = None

from whalium_coeur import U, W, H, ABYSSE, FOSSE, COURANT, ECUME, BRUME, LUMIERE, OR

# ================================================================== dossiers et stockage


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort),
                ("Data3", ctypes.c_ushort), ("Data4", ctypes.c_ubyte * 8)]


def dossier_connu(identifiant, defaut):
    """Chemin d'un dossier Windows connu (Documents, Téléchargements...)."""
    try:
        u = uuid.UUID(identifiant)
        g = GUID(u.time_low, u.time_mid, u.time_hi_version,
                 (ctypes.c_ubyte * 8)(*u.bytes[8:]))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            chemin = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            return Path(chemin)
    except Exception:
        pass
    return defaut


DOCUMENTS = dossier_connu("FDD39AD0-238F-46AF-ADB4-6C85480369C7", Path.home() / "Documents")
TELECHARGEMENTS = dossier_connu("374DE290-123F-4565-9164-39C4925E467B", Path.home() / "Downloads")


def dossier_donnees():
    d = Path(os.environ.get("WHALIUM_DONNEES") or DOCUMENTS / "Whalium")
    d.mkdir(parents=True, exist_ok=True)
    return d


class Stockage:
    """Un petit fichier JSON dans le dossier de données."""

    def __init__(self, nom, defaut):
        self.chemin = dossier_donnees() / nom
        self.defaut = defaut

    def lire(self):
        try:
            valeur = json.loads(self.chemin.read_text(encoding="utf-8"))
        except Exception:
            return json.loads(json.dumps(self.defaut))
        if isinstance(self.defaut, dict) and isinstance(valeur, dict):
            return {**json.loads(json.dumps(self.defaut)), **valeur}
        return valeur

    def ecrire(self, valeur):
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(valeur, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.chemin)


def bip():
    if winsound:
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass


# ================================================================== style des fenêtres

OCEAN, TEXTE, GRIS = ABYSSE, ECUME, BRUME      # thème des abysses (voir whalium_coeur)


def appliquer_style(root):
    s = ttk.Style(root)
    try:
        s.theme_use("clam")
    except tk.TclError:
        pass
    police = ("Segoe UI", 10)
    s.configure(".", font=police, background=ABYSSE, foreground=ECUME, bordercolor=COURANT,
                lightcolor=ABYSSE, darkcolor=ABYSSE, troughcolor=FOSSE, focuscolor=LUMIERE,
                selectbackground="#1D5A7A", selectforeground=ECUME, insertcolor=ECUME,
                fieldbackground=FOSSE, arrowcolor=BRUME)
    s.configure("TFrame", background=ABYSSE)
    s.configure("TLabel", background=ABYSSE, foreground=ECUME)
    s.configure("Titre.TLabel", font=("Segoe UI Semibold", 15), foreground=LUMIERE)
    s.configure("Aide.TLabel", font=("Segoe UI", 9), foreground=BRUME)
    s.configure("Gras.TLabel", font=("Segoe UI Semibold", 10), foreground=OR)
    s.configure("TButton", padding=(12, 6), background=FOSSE, foreground=ECUME,
                bordercolor=COURANT, lightcolor=FOSSE, darkcolor=FOSSE)
    s.map("TButton", background=[("disabled", ABYSSE), ("pressed", "#0E2740"), ("active", "#1A4266")],
          foreground=[("disabled", "#4F6D85")], bordercolor=[("focus", LUMIERE), ("active", "#3C739F")])
    s.configure("Accent.TButton", background=LUMIERE, foreground="#062234", bordercolor=LUMIERE,
                lightcolor=LUMIERE, darkcolor=LUMIERE, font=("Segoe UI Semibold", 10))
    s.map("Accent.TButton", background=[("disabled", "#2B5E63"), ("pressed", "#3FC4AF"), ("active", "#8AF0DF")],
          foreground=[("disabled", "#0B1F33")], bordercolor=[("active", "#8AF0DF")])
    s.configure("TEntry", fieldbackground=FOSSE, foreground=ECUME, padding=4)
    s.map("TEntry", bordercolor=[("focus", LUMIERE)], lightcolor=[("focus", LUMIERE)])
    s.configure("TSpinbox", fieldbackground=FOSSE, foreground=ECUME, background=FOSSE, padding=3)
    s.map("TSpinbox", bordercolor=[("focus", LUMIERE)], lightcolor=[("focus", LUMIERE)])
    s.configure("Treeview", rowheight=int(28 * U), background=FOSSE, fieldbackground=FOSSE,
                foreground=ECUME, bordercolor=COURANT)
    s.map("Treeview", background=[("selected", "#1D5A7A")], foreground=[("selected", "#FFFFFF")])
    s.configure("Treeview.Heading", font=("Segoe UI Semibold", 9), background=ABYSSE,
                foreground=BRUME, bordercolor=COURANT, lightcolor=ABYSSE, darkcolor=ABYSSE)
    s.map("Treeview.Heading", background=[("active", FOSSE)])
    s.configure("Vertical.TScrollbar", background=FOSSE, troughcolor=ABYSSE, bordercolor=ABYSSE,
                lightcolor=FOSSE, darkcolor=FOSSE, arrowcolor=BRUME)
    s.map("Vertical.TScrollbar", background=[("active", COURANT)])
    for w in ("TRadiobutton", "TCheckbutton"):
        s.configure(w, background=ABYSSE, foreground=ECUME, indicatorbackground=FOSSE,
                    indicatorforeground=LUMIERE, upperbordercolor=COURANT, lowerbordercolor=COURANT)
        s.map(w, background=[("active", ABYSSE)], indicatorbackground=[("selected", FOSSE)])
    s.configure("Cerveau.Horizontal.TProgressbar", background=LUMIERE, troughcolor=FOSSE,
                bordercolor=COURANT, lightcolor=LUMIERE, darkcolor=LUMIERE, thickness=int(10 * U))
    # les zones de texte classiques (tk.Text) prennent aussi le thème
    for cle, val in (("*Text.background", FOSSE), ("*Text.foreground", ECUME),
                     ("*Text.insertBackground", LUMIERE), ("*Text.selectBackground", "#1D5A7A"),
                     ("*Text.highlightColor", LUMIERE), ("*Text.highlightBackground", COURANT),
                     ("*Listbox.background", FOSSE), ("*Listbox.foreground", ECUME)):
        root.option_add(cle, val)


def barre_sombre(win):
    """Barre de titre sombre (Windows 10 20H1 et plus), pour aller avec le thème."""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        oui = ctypes.c_int(1)
        for attr in (20, 19):    # DWMWA_USE_IMMERSIVE_DARK_MODE (récent, puis ancien)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(oui),
                                                          ctypes.sizeof(oui)) == 0:
                break
    except Exception:
        pass


class Panneau:
    """Fenêtre d'outil, ouverte une seule fois : si elle existe déjà, on la ramène devant."""
    ouverts = {}

    def __init__(self, app, cle, titre, largeur, hauteur):
        self.app, self.cle = app, cle
        self.win = w = tk.Toplevel(app.root)
        w.title(f"Whalium · {titre}")
        w.configure(bg=ABYSSE)
        barre_sombre(w)
        lw, lh = int(largeur * U), int(hauteur * U)
        zx0, zy0, zx1, zy1 = app.zone
        x = int(min(max(app.x + W / 2 - lw / 2, zx0 + 10), zx1 - lw - 10))
        y = int(max(zy0 + 10, min(app.y - lh - 50 * U, zy1 - lh - 10)))
        w.geometry(f"{lw}x{lh}+{x}+{y}")
        w.minsize(int(lw * 0.7), int(lh * 0.6))
        self.cadre = ttk.Frame(w, padding=int(14 * U))
        self.cadre.pack(fill="both", expand=True)
        w.protocol("WM_DELETE_WINDOW", self.fermer)
        w.bind("<Escape>", lambda e: self.fermer())
        Panneau.ouverts[cle] = self

    def fermer(self):
        Panneau.ouverts.pop(self.cle, None)
        self.win.destroy()

    @classmethod
    def ramener(cls, cle):
        p = cls.ouverts.get(cle)
        if p is not None and p.win.winfo_exists():
            p.win.deiconify()
            p.win.lift()
            p.win.focus_force()
            return True
        return False


def boutons(parent, *specs):
    """Une rangée de boutons : specs = (texte, commande, style?)."""
    f = ttk.Frame(parent)
    res = []
    for spec in specs:
        texte, cmd = spec[0], spec[1]
        b = ttk.Button(f, text=texte, command=cmd, style=spec[2] if len(spec) > 2 else "TButton")
        b.pack(side="left", padx=(0, int(6 * U)))
        res.append(b)
    return f, res


# ================================================================== organiseur de tâches

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
JOURS_COURTS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOTS_URGENT = (r"\b(urgent|urgente|urgemment|asap|vite(?! fait)|tout de suite|"
               r"imm[ée]diatement|en retard)\b")
MOTS_IMPORTANT = (r"\b(important|importante|prioritaire|priorit[ée]|crucial|cruciale|"
                  r"essentiel|essentielle|indispensable|obligatoire)\b")
MOTS_SENSIBLES = (r"\b(payer|paiement|facture|imp[ôo]ts?|loyer|banque|m[ée]decin|dentiste|docteur|"
                  r"rdv|rendez-vous|examen|contrat|d[ée]claration|assurance|administratif|caf|"
                  r"urssaf|pr[ée]fecture|ordonnance|m[ée]dicaments?)\b")
MOTS_OPTIONNEL = (r"(si possible|peut-[êe]tre|un jour|optionnel|[ée]ventuellement|"
                  r"si j'ai le temps|pas press[ée])")
MOTS_RAPIDE = (r"\b(rapide|rapidement|vite fait|deux minutes|petit mail|appeler|"
               r"r[ée]pondre|envoyer|t[ée]l[ée]phoner)\b")

SECTIONS = [
    ("maintenant", "À faire en premier"),
    ("rapide", "Victoires rapides (moins de 15 min)"),
    ("ensuite", "Ensuite"),
    ("plus_tard", "Si tu as le temps"),
    ("fait", "Terminé"),
]


def lire_echeance(bas, auj):
    if re.search(r"(aujourd'hui|aujourd’hui|ce soir|ce matin|cet apr[èe]s-midi|cet aprem)", bas):
        return auj
    if re.search(r"apr[èe]s-demain", bas):
        return auj + timedelta(days=2)
    if re.search(r"\bdemain\b", bas):
        return auj + timedelta(days=1)
    m = re.search(r"\b(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?\b(?!\s*(?:h\b|heure|min))", bas)
    if m:
        j, mo = int(m[1]), int(m[2])
        an = int(m[3]) if m[3] else auj.year
        if an < 100:
            an += 2000
        try:
            d = date(an, mo, j)
            if not m[3] and d < auj - timedelta(days=60):
                d = date(an + 1, mo, j)
            return d
        except ValueError:
            pass
    if "semaine prochaine" in bas:
        return auj + timedelta(days=7)
    if "cette semaine" in bas:
        return auj + timedelta(days=max(0, 4 - auj.weekday()))
    if "fin du mois" in bas:
        premier = date(auj.year + (auj.month == 12), auj.month % 12 + 1, 1)
        return premier - timedelta(days=1)
    for i, nom in enumerate(JOURS):
        if re.search(rf"\b{nom}\b", bas):
            return auj + timedelta(days=(i - auj.weekday()) % 7 or 7)
    return None


def lire_duree(bas):
    """Durée en minutes, et si c'est une simple estimation."""
    for m in re.finditer(r"(?<![\d:])(\d+(?:[.,]\d+)?)\s*(?:h|heures?)(?:\s*(\d{2}))?(?![a-z])", bas):
        avant = bas[:m.start()].rstrip()
        heures = float(m[1].replace(",", "."))
        if heures < 8 and not re.search(r"(?:\bà|\bvers|\bavant|\baprès|\bdès|\bjusqu'à)$", avant):
            return int(heures * 60 + (int(m[2]) if m[2] else 0)), False
    m = re.search(r"(\d+)\s*(?:min|minutes?|mn)\b", bas)
    if m:
        return int(m[1]), False
    if re.search(MOTS_RAPIDE, bas):
        return 10, True
    return None, False


def analyser(texte, auj=None):
    """Transforme une ligne écrite par l'utilisateur en tâche."""
    auj = auj or date.today()
    t = texte.strip().strip("-•*·").strip()
    bas = t.lower()
    echeance = lire_echeance(bas, auj)
    minutes, estime = lire_duree(bas)
    important = bool(re.search(MOTS_IMPORTANT, bas)) or (t.endswith("!") and not t.endswith("!!"))
    sensible = bool(re.search(MOTS_SENSIBLES, bas))
    optionnel = bool(re.search(MOTS_OPTIONNEL, bas))
    urgent = bool(re.search(MOTS_URGENT, bas)) or "!!" in t
    return {
        "id": uuid.uuid4().hex,
        "texte": t,
        "cree": datetime.now().isoformat(timespec="seconds"),
        "echeance": echeance.isoformat() if echeance else None,
        "minutes": minutes,
        "estime": estime,
        "important": important,
        "sensible": sensible,
        "optionnel": optionnel,
        "urgent": urgent,
        "fait": False,
    }


def texte_jours(jours):
    if jours < -1:
        return f"en retard de {-jours} jours"
    if jours == -1:
        return "en retard d'un jour"
    if jours == 0:
        return "pour aujourd'hui"
    if jours == 1:
        return "pour demain"
    return f"dans {jours} jours"


def classer(t, auj=None):
    """Renvoie (section, raisons, jours, importance) pour une tâche."""
    auj = auj or date.today()
    raisons = []
    jours = None
    if t["echeance"]:
        jours = (date.fromisoformat(t["echeance"]) - auj).days
        raisons.append(texte_jours(jours))
    imp = 2 * t["important"] + t["sensible"] - 2 * t["optionnel"]
    urg = 0
    if jours is not None:
        urg = 3 if jours <= 0 else 2 if jours == 1 else 1 if jours <= 3 else 0
    if t["urgent"]:
        urg = 3
        raisons.append("urgente")
    if t["important"]:
        raisons.append("importante")
    if t["sensible"]:
        raisons.append("argent, santé ou admin")
    if t["optionnel"]:
        raisons.append("optionnelle")
    m = t["minutes"]
    if t["fait"]:
        section = "fait"
    elif urg >= 3 or (urg == 2 and imp >= 0) or (urg >= 1 and imp >= 2):
        section = "maintenant"
    elif m is not None and m <= 15 and imp >= 0:
        section = "rapide"
        raisons.append("vite fait")
    elif imp < 0:
        section = "plus_tard"
    else:
        section = "ensuite"
    return section, raisons, jours, imp


def ordonner(taches, auj=None):
    """Regroupe et trie les tâches : [(section, titre, [(tâche, raisons, jours)])]."""
    auj = auj or date.today()
    groupes = {cle: [] for cle, _ in SECTIONS}
    for t in taches:
        section, raisons, jours, imp = classer(t, auj)
        cle_tri = (jours if jours is not None else 999, -imp,
                   t["minutes"] if t["minutes"] is not None else 30, t["cree"])
        if section == "fait":
            cle_tri = (t.get("fait_le") or "",)
        groupes[section].append((cle_tri, t, raisons, jours))
    resultat = []
    for cle, titre in SECTIONS:
        lignes = sorted(groupes[cle], key=lambda x: x[0], reverse=(cle == "fait"))
        if lignes:
            resultat.append((cle, titre, [(t, r, j) for _, t, r, j in lignes]))
    return resultat


def texte_duree(t):
    m = t["minutes"]
    if m is None:
        return ""
    txt = f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}" if m % 60 else f"{m // 60} h"
    return ("~" + txt) if t["estime"] else txt


def texte_quand(t):
    if not t["echeance"]:
        return ""
    d = date.fromisoformat(t["echeance"])
    return f"{JOURS_COURTS[d.weekday()]} {d:%d/%m}"


class Taches:
    def __init__(self, app):
        self.app = app
        self.store = Stockage("taches.json", [])
        self.liste = self.store.lire()

    def sauver(self):
        self.store.ecrire(self.liste)

    def ajouter_texte(self, texte):
        nouvelles = [analyser(l) for l in texte.splitlines() if l.strip(" -•*·\t")]
        self.liste.extend(nouvelles)
        self.sauver()
        return nouvelles

    def premiere(self):
        for cle, _, lignes in ordonner(self.liste):
            if cle != "fait":
                return lignes[0][0]
        return None

    def ouvrir(self):
        if not Panneau.ramener("taches"):
            FenetreTaches(self.app, self)


class FenetreTaches(Panneau):
    def __init__(self, app, taches):
        super().__init__(app, "taches", "Mes tâches", 760, 620)
        self.taches = taches
        c = self.cadre
        ttk.Label(c, text="Mes tâches", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, style="Aide.TLabel", wraplength=int(720 * U), justify="left", text=(
            "Écris tout ce que tu as à faire, une tâche par ligne. Je repère les échéances "
            "(« demain », « vendredi », « 25/12 »), les mots « urgent » ou « important », "
            "et les durées (« 30 min », « 1h »). Puis je trie tout pour toi.")).pack(anchor="w", pady=(2, 8))

        self.saisie = tk.Text(c, height=5, font=("Segoe UI", 10), wrap="word", relief="flat",
                              bd=0, highlightthickness=1, padx=6, pady=4)
        self.saisie.pack(fill="x")
        self.saisie.bind("<Control-Return>", lambda e: (self.ajouter(), "break")[1])
        rangee, _ = boutons(c, ("Ajouter et organiser  (Ctrl+Entrée)", self.ajouter, "Accent.TButton"))
        rangee.pack(anchor="w", pady=(6, 10))

        self.conseil = ttk.Label(c, style="Gras.TLabel", wraplength=int(720 * U), justify="left")
        self.conseil.pack(anchor="w", pady=(0, 4))

        cadre_liste = ttk.Frame(c)
        cadre_liste.pack(fill="both", expand=True)
        cols = ("ok", "tache", "quand", "duree", "pourquoi")
        self.arbre = a = ttk.Treeview(cadre_liste, columns=cols, show="headings", selectmode="browse")
        for col, titre, larg, ext in [("ok", "", 34, False), ("tache", "Tâche", 300, True),
                                      ("quand", "Quand", 90, False), ("duree", "Durée", 70, False),
                                      ("pourquoi", "Pourquoi", 200, True)]:
            a.heading(col, text=titre, anchor="w")
            a.column(col, width=int(larg * U), stretch=ext, anchor="center" if col == "ok" else "w")
        a.tag_configure("section", background=ABYSSE, foreground=LUMIERE,
                        font=("Segoe UI Semibold", 10))
        a.tag_configure("fait", foreground="#5A7A93")
        defil = ttk.Scrollbar(cadre_liste, orient="vertical", command=a.yview)
        a.configure(yscrollcommand=defil.set)
        a.pack(side="left", fill="both", expand=True)
        defil.pack(side="right", fill="y")
        a.bind("<Button-1>", self.clic)
        a.bind("<space>", lambda e: self.basculer())
        a.bind("<Double-1>", lambda e: self.modifier() if a.identify_column(e.x) != "#1" else None)
        a.bind("<Delete>", lambda e: self.supprimer())

        bas, _ = boutons(c,
                         ("Fait / pas fait", self.basculer),
                         ("Focus 25 min dessus", self.focus, "Accent.TButton"),
                         ("Modifier", self.modifier),
                         ("Supprimer", self.supprimer),
                         ("Vider les tâches terminées", self.vider_faites))
        bas.pack(anchor="w", pady=(10, 0))
        self.rafraichir()
        self.saisie.focus_set()

    # ----- affichage
    def rafraichir(self):
        a = self.arbre
        a.delete(*a.get_children())
        groupes = ordonner(self.taches.liste)
        for numero, (cle, titre, lignes) in enumerate(groupes, 1):
            if cle != "fait":
                titre = f"{numero} · {titre}"
            a.insert("", "end", iid="section-" + cle, values=("", titre, "", "", ""), tags=("section",))
            for t, raisons, _ in lignes:
                a.insert("", "end", iid=t["id"], tags=("fait",) if t["fait"] else (),
                         values=("☑" if t["fait"] else "☐", t["texte"], texte_quand(t),
                                 texte_duree(t), ", ".join(raisons)))
        premiere = self.taches.premiere()
        if premiere:
            self.conseil.config(text=f"Commence par : « {premiere['texte']} »")
        elif self.taches.liste:
            self.conseil.config(text="Tout est fait ! Va te détendre un peu.")
        else:
            self.conseil.config(text="Aucune tâche pour l'instant.")

    def selection(self):
        sel = self.arbre.selection()
        if not sel or sel[0].startswith("section-"):
            return None
        return next((t for t in self.taches.liste if t["id"] == sel[0]), None)

    # ----- actions
    def ajouter(self):
        texte = self.saisie.get("1.0", "end").strip()
        if not texte:
            return
        nouvelles = self.taches.ajouter_texte(texte)
        self.saisie.delete("1.0", "end")
        self.rafraichir()
        premiere = self.taches.premiere()
        n = len(nouvelles)
        msg = f"J'ai trié {n} tâche{'s' if n > 1 else ''}."
        if premiere:
            msg += f" Commence par : « {premiere['texte']} »."
        self.app.annoncer(msg, 6)

    def clic(self, e):
        a = self.arbre
        ligne = a.identify_row(e.y)
        if ligne and a.identify_column(e.x) == "#1" and not ligne.startswith("section-"):
            a.selection_set(ligne)
            self.basculer()
            return "break"

    def basculer(self):
        t = self.selection()
        if not t:
            return
        t["fait"] = not t["fait"]
        t["fait_le"] = datetime.now().isoformat(timespec="seconds") if t["fait"] else None
        self.taches.sauver()
        self.rafraichir()
        if self.arbre.exists(t["id"]):
            self.arbre.selection_set(t["id"])
        if t["fait"]:
            self.app.feliciter()
            if hasattr(self.app, "evenement"):
                self.app.evenement("tache")

    def focus(self):
        t = self.selection()
        if not t:
            messagebox.showinfo("Whalium", "Choisis d'abord une tâche dans la liste.", parent=self.win)
            return
        self.app.outils.pomodoro.demarrer(t["texte"])

    def modifier(self):
        t = self.selection()
        if not t:
            return
        nouveau = simpledialog.askstring("Modifier la tâche", "Tâche :", initialvalue=t["texte"],
                                         parent=self.win)
        if nouveau and nouveau.strip():
            n = analyser(nouveau)
            for k in ("id", "cree", "fait", "fait_le"):
                n[k] = t.get(k)
            self.taches.liste[self.taches.liste.index(t)] = n
            self.taches.sauver()
            self.rafraichir()

    def supprimer(self):
        t = self.selection()
        if t:
            self.taches.liste.remove(t)
            self.taches.sauver()
            self.rafraichir()

    def vider_faites(self):
        n = sum(t["fait"] for t in self.taches.liste)
        if n and messagebox.askyesno("Whalium", f"Effacer les {n} tâche(s) terminée(s) ?", parent=self.win):
            self.taches.liste = [t for t in self.taches.liste if not t["fait"]]
            self.taches.sauver()
            self.rafraichir()


# ================================================================== pomodoro


class Badge:
    """Petite étiquette à côté de la baleine (le temps du pomodoro)."""

    def __init__(self, root):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.label = tk.Label(self.win, bg="#0E2A44", fg=LUMIERE, font=("Segoe UI Semibold", 9),
                              padx=int(8 * U), pady=int(3 * U), highlightthickness=max(1, round(U)),
                              highlightbackground=LUMIERE, highlightcolor=LUMIERE)
        self.label.pack()
        self.texte = None
        self.pos = None
        self.win.withdraw()

    def montrer(self, texte, x, y, zone):
        if texte is None:
            if self.texte is not None:
                self.win.withdraw()
                self.texte = None
            return
        if texte != self.texte:
            if self.texte is None:
                self.win.deiconify()
            self.label.config(text=texte)
            self.texte = texte
        self.win.update_idletasks()
        bw = self.win.winfo_reqwidth()
        bx = x + W - int(6 * U)
        if bx + bw > zone[2]:
            bx = x - bw + int(6 * U)
        pos = (int(bx), int(y + H * 0.3))
        if pos != self.pos:
            self.win.geometry(f"+{pos[0]}+{pos[1]}")
            self.pos = pos


class Pomodoro:
    FOCUS, COURTE, LONGUE = 25, 5, 15  # minutes

    def __init__(self, app):
        self.app = app
        self.etat = None   # None, "focus", "pause" ou "attente"
        self.fin = 0.0
        self.tache = None
        self.cycles = 0

    def demarrer(self, tache=None):
        self.etat = "focus"
        self.fin = time.time() + self.FOCUS * 60
        if tache is not None:
            self.tache = tache
        sur = f" sur « {self.tache} »" if self.tache else ""
        self.app.annoncer(f"C'est parti pour {self.FOCUS} min de focus{sur} ! Je surveille le temps.", 5)

    def arreter(self):
        self.etat, self.tache = None, None
        self.app.annoncer("Pomodoro arrêté. On reprendra quand tu veux.", 3, sauter=False)

    def etape(self, t):
        if self.etat not in ("focus", "pause") or time.time() < self.fin:
            return
        bip()
        if self.etat == "focus":
            self.cycles += 1
            longue = self.cycles % 4 == 0
            minutes = self.LONGUE if longue else self.COURTE
            self.etat, self.fin = "pause", time.time() + minutes * 60
            n = self.cycles
            self.app.annoncer(f"Bravo, {n} focus terminé{'s' if n > 1 else ''} ! "
                              f"{'Grande pause' if longue else 'Pause'} de {minutes} min : "
                              "lève-toi, bouge, bois un peu d'eau.", 10)
            if self.app.reglage("inonder_pomodoro"):
                self.app.inonder(silencieux=True)
            if hasattr(self.app, "evenement"):
                self.app.evenement("pomodoro")
        else:
            self.etat = "attente"
            self.app.annoncer("Fin de la pause ! Clique-moi pour relancer un focus.", 15)

    def texte(self):
        if self.etat in ("focus", "pause"):
            reste = max(0, int(self.fin - time.time()))
            return f"{'Focus' if self.etat == 'focus' else 'Pause'}  {reste // 60:02d}:{reste % 60:02d}"
        if self.etat == "attente":
            return "On repart ?"
        return None


# ================================================================== rappels perso


class Rappels:
    def __init__(self, app):
        self.app = app
        self.store = Stockage("rappels.json", [])
        self.liste = self.store.lire()
        self.prochain_test = 0.0
        self.demarrage = True

    def ajouter(self, texte, quand):
        self.liste.append({"id": uuid.uuid4().hex, "texte": texte,
                           "quand": quand.isoformat(timespec="seconds")})
        self.liste.sort(key=lambda r: r["quand"])
        self.store.ecrire(self.liste)

    def supprimer(self, ident):
        self.liste = [r for r in self.liste if r["id"] != ident]
        self.store.ecrire(self.liste)

    def etape(self, t):
        if t < self.prochain_test:
            return
        self.prochain_test = t + 1
        maintenant = datetime.now()
        dus = [r for r in self.liste if datetime.fromisoformat(r["quand"]) <= maintenant]
        if not dus:
            self.demarrage = False
            return
        lignes = []
        for r in dus:
            quand = datetime.fromisoformat(r["quand"])
            if self.demarrage and maintenant - quand > timedelta(minutes=1):
                lignes.append(f"Rappel manqué ({quand:%d/%m à %H:%M}) : {r['texte']}")
            else:
                lignes.append(f"Rappel : {r['texte']}")
        self.liste = [r for r in self.liste if r not in dus]
        self.store.ecrire(self.liste)
        self.demarrage = False
        bip()
        self.app.annoncer("\n".join(lignes), 25)

    def ouvrir(self):
        if not Panneau.ramener("rappels"):
            FenetreRappels(self.app, self)


class FenetreRappels(Panneau):
    def __init__(self, app, rappels):
        super().__init__(app, "rappels", "Rappels", 520, 460)
        self.rappels = rappels
        c = self.cadre
        ttk.Label(c, text="Nouveau rappel", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, text="Rappelle-moi de :").pack(anchor="w", pady=(8, 2))
        self.texte = ttk.Entry(c)
        self.texte.pack(fill="x")
        self.texte.focus_set()

        ligne1 = ttk.Frame(c)
        ligne1.pack(anchor="w", pady=(10, 2))
        self.mode = tk.StringVar(value="dans")
        ttk.Radiobutton(ligne1, text="dans", variable=self.mode, value="dans").pack(side="left")
        self.minutes = ttk.Spinbox(ligne1, from_=1, to=1440, width=5)
        self.minutes.set("20")
        self.minutes.pack(side="left", padx=4)
        ttk.Label(ligne1, text="minutes").pack(side="left")

        ligne2 = ttk.Frame(c)
        ligne2.pack(anchor="w", pady=2)
        ttk.Radiobutton(ligne2, text="à", variable=self.mode, value="a").pack(side="left")
        self.heure = ttk.Entry(ligne2, width=7)
        self.heure.insert(0, (datetime.now() + timedelta(hours=1)).strftime("%H:%M"))
        self.heure.pack(side="left", padx=4)
        ttk.Label(ligne2, text="(heure, ex. 14:30)", style="Aide.TLabel").pack(side="left")
        self.heure.bind("<FocusIn>", lambda e: self.mode.set("a"))
        self.minutes.bind("<FocusIn>", lambda e: self.mode.set("dans"))

        r, _ = boutons(c, ("Programmer le rappel", self.programmer, "Accent.TButton"))
        r.pack(anchor="w", pady=(10, 14))
        self.win.bind("<Return>", lambda e: self.programmer())

        ttk.Label(c, text="À venir", style="Gras.TLabel").pack(anchor="w")
        self.arbre = a = ttk.Treeview(c, columns=("quand", "texte"), show="headings", height=5)
        a.heading("quand", text="Quand", anchor="w")
        a.heading("texte", text="Rappel", anchor="w")
        a.column("quand", width=int(120 * U), stretch=False)
        a.column("texte", width=int(300 * U))
        a.pack(fill="both", expand=True, pady=(4, 6))
        r2, _ = boutons(c, ("Supprimer le rappel choisi", self.supprimer))
        r2.pack(anchor="w")
        self.rafraichir()

    def rafraichir(self):
        a = self.arbre
        a.delete(*a.get_children())
        for r in self.rappels.liste:
            q = datetime.fromisoformat(r["quand"])
            jour = "aujourd'hui" if q.date() == date.today() else f"{q:%d/%m}"
            a.insert("", "end", iid=r["id"], values=(f"{jour} {q:%H:%M}", r["texte"]))

    def programmer(self):
        texte = self.texte.get().strip()
        if not texte:
            messagebox.showinfo("Whalium", "Écris d'abord ce que je dois te rappeler.", parent=self.win)
            return
        maintenant = datetime.now()
        try:
            if self.mode.get() == "dans":
                quand = maintenant + timedelta(minutes=float(self.minutes.get().replace(",", ".")))
            else:
                hh, mm = re.fullmatch(r"\s*(\d{1,2})\s*[:hH]\s*(\d{0,2})\s*", self.heure.get()).groups()
                quand = maintenant.replace(hour=int(hh), minute=int(mm or 0), second=0, microsecond=0)
                if quand <= maintenant:
                    quand += timedelta(days=1)
        except (ValueError, AttributeError):
            messagebox.showinfo("Whalium", "Je n'ai pas compris l'heure ou le nombre de minutes.",
                                parent=self.win)
            return
        self.rappels.ajouter(texte, quand)
        self.texte.delete(0, "end")
        self.rafraichir()
        jour = "" if quand.date() == maintenant.date() else " demain"
        self.app.annoncer(f"C'est noté ! Je te le rappelle{jour} à {quand:%H:%M}.", 4, sauter=False)

    def supprimer(self):
        sel = self.arbre.selection()
        if sel:
            self.rappels.supprimer(sel[0])
            self.rafraichir()


# ================================================================== notes rapides


class Notes:
    def __init__(self, app):
        self.app = app
        self.fichier = dossier_donnees() / "notes.md"

    def ajouter(self, texte):
        nouveau = not self.fichier.exists()
        with self.fichier.open("a", encoding="utf-8") as f:
            if nouveau:
                f.write("# Mes notes Whalium\n\n")
            f.write(f"## {datetime.now():%d/%m/%Y %H:%M}\n\n{texte.strip()}\n\n")

    def ouvrir_fichier(self):
        if not self.fichier.exists():
            self.fichier.write_text("# Mes notes Whalium\n\n", encoding="utf-8")
        os.startfile(self.fichier)

    def ouvrir(self):
        if not Panneau.ramener("note"):
            FenetreNote(self.app, self)


class FenetreNote(Panneau):
    def __init__(self, app, notes):
        super().__init__(app, "note", "Note rapide", 460, 300)
        self.notes = notes
        c = self.cadre
        ttk.Label(c, text="Note rapide", style="Titre.TLabel").pack(anchor="w")
        self.zone = tk.Text(c, height=6, font=("Segoe UI", 10), wrap="word", relief="flat",
                            bd=0, highlightthickness=1, padx=6, pady=4)
        self.zone.pack(fill="both", expand=True, pady=(8, 8))
        self.zone.focus_set()
        self.zone.bind("<Control-Return>", lambda e: (self.enregistrer(), "break")[1])
        r, _ = boutons(c, ("Enregistrer  (Ctrl+Entrée)", self.enregistrer, "Accent.TButton"),
                       ("Voir toutes mes notes", self.notes.ouvrir_fichier))
        r.pack(anchor="w")

    def enregistrer(self):
        texte = self.zone.get("1.0", "end").strip()
        if not texte:
            return
        self.notes.ajouter(texte)
        self.fermer()
        self.app.annoncer("Noté ! Je l'ai rangé dans mes notes.", 3, sauter=False)


# ================================================================== infos du PC


class ETAT_ALIM(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]


class ETAT_MEMOIRE(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def lire_batterie():
    """(pourcentage, sur_secteur) ou None s'il n'y a pas de batterie."""
    s = ETAT_ALIM()
    try:
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
            return None
    except Exception:
        return None
    if s.BatteryFlag & 128 or s.BatteryLifePercent == 255:
        return None
    return s.BatteryLifePercent, s.ACLineStatus == 1


def lire_memoire():
    m = ETAT_MEMOIRE()
    m.dwLength = ctypes.sizeof(ETAT_MEMOIRE)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    except Exception:
        return None
    total = m.ullTotalPhys / 2 ** 30
    return m.dwMemoryLoad, total - m.ullAvailPhys / 2 ** 30, total


def temps_systeme():
    inactif, noyau, util = ctypes.c_ulonglong(), ctypes.c_ulonglong(), ctypes.c_ulonglong()
    try:
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(inactif), ctypes.byref(noyau), ctypes.byref(util))
    except Exception:
        return None
    return inactif.value, noyau.value + util.value


class InfosPC:
    def __init__(self, app):
        self.app = app
        self.precedent = temps_systeme()
        self.cpu = 0.0
        self.historique = []
        self.prochaine_mesure = 0.0
        self.alerte_batterie = 101
        self.derniere_alerte = {"ram": 0.0, "cpu": 0.0}

    def mesurer_cpu(self):
        actuel = temps_systeme()
        if actuel and self.precedent:
            d_inactif = actuel[0] - self.precedent[0]
            d_total = actuel[1] - self.precedent[1]
            if d_total > 0:
                self.cpu = max(0.0, min(100.0, 100 * (1 - d_inactif / d_total)))
        self.precedent = actuel

    def resume(self):
        lignes = [f"Il est {datetime.now():%H:%M}."]
        b = lire_batterie()
        if b:
            lignes.append(f"Batterie : {b[0]} % ({'sur secteur' if b[1] else 'sur batterie'})")
        m = lire_memoire()
        if m:
            lignes.append(f"Mémoire : {m[0]} % utilisée ({m[1]:.1f} / {m[2]:.0f} Go)")
        lignes.append(f"Processeur : {self.cpu:.0f} %")
        return "\n".join(lignes)

    def etape(self, t):
        if t < self.prochaine_mesure:
            return
        self.prochaine_mesure = t + 5
        self.mesurer_cpu()
        self.historique = (self.historique + [self.cpu])[-6:]
        if not self.app.reglage("alertes_pc"):
            return
        b = lire_batterie()
        if b:
            pct, secteur = b
            if secteur:
                self.alerte_batterie = 101
            else:
                for seuil in (20, 10, 5):
                    if pct <= seuil < self.alerte_batterie:
                        self.alerte_batterie = seuil
                        bip()
                        self.app.annoncer(f"Batterie à {pct} % ! Branche le chargeur, "
                                          "sinon je vais m'échouer.", 10)
                        break
        m = lire_memoire()
        if m and m[0] >= 95 and t - self.derniere_alerte["ram"] > 3600:
            self.derniere_alerte["ram"] = t
            self.app.annoncer(f"La mémoire est pleine à {m[0]} %. Ferme quelques onglets ou "
                              "applis si le PC rame.", 8)
        if len(self.historique) == 6 and min(self.historique) >= 90 and t - self.derniere_alerte["cpu"] > 900:
            self.derniere_alerte["cpu"] = t
            self.app.annoncer("Le processeur tourne à fond depuis 30 secondes. "
                              "Le Gestionnaire des tâches (Ctrl+Maj+Échap) te dira qui le mange.", 8)


# ================================================================== lanceur de favoris


class Lanceur:
    def __init__(self, app):
        self.app = app
        self.store = Stockage("favoris.json", [
            {"nom": "Téléchargements", "cible": str(TELECHARGEMENTS)},
            {"nom": "Documents", "cible": str(DOCUMENTS)},
        ])
        self.favoris = self.store.lire()

    def sauver(self):
        self.store.ecrire(self.favoris)

    def lancer(self, fav):
        try:
            os.startfile(fav["cible"])
            self.app.annoncer(f"J'ouvre « {fav['nom']} » !", 2, sauter=False)
        except OSError:
            self.app.annoncer(f"Je n'arrive pas à ouvrir « {fav['nom']} ». "
                              "Il a peut-être été déplacé ?", 5, sauter=False)

    def remplir_menu(self, menu):
        menu.delete(0, "end")
        for fav in self.favoris:
            menu.add_command(label=fav["nom"], command=lambda f=fav: self.lancer(f))
        if self.favoris:
            menu.add_separator()
        menu.add_command(label="Gérer mes favoris…", command=self.ouvrir)

    def ouvrir(self):
        if not Panneau.ramener("favoris"):
            FenetreFavoris(self.app, self)


class FenetreFavoris(Panneau):
    def __init__(self, app, lanceur):
        super().__init__(app, "favoris", "Favoris", 620, 420)
        self.lanceur = lanceur
        c = self.cadre
        ttk.Label(c, text="Mes favoris", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, style="Aide.TLabel", text=(
            "Ils apparaissent dans le menu de Whalium (clic droit, puis Ouvrir).")).pack(anchor="w", pady=(2, 8))
        self.arbre = a = ttk.Treeview(c, columns=("nom", "cible"), show="headings")
        a.heading("nom", text="Nom", anchor="w")
        a.heading("cible", text="Ouvre", anchor="w")
        a.column("nom", width=int(160 * U), stretch=False)
        a.column("cible", width=int(380 * U))
        a.pack(fill="both", expand=True)
        a.bind("<Double-1>", lambda e: self.ouvrir())
        r1, _ = boutons(c, ("+ Fichier ou appli…", self.ajouter_fichier),
                        ("+ Dossier…", self.ajouter_dossier),
                        ("+ Site web…", self.ajouter_site))
        r1.pack(anchor="w", pady=(10, 4))
        r2, _ = boutons(c, ("Ouvrir", self.ouvrir, "Accent.TButton"), ("Renommer", self.renommer),
                        ("Monter", lambda: self.deplacer(-1)), ("Descendre", lambda: self.deplacer(1)),
                        ("Supprimer", self.supprimer))
        r2.pack(anchor="w")
        self.rafraichir()

    def rafraichir(self, choisi=None):
        a = self.arbre
        a.delete(*a.get_children())
        for i, f in enumerate(self.lanceur.favoris):
            a.insert("", "end", iid=str(i), values=(f["nom"], f["cible"]))
        if choisi is not None and a.exists(str(choisi)):
            a.selection_set(str(choisi))

    def index(self):
        sel = self.arbre.selection()
        return int(sel[0]) if sel else None

    def ajouter(self, nom, cible):
        nom = simpledialog.askstring("Nom du favori", "Nom affiché dans le menu :",
                                     initialvalue=nom, parent=self.win)
        if nom and nom.strip():
            self.lanceur.favoris.append({"nom": nom.strip(), "cible": cible})
            self.lanceur.sauver()
            self.rafraichir(len(self.lanceur.favoris) - 1)

    def ajouter_fichier(self):
        p = filedialog.askopenfilename(parent=self.win, title="Choisis un fichier ou une appli")
        if p:
            self.ajouter(Path(p).stem, str(Path(p)))

    def ajouter_dossier(self):
        p = filedialog.askdirectory(parent=self.win, title="Choisis un dossier")
        if p:
            self.ajouter(Path(p).name or p, str(Path(p)))

    def ajouter_site(self):
        url = simpledialog.askstring("Site web", "Adresse du site (ex. youtube.com) :", parent=self.win)
        if url and url.strip():
            url = url.strip()
            if not re.match(r"^[a-z][a-z0-9+.-]*://", url, re.I):
                url = "https://" + url
            nom = re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
            self.ajouter(nom, url)

    def ouvrir(self):
        i = self.index()
        if i is not None:
            self.lanceur.lancer(self.lanceur.favoris[i])

    def renommer(self):
        i = self.index()
        if i is None:
            return
        f = self.lanceur.favoris[i]
        nom = simpledialog.askstring("Renommer", "Nouveau nom :", initialvalue=f["nom"], parent=self.win)
        if nom and nom.strip():
            f["nom"] = nom.strip()
            self.lanceur.sauver()
            self.rafraichir(i)

    def deplacer(self, sens):
        i = self.index()
        fav = self.lanceur.favoris
        if i is None or not 0 <= i + sens < len(fav):
            return
        fav[i], fav[i + sens] = fav[i + sens], fav[i]
        self.lanceur.sauver()
        self.rafraichir(i + sens)

    def supprimer(self):
        i = self.index()
        if i is not None:
            del self.lanceur.favoris[i]
            self.lanceur.sauver()
            self.rafraichir()


# ================================================================== rangement de dossier

CATEGORIES = [
    ("Images", {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic", ".ico", ".tif", ".tiff", ".avif"}),
    ("Vidéos", {".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".m4v"}),
    ("Musique", {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus"}),
    ("PDF", {".pdf"}),
    ("Documents", {".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".xls", ".xlsx", ".ods", ".csv",
                   ".ppt", ".pptx", ".odp", ".epub"}),
    ("Archives", {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso"}),
    ("Installateurs", {".exe", ".msi", ".msix", ".appx", ".msixbundle"}),
    ("Code", {".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".java", ".c", ".cpp", ".h",
              ".cs", ".sh", ".ps1", ".bat", ".ipynb", ".sql"}),
]
A_IGNORER = {".crdownload", ".part", ".partial", ".download", ".tmp", ".opdownload"}
FICHIERS_SYSTEME = {"desktop.ini", "thumbs.db"}


def categorie(extension):
    for nom, exts in CATEGORIES:
        if extension in exts:
            return nom
    return "Autres"


def plan_rangement(dossier, maintenant=None):
    """Liste des déplacements à faire : [(source, destination, catégorie)]."""
    maintenant = maintenant or time.time()
    dossier = Path(dossier)
    plan, pris = [], set()
    for f in sorted(dossier.iterdir(), key=lambda p: p.name.lower()):
        try:
            if not f.is_file() or f.name.startswith(".") or f.name.lower() in FICHIERS_SYSTEME:
                continue
            if f.suffix.lower() in A_IGNORER or maintenant - f.stat().st_mtime < 120:
                continue  # téléchargement probablement en cours
        except OSError:
            continue
        cat = categorie(f.suffix.lower())
        if (dossier / cat).exists() and not (dossier / cat).is_dir():
            continue
        cible = dossier / cat / f.name
        dest, n = cible, 2
        while dest.exists() or str(dest).lower() in pris:
            dest = cible.with_name(f"{cible.stem} ({n}){cible.suffix}")
            n += 1
        pris.add(str(dest).lower())
        plan.append((f, dest, cat))
    return plan


def executer_rangement(plan, journal):
    mouvements, erreurs = [], []
    for src, dst, _ in plan:
        try:
            dst.parent.mkdir(exist_ok=True)
            shutil.move(str(src), str(dst))
            mouvements.append([str(src), str(dst)])
        except Exception as e:
            erreurs.append(f"{src.name} : {e}")
    journal.ecrire({"date": datetime.now().isoformat(timespec="seconds"), "mouvements": mouvements})
    return len(mouvements), erreurs


def annuler_rangement(journal):
    j = journal.lire()
    remis, erreurs, dossiers = 0, [], set()
    for src, dst in reversed(j.get("mouvements", [])):
        s, d = Path(src), Path(dst)
        if d.exists() and not s.exists():
            try:
                shutil.move(str(d), str(s))
                remis += 1
                dossiers.add(d.parent)
            except Exception as e:
                erreurs.append(f"{d.name} : {e}")
        else:
            erreurs.append(f"{d.name} : introuvable ou déjà remis")
    for dossier in dossiers:
        try:
            dossier.rmdir()  # seulement s'il est vide
        except OSError:
            pass
    journal.ecrire({"date": None, "mouvements": []})
    return remis, erreurs


class Rangement:
    def __init__(self, app):
        self.app = app
        self.journal = Stockage("dernier_rangement.json", {"date": None, "mouvements": []})

    def ouvrir(self):
        if not Panneau.ramener("rangement"):
            FenetreRangement(self.app, self)


class FenetreRangement(Panneau):
    def __init__(self, app, rangement):
        super().__init__(app, "rangement", "Ranger un dossier", 600, 500)
        self.rangement = rangement
        self.dossier = TELECHARGEMENTS
        self.plan = []
        c = self.cadre
        ttk.Label(c, text="Ranger un dossier", style="Titre.TLabel").pack(anchor="w")
        ligne = ttk.Frame(c)
        ligne.pack(fill="x", pady=(8, 4))
        self.etiquette = ttk.Label(ligne, style="Gras.TLabel")
        self.etiquette.pack(side="left")
        ttk.Button(ligne, text="Changer de dossier…", command=self.changer).pack(side="right")
        ttk.Label(c, style="Aide.TLabel", wraplength=int(560 * U), justify="left", text=(
            "Je range les fichiers dans des sous-dossiers (Images, PDF, Documents...). "
            "J'ignore les sous-dossiers et les téléchargements en cours. "
            "Tu pourras tout annuler.")).pack(anchor="w", pady=(0, 8))
        self.arbre = a = ttk.Treeview(c, columns=("cat", "nb", "ex"), show="headings")
        for col, titre, larg, ext in [("cat", "Ira dans", 120, False), ("nb", "Fichiers", 70, False),
                                      ("ex", "Par exemple", 340, True)]:
            a.heading(col, text=titre, anchor="w")
            a.column(col, width=int(larg * U), stretch=ext)
        a.pack(fill="both", expand=True)
        r, (self.b_ranger, self.b_annuler) = boutons(
            c, ("Ranger", self.ranger, "Accent.TButton"), ("Annuler le dernier rangement", self.annuler))
        r.pack(anchor="w", pady=(10, 0))
        self.analyser()

    def analyser(self):
        self.etiquette.config(text=str(self.dossier))
        a = self.arbre
        a.delete(*a.get_children())
        try:
            self.plan = plan_rangement(self.dossier)
        except OSError as e:
            self.plan = []
            messagebox.showerror("Whalium", f"Je n'arrive pas à lire ce dossier :\n{e}", parent=self.win)
        par_cat = {}
        for src, _, cat in self.plan:
            par_cat.setdefault(cat, []).append(src.name)
        for cat in [n for n, _ in CATEGORIES] + ["Autres"]:
            if cat in par_cat:
                noms = par_cat[cat]
                a.insert("", "end", values=(cat, len(noms), ", ".join(noms[:4]) + (" ..." if len(noms) > 4 else "")))
        n = len(self.plan)
        self.b_ranger.config(text=f"Ranger {n} fichier{'s' if n > 1 else ''}" if n else "Rien à ranger",
                             state="normal" if n else "disabled")
        self.b_annuler.config(state="normal" if self.rangement.journal.lire()["mouvements"] else "disabled")

    def changer(self):
        p = filedialog.askdirectory(parent=self.win, initialdir=str(self.dossier), title="Dossier à ranger")
        if p:
            self.dossier = Path(p)
            self.analyser()

    def ranger(self):
        n = len(self.plan)
        if not n or not messagebox.askyesno(
                "Whalium", f"Déplacer {n} fichier(s) dans des sous-dossiers de\n{self.dossier} ?\n\n"
                           "Tu pourras annuler avec « Annuler le dernier rangement ».", parent=self.win):
            return
        faits, erreurs = executer_rangement(self.plan, self.rangement.journal)
        self.analyser()
        if erreurs:
            messagebox.showwarning("Whalium", f"{len(erreurs)} fichier(s) n'ont pas pu être déplacés :\n"
                                   + "\n".join(erreurs[:10]), parent=self.win)
        self.app.annoncer(f"Et voilà, {faits} fichier{'s' if faits > 1 else ''} rangé{'s' if faits > 1 else ''} ! "
                          "C'est plus clair que l'océan, maintenant.", 5)

    def annuler(self):
        if not messagebox.askyesno("Whalium", "Remettre les fichiers du dernier rangement à leur place ?",
                                   parent=self.win):
            return
        remis, erreurs = annuler_rangement(self.rangement.journal)
        self.analyser()
        msg = f"{remis} fichier(s) remis à leur place."
        if erreurs:
            msg += f"\n{len(erreurs)} n'ont pas pu l'être :\n" + "\n".join(erreurs[:10])
        messagebox.showinfo("Whalium", msg, parent=self.win)


# ================================================================== tout ensemble


class Outils:
    def __init__(self, app):
        self.taches = Taches(app)
        self.pomodoro = Pomodoro(app)
        self.rappels = Rappels(app)
        self.notes = Notes(app)
        self.infos = InfosPC(app)
        self.lanceur = Lanceur(app)
        self.rangement = Rangement(app)

    def etape(self, t):
        self.pomodoro.etape(t)
        self.rappels.etape(t)
        self.infos.etape(t)
