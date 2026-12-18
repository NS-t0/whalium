# -*- coding: utf-8 -*-
"""
Le cerveau de Whalium : une IA qui tourne sur le PC, grâce à Ollama.

Rien ne part sur Internet pendant les discussions : le modèle tourne en local.
Whalium regarde le matériel, choisit un modèle adapté, installe Ollama si besoin
(installateur officiel, signature vérifiée), télécharge le modèle, puis discute.
"""

import ctypes
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import urllib.request
import winreg
import re
from datetime import date, datetime
from pathlib import Path
from tkinter import ttk

from whalium_coeur import U, ABYSSE, FOSSE, COURANT, ECUME, BRUME, LUMIERE, OR
from whalium_outils import Panneau, Stockage, boutons, ordonner
from whalium_vie import CARACTERES, dictee

OLLAMA = "http://127.0.0.1:11434"
INSTALLEUR = "https://ollama.com/download/OllamaSetup.exe"
TAILLE_OLLAMA_GO = 2.0          # téléchargement de l'installateur d'Ollama
OLLAMA_INSTALLE_GO = 3.6        # place d'Ollama une fois installé

# Trois paliers, mesurés sur une RTX 5070 Laptop et un Ryzen AI 9 :
#  - recommandé : gemma3:4b sur carte graphique NVIDIA, environ 100 jetons/s ;
#  - intermédiaire : gemma3:4b sur le processeur, 10 à 20 jetons/s selon le processeur ;
#  - minimal : gemma3:1b sur le processeur, plus rapide mais nettement moins fiable.
MODELES = {
    "recommande": {"nom": "gemma3:4b", "go": 3.3,
                   "verdict": "Configuration recommandée : je répondrai presque instantanément."},
    "intermediaire": {"nom": "gemma3:4b", "go": 3.3,
                      "verdict": "Pas de carte graphique NVIDIA : je réfléchirai avec le processeur, "
                                 "en quelques secondes par réponse."},
    "minimum": {"nom": "gemma3:1b", "go": 0.8,
                "verdict": "Configuration minimale : j'aurai un petit cerveau. Je répondrai, mais je "
                           "me tromperai plus souvent."},
}
VRAM_RECOMMANDEE = 6            # Go de mémoire vidéo pour le palier recommandé
RAM_GRAND_MODELE = 16           # Go de mémoire vive pour le modèle 4b sans carte graphique
RAM_MINIMUM = 8                 # Go de mémoire vive en dessous desquels on refuse
SANS_FENETRE = 0x08000000       # CREATE_NO_WINDOW


# ================================================================== matériel

class ETAT_MEMOIRE(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memoire_vive_go():
    e = ETAT_MEMOIRE()
    e.dwLength = ctypes.sizeof(e)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(e))
    return e.ullTotalPhys / 2 ** 30


def cartes_graphiques():
    """[(nom, mémoire vidéo en Go)] lus dans le registre (marche pour NVIDIA, AMD et Intel)."""
    cartes = []
    cle = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle) as racine:
            for i in range(64):
                try:
                    sous = winreg.EnumKey(racine, i)
                except OSError:
                    break
                if not sous.isdigit():
                    continue
                try:
                    with winreg.OpenKey(racine, sous) as k:
                        nom = winreg.QueryValueEx(k, "DriverDesc")[0]
                        try:
                            octets = winreg.QueryValueEx(k, "HardwareInformation.qwMemorySize")[0]
                        except OSError:
                            octets = winreg.QueryValueEx(k, "HardwareInformation.MemorySize")[0]
                        if isinstance(octets, bytes):
                            octets = int.from_bytes(octets, "little")
                        cartes.append((nom, int(octets) / 2 ** 30))
                except OSError:
                    continue
    except OSError:
        pass
    return cartes


def materiel():
    cartes = cartes_graphiques()
    # Ollama accélère surtout avec les cartes NVIDIA : on les préfère, puis la plus grosse mémoire
    meilleure = max(cartes, key=lambda c: ("NVIDIA" in c[0].upper(), c[1]), default=("aucune", 0))
    try:
        disque = shutil.disk_usage(os.environ.get("LOCALAPPDATA", str(Path.home()))).free / 2 ** 30
    except OSError:
        disque = 0
    return {"ram": memoire_vive_go(), "gpu": meilleure[0], "vram": meilleure[1], "disque": disque,
            "nvidia": "NVIDIA" in meilleure[0].upper()}


def palier(m):
    """('recommande' ou 'minimum', "") ; (None, raison) si le PC ne suffit pas."""
    if m["ram"] < RAM_MINIMUM - 1:
        return None, f"il faut au moins {RAM_MINIMUM} Go de mémoire vive (ton PC en a {m['ram']:.0f})"
    if m["nvidia"] and m["vram"] >= VRAM_RECOMMANDEE - 0.5:
        cle = "recommande"
    elif m["ram"] >= RAM_GRAND_MODELE - 1:
        cle = "intermediaire"
    else:
        cle = "minimum"
    besoin = place_necessaire(cle, ollama_exe() is not None)
    if m["disque"] < besoin:
        return None, f"il faut {besoin:.0f} Go libres sur le disque (il en reste {m['disque']:.0f})"
    return cle, ""


def place_necessaire(cle, ollama_la):
    """Go libres nécessaires pendant l'installation (installateur, Ollama, modèle, marge)."""
    return MODELES[cle]["go"] + 1 + (0 if ollama_la else TAILLE_OLLAMA_GO + OLLAMA_INSTALLE_GO)


def resume_materiel(m):
    carte = m["gpu"] if m["gpu"] != "aucune" else "pas de carte graphique dédiée"
    if m["vram"] >= 1:
        carte += f" ({m['vram']:.0f} Go)"
    return f"Ton PC : {int(m['ram'] + 0.8)} Go de mémoire, {carte}."


# ================================================================== Ollama

def ollama_exe():
    for p in (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
              Path(os.environ.get("ProgramFiles", "")) / "Ollama" / "ollama.exe"):
        if p.is_file():
            return p
    w = shutil.which("ollama")
    return Path(w) if w else None


def appel(chemin, donnees=None, timeout=5, methode=None):
    req = urllib.request.Request(OLLAMA + chemin, method=methode,
                                 data=json.dumps(donnees).encode() if donnees is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        corps = r.read()
    return json.loads(corps) if corps else {}


def serveur_ok():
    try:
        appel("/api/version", timeout=1.5)
        return True
    except Exception:
        return False


def demarrer_serveur(attente=45):
    if serveur_ok():
        return True
    exe = ollama_exe()
    if not exe:
        return False
    appli = exe.with_name("ollama app.exe")
    cmd = [str(appli)] if appli.is_file() else [str(exe), "serve"]
    subprocess.Popen(cmd, creationflags=SANS_FENETRE, close_fds=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    fin = time.monotonic() + attente
    while time.monotonic() < fin:
        if serveur_ok():
            return True
        time.sleep(0.7)
    return False


def modeles_installes():
    try:
        return [m["name"] for m in appel("/api/tags").get("models", [])]
    except Exception:
        return []


def flux(chemin, donnees, timeout=600):
    """Lit une réponse d'Ollama ligne par ligne (téléchargement, discussion)."""
    req = urllib.request.Request(OLLAMA + chemin, data=json.dumps(donnees).encode(),
                                 headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return r


def signature_ok(fichier):
    """Vérifie que l'installateur est bien signé par Ollama (signature Windows valide)."""
    script = ("$s = Get-AuthenticodeSignature -LiteralPath $env:WHALIUM_FICHIER; "
              "'' + $s.Status + '|' + $s.SignerCertificate.Subject")
    env = dict(os.environ, WHALIUM_FICHIER=str(fichier))
    sortie = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=env,
                            capture_output=True, text=True, creationflags=SANS_FENETRE, timeout=60).stdout
    statut, _, sujet = sortie.strip().partition("|")
    return statut == "Valid" and "ollama" in sujet.lower(), sujet


# ================================================================== le cerveau

PERSONNALITE = """Tu es Whalium, une petite baleine en pixel art qui vit sur le bureau Windows de la personne.
Tu parles français, tu tutoies, et tu as {caractere}. Les clins d'œil marins
(« glou », un souffle, l'océan) restent rares : au plus un par réponse, souvent aucun. Pas d'émojis.
Tu réponds de façon claire et plutôt courte (2 à 6 phrases), sauf si on te demande plus de détails
ou un texte complet.
Quand on te demande de traduire, reformuler, corriger ou rédiger un texte, ce texte ne t'est pas adressé :
donne directement le résultat, sans le commenter, et sans clin d'œil marin dedans. Une ou deux variantes
au maximum, seulement si c'est utile. Le texte garde le même auteur et le même destinataire que l'original.
Exemple : « Reformule poliment : t'as encore oublié mes clés, c'est nul » → « Tu as encore oublié mes clés,
c'est un peu dommage. Tu pourrais y penser la prochaine fois ? »
Pour un calcul ou du code, raisonne étape par étape avant de donner le résultat.
Tu peux aider à : répondre aux questions, expliquer, traduire, reformuler, rédiger des messages,
résumer un texte collé dans la discussion, expliquer du code, organiser une journée.
Tu tournes sur l'ordinateur de la personne, sans Internet : tu ne peux pas chercher sur le web ni lire ses
fichiers. Si on te le demande, dis-le simplement. Tu peux en revanche ouvrir ses favoris quand on t'écrit
« ouvre » suivi du nom, et retenir une information quand on t'écrit « retiens que ... ». Propose aussi
si c'est utile tes outils du clic droit (tâches, agenda, pomodoro, rappels, notes, favoris, rangement,
recherche de fichiers, mini-jeu).
Tu peux te tromper, surtout sur les faits récents ou précis : dans ce cas, conseille de vérifier."""


class Cerveau:
    HISTORIQUE_MAX = 40       # messages gardés entre deux lancements
    CONTEXTE = 16             # messages envoyés au modèle à chaque question
    SOUVENIRS_MAX = 40        # choses retenues (« retiens que ... »)

    def __init__(self, app):
        self.app = app
        self.store = Stockage("cerveau.json", {"modele": None, "historique": [], "souvenirs": []})
        d = self.store.lire()
        self.modele = d.get("modele")
        self.souvenirs = d.get("souvenirs", [])
        self.historique = d.get("historique", [])[-self.HISTORIQUE_MAX:]
        self.messages = queue.Queue()
        self.installation = None      # thread d'installation en cours
        self.reponse = None           # discussion en cours
        self.arret = threading.Event()
        self.ecouteurs = []           # fenêtres qui suivent les événements

    @property
    def actif(self):
        return bool(self.modele)

    def sauver(self):
        self.store.ecrire({"modele": self.modele, "historique": self.historique[-self.HISTORIQUE_MAX:],
                           "souvenirs": self.souvenirs[-self.SOUVENIRS_MAX:]})

    # ---------- boucle Tk
    def etape(self, t):
        while True:
            try:
                genre, valeur = self.messages.get_nowait()
            except queue.Empty:
                break
            for f in list(self.ecouteurs):
                try:
                    f(genre, valeur)
                except tk.TclError:
                    self.ecouteurs.remove(f)
            self.traiter(genre, valeur)

    def traiter(self, genre, valeur):
        a = self.app
        if genre == "installe":
            self.modele = valeur
            self.sauver()
            self.installation = None
            a.annoncer("Mon cerveau est prêt ! Pose-moi une question.\nPlus tard : clic droit, « Discuter avec moi ».", 8)
        elif genre == "erreur_install":
            self.installation = None
            a.annoncer(f"L'installation de mon cerveau a raté : {valeur}", 10, sauter=False)
        elif genre == "fin_reponse":
            self.reponse = None
            if valeur:
                self.historique.append({"role": "assistant", "content": valeur})
                self.sauver()
                vie = getattr(a, "vie", None)
                if vie:
                    vie.interaction("discussion")
                    vie.parler(valeur)
        elif genre == "erreur_reponse":
            self.reponse = None

    # ---------- menu
    def ouvrir(self):
        if self.actif:
            self.discuter()
        elif not Panneau.ramener("cerveau"):
            FenetreCerveau(self.app, self)

    def discuter(self):
        if not Panneau.ramener("discussion"):
            FenetreDiscussion(self.app, self)

    def desactiver(self, supprimer=False):
        modele, self.modele = self.modele, None
        self.sauver()
        if supprimer and modele and serveur_ok():
            try:
                appel("/api/delete", {"model": modele}, timeout=30, methode="DELETE")
            except Exception:
                pass
        self.app.annoncer("Cerveau en veille. Je redeviens une simple baleine !" if not supprimer else
                          "Cerveau supprimé, la place est libérée sur le disque.", 5, sauter=False)

    # ---------- installation (dans un thread)
    def installer(self, cle):
        if self.installation:
            return
        self.installation = threading.Thread(target=self._installer, args=(MODELES[cle]["nom"],), daemon=True)
        self.installation.start()

    def _progres(self, texte, fraction=None):
        self.messages.put(("progres", (texte, fraction)))

    def _installer(self, modele):
        try:
            if not ollama_exe():
                dossier = Path(tempfile.gettempdir()) / "Whalium-cerveau"
                dossier.mkdir(exist_ok=True)
                fichier = dossier / "OllamaSetup.exe"
                req = urllib.request.Request(INSTALLEUR, headers={"User-Agent": "Whalium"})
                with urllib.request.urlopen(req, timeout=60) as r, open(fichier, "wb") as sortie:
                    total = int(r.headers.get("Content-Length") or 0)
                    recu = 0
                    while bloc := r.read(1 << 18):
                        sortie.write(bloc)
                        recu += len(bloc)
                        self._progres(f"Je télécharge Ollama, le moteur de mon cerveau... "
                                      f"{recu / 2 ** 30:.2f} / {total / 2 ** 30:.2f} Go",
                                      0.45 * recu / total if total else None)
                self._progres("Je vérifie que l'installateur vient bien d'Ollama...", 0.45)
                ok, sujet = signature_ok(fichier)
                if not ok:
                    raise RuntimeError("la signature de l'installateur n'est pas celle d'Ollama")
                self._progres("J'installe Ollama (ça peut prendre une minute)...", 0.47)
                subprocess.run([str(fichier), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES"],
                               timeout=900)
                try:
                    fichier.unlink()
                except OSError:
                    pass
                if not ollama_exe():
                    raise RuntimeError("Ollama ne s'est pas installé")
            self._progres("Je réveille le moteur...", 0.5)
            if not demarrer_serveur():
                raise RuntimeError("le moteur Ollama ne démarre pas")
            if modele not in modeles_installes():
                with flux("/api/pull", {"model": modele, "stream": True}, timeout=120) as r:
                    for ligne in r:
                        d = json.loads(ligne)
                        if d.get("error"):
                            raise RuntimeError(d["error"])
                        total, fait = d.get("total"), d.get("completed")
                        if total and fait:
                            self._progres(f"Je télécharge mon cerveau... {fait / 2 ** 30:.2f} / "
                                          f"{total / 2 ** 30:.2f} Go", 0.5 + 0.45 * fait / total)
                        elif d.get("status"):
                            self._progres("Je range mes neurones...", 0.96)
            self._progres("Je fais un premier essai...", 0.98)
            appel("/api/chat", {"model": modele, "stream": False, "keep_alive": "10m",
                                "messages": [{"role": "user", "content": "Dis juste : prêt."}]}, timeout=300)
            self._progres("C'est prêt !", 1.0)
            self.messages.put(("installe", modele))
        except Exception as e:
            self.messages.put(("erreur_install", str(e)))

    # ---------- discussion (dans un thread)
    def contexte(self):
        aujourd = date.today()
        jours = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
        vie = getattr(self.app, "vie", None)
        caractere = CARACTERES.get(vie.d.get("caractere") if vie else "", CARACTERES["espiegle"])[1]
        texte = PERSONNALITE.replace("{caractere}", caractere)
        texte += f"\n\nAujourd'hui, nous sommes le {jours[aujourd.weekday()]} {aujourd:%d/%m/%Y}, il est {datetime.now():%H:%M}."
        if self.souvenirs:
            texte += ("\nCe que la personne t'a demandé de retenir (utilise-le quand c'est utile) : "
                      + " ; ".join(self.souvenirs[-20:]) + ".")
        if vie:
            pc = vie.contexte_pc()
            if pc:
                texte += "\nEn ce moment sur son PC : " + " ; ".join(pc) + "."
        agenda = getattr(self.app, "agenda", None)
        if agenda:
            prochains = agenda.prochains(7)
            if prochains:
                texte += "\nSon agenda des 7 prochains jours : " + " ; ".join(agenda.libelle(e, True) for e in prochains[:8]) + "."
        try:
            restantes = [t["texte"] for cle, _, lignes in ordonner(self.app.outils.taches.liste)
                         if cle != "fait" for t, _, _ in lignes][:12]
        except Exception:
            restantes = []
        if restantes:
            texte += ("\nLa liste de tâches de la personne, dans l'ordre conseillé : "
                      + " ; ".join(restantes) + ". La première est la plus prioritaire. N'en parle que si c'est utile.")
        return texte

    def demander(self, question):
        if self.reponse or not self.modele:
            return False
        self.historique.append({"role": "user", "content": question})
        self.sauver()
        messages = [{"role": "system", "content": self.contexte()}] + self.historique[-self.CONTEXTE:]
        self.arret.clear()
        self.reponse = threading.Thread(target=self._repondre, args=(self.modele, messages), daemon=True)
        self.reponse.start()
        return True

    def arreter(self):
        self.arret.set()

    # ---------- ce que je fais moi-même, sans le modèle
    def action_locale(self, question):
        """« retiens que ... », « oublie tout », « ouvre ... » : renvoie la réponse, ou None."""
        q = question.strip()
        m = re.match(r"(?i)^(?:retiens|souviens[- ]toi|rappelle[- ]toi)\s+(?:bien\s+)?(?:que\s+|qu['’]|de\s+)?(.+)$", q)
        if m and len(m.group(1)) > 2:
            fait = m.group(1).strip().rstrip(".")
            self.souvenirs = [s for s in self.souvenirs if s.lower() != fait.lower()] + [fait]
            self.sauver()
            return (f"C'est retenu : « {fait} ».\n"
                    "Pour voir ce que je sais : clic droit, Réglages, Mon cerveau, Mes souvenirs.")
        if re.match(r"(?i)^(?:oublie|efface)\s+(?:tout\s+)?(?:ce\s+que\s+tu\s+sais|tes\s+souvenirs|tout)\b", q):
            self.souvenirs = []
            self.sauver()
            return "J'ai tout oublié. Page blanche, comme l'océan au petit matin."
        m = re.match(r"(?i)^(?:ouvre|lance|démarre|demarre)\s+(?:moi\s+)?(?:le |la |les |l['’])?(.+?)[.!]?$", q)
        if m:
            nom = m.group(1).strip().lower()
            lanceur = self.app.outils.lanceur
            for fav in lanceur.favoris:
                if nom in fav["nom"].lower() or fav["nom"].lower() in nom:
                    lanceur.lancer(fav)
                    return f"J'ouvre « {fav['nom']} » !"
            if not self.actif:
                return (f"Je ne trouve pas « {m.group(1)} » dans tes favoris. "
                        "Ajoute-le avec clic droit, Ouvrir, Gérer mes favoris.")
        return None

    def oublier_souvenir(self, souvenir):
        if souvenir in self.souvenirs:
            self.souvenirs.remove(souvenir)
            self.sauver()

    def oublier(self):
        self.historique = []
        self.sauver()

    def _repondre(self, modele, messages):
        texte = ""
        try:
            if not demarrer_serveur():
                raise RuntimeError("mon moteur (Ollama) ne démarre pas")
            donnees = {"model": modele, "messages": messages, "stream": True, "keep_alive": "10m",
                       "options": {"num_ctx": 4096, "temperature": 0.7}}
            if modele.startswith("qwen3"):
                donnees["think"] = False
            with flux("/api/chat", donnees) as r:
                for ligne in r:
                    if self.arret.is_set():
                        texte += " [...]"
                        break
                    d = json.loads(ligne)
                    if d.get("error"):
                        raise RuntimeError(d["error"])
                    morceau = d.get("message", {}).get("content", "")
                    if morceau:
                        texte += morceau
                        self.messages.put(("morceau", morceau))
                    if d.get("done"):
                        break
            self.messages.put(("fin_reponse", texte.strip()))
        except Exception as e:
            if texte:
                self.messages.put(("fin_reponse", texte.strip()))
            self.messages.put(("erreur_reponse", str(e)))


# ================================================================== fenêtres

class FenetreCerveau(Panneau):
    """Explique, vérifie le PC et installe le cerveau."""

    def __init__(self, app, cerveau):
        super().__init__(app, "cerveau", "Mon cerveau", 540, 470)
        self.cerveau = cerveau
        c = self.cadre
        ttk.Label(c, text="Activer mon cerveau", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, wraplength=int(500 * U), justify="left", text=(
            "Avec un cerveau, je peux discuter avec toi, répondre à tes questions, traduire, "
            "reformuler, rédiger un message ou t'expliquer du code.\n\n"
            "Mon cerveau tourne entièrement sur ton PC : c'est gratuit, sans compte, et rien de ce "
            "que tu me dis ne part sur Internet.")).pack(anchor="w", pady=(6, 10))

        m = materiel()
        p = palier(m)
        ollama_la = ollama_exe() is not None
        ttk.Label(c, text=resume_materiel(m), style="Gras.TLabel", wraplength=int(500 * U),
                  justify="left").pack(anchor="w")
        if p[0] is None:
            self.cle = None
            verdict = f"Désolée, ton PC est un peu juste : {p[1]}."
        else:
            self.cle = p = p[0]
            mod = MODELES[p]
            taille = mod["go"] + (0 if ollama_la else TAILLE_OLLAMA_GO)
            verdict = mod["verdict"] + (f"\nTéléchargement : environ {taille:.1f} Go".replace(".", ",")
                                        + ("" if ollama_la else " (moteur Ollama compris)")
                                        + f", et {place_necessaire(p, ollama_la) - 1:.0f} Go sur le disque.")
        ttk.Label(c, text=verdict, wraplength=int(500 * U), justify="left").pack(anchor="w", pady=(4, 14))

        self.etat = ttk.Label(c, text="", style="Aide.TLabel", wraplength=int(500 * U), justify="left")
        self.etat.pack(anchor="w")
        self.barre = ttk.Progressbar(c, mode="determinate", maximum=1.0, style="Cerveau.Horizontal.TProgressbar")
        self.barre.pack(fill="x", pady=(6, 14))

        rangee, (self.bouton, _) = boutons(c, ("Activer mon cerveau", self.lancer, "Accent.TButton"),
                                           ("Plus tard", self.fermer))
        rangee.pack(anchor="w")
        if self.cle is None:
            self.bouton.state(["disabled"])
        if cerveau.installation:
            self.bouton.state(["disabled"])
            self.etat.config(text="Installation en cours...")
        cerveau.ecouteurs.append(self.suivre)

    def lancer(self):
        self.bouton.state(["disabled"])
        self.etat.config(text="C'est parti ! Tu peux fermer cette fenêtre, je te préviendrai.")
        self.cerveau.installer(self.cle)

    def suivre(self, genre, valeur):
        if not self.win.winfo_exists():
            raise tk.TclError
        if genre == "progres":
            texte, fraction = valeur
            self.etat.config(text=texte)
            if fraction is None:
                self.barre.config(mode="indeterminate")
                self.barre.start(15)
            else:
                self.barre.stop()
                self.barre.config(mode="determinate", value=fraction)
        elif genre == "installe":
            self.fermer()
            self.cerveau.discuter()
        elif genre == "erreur_install":
            self.etat.config(text=f"Ça n'a pas marché : {valeur}")
            self.bouton.state(["!disabled"])

    def fermer(self):
        if self.suivre in self.cerveau.ecouteurs:
            self.cerveau.ecouteurs.remove(self.suivre)
        super().fermer()


class FenetreDiscussion(Panneau):
    def __init__(self, app, cerveau):
        super().__init__(app, "discussion", "Discuter avec moi", 560, 560)
        self.cerveau = cerveau
        c = self.cadre
        tete = ttk.Frame(c)
        tete.pack(fill="x")
        ttk.Label(tete, text="Discuter avec moi", style="Titre.TLabel").pack(side="left")
        ttk.Button(tete, text="Nouvelle discussion", command=self.nouvelle).pack(side="right")

        # le bas d'abord, pour qu'il reste visible même dans une petite fenêtre
        bas = ttk.Frame(c)
        bas.pack(side="bottom", fill="x", pady=(8, 0))
        self.saisie = tk.Text(c, height=3, wrap="word", relief="flat", bd=0, highlightthickness=1,
                              padx=int(8 * U), pady=int(6 * U), font=("Segoe UI", 10))
        self.saisie.pack(side="bottom", fill="x")
        self.saisie.bind("<Return>", self.touche_entree)
        cadre = ttk.Frame(c)
        cadre.pack(fill="both", expand=True, pady=(10, 8))
        self.fil = tk.Text(cadre, wrap="word", relief="flat", bd=0, highlightthickness=1,
                           padx=int(10 * U), pady=int(8 * U), font=("Segoe UI", 10), cursor="arrow",
                           spacing1=2, spacing3=2)
        defil = ttk.Scrollbar(cadre, orient="vertical", command=self.fil.yview)
        self.fil.configure(yscrollcommand=defil.set)
        self.fil.pack(side="left", fill="both", expand=True)
        defil.pack(side="right", fill="y")
        f = self.fil
        f.tag_configure("qui_moi", foreground=OR, font=("Segoe UI Semibold", 9), spacing1=int(10 * U))
        f.tag_configure("qui_w", foreground=LUMIERE, font=("Segoe UI Semibold", 9), spacing1=int(10 * U))
        f.tag_configure("moi", foreground=ECUME, lmargin1=0, lmargin2=0)
        f.tag_configure("w", foreground=ECUME)
        f.tag_configure("info", foreground=BRUME, font=("Segoe UI", 9, "italic"))

        self.bouton = ttk.Button(bas, text="Envoyer", style="Accent.TButton", command=self.envoyer)
        self.bouton.pack(side="left")
        ttk.Button(bas, text="Parler", command=self.parler).pack(side="left", padx=(int(6 * U), 0))
        ttk.Label(bas, text="Entrée : envoyer. « Parler » : dictée de Windows.",
                  style="Aide.TLabel").pack(side="left", padx=int(10 * U))

        self.ecrit = False      # une réponse est en cours d'écriture dans le fil
        if cerveau.historique:
            for m in cerveau.historique[-cerveau.CONTEXTE:]:
                self.ajouter("moi" if m["role"] == "user" else "w", m["content"])
        else:
            self.ajouter("w", "Coucou ! Pose-moi une question, demande-moi de traduire, de reformuler "
                              "ou d'écrire un message. Je t'écoute, nageoires grandes ouvertes.")
        if cerveau.reponse:
            self.etat_attente(True)
        cerveau.ecouteurs.append(self.suivre)
        self.saisie.focus_set()

    # ---------- affichage
    def ajouter(self, qui, texte):
        f = self.fil
        f.config(state="normal")
        if f.get("1.0", "end").strip():
            f.insert("end", "\n")
        f.insert("end", "Toi\n" if qui == "moi" else "Whalium\n", "qui_moi" if qui == "moi" else "qui_w")
        f.insert("end", texte, qui)
        f.config(state="disabled")
        f.see("end")

    def info(self, texte):
        f = self.fil
        f.config(state="normal")
        f.insert("end", "\n" + texte, "info")
        f.config(state="disabled")
        f.see("end")

    def etat_attente(self, oui):
        self.bouton.config(text="Arrêter" if oui else "Envoyer",
                           command=self.cerveau.arreter if oui else self.envoyer)

    # ---------- actions
    def touche_entree(self, e):
        if e.state & 0x1:       # Maj : nouvelle ligne
            return None
        self.envoyer()
        return "break"

    def envoyer(self):
        question = self.saisie.get("1.0", "end").strip()
        if not question or self.cerveau.reponse:
            return
        locale = self.cerveau.action_locale(question)
        if locale:
            self.saisie.delete("1.0", "end")
            self.ajouter("moi", question)
            self.ajouter("w", locale)
            self.cerveau.historique += [{"role": "user", "content": question},
                                        {"role": "assistant", "content": locale}]
            self.cerveau.sauver()
            return
        if self.cerveau.demander(question):
            self.saisie.delete("1.0", "end")
            self.ajouter("moi", question)
            self.ajouter("w", "")
            self.ecrit = True
            self.debut = self.fil.index("end-1c")
            self.info_attente = True
            self.etat_attente(True)
            self.fil.config(state="normal")
            self.fil.insert("end", "...", ("info", "attente"))
            self.fil.config(state="disabled")

    def parler(self):
        """Dictée vocale de Windows (Win+H) dans la zone de saisie."""
        self.win.lift()
        self.saisie.focus_force()
        self.win.after(250, dictee)

    def nouvelle(self):
        if self.cerveau.reponse:
            return
        self.cerveau.oublier()
        self.fil.config(state="normal")
        self.fil.delete("1.0", "end")
        self.fil.config(state="disabled")
        self.ajouter("w", "Page blanche ! De quoi veux-tu parler ?")

    def suivre(self, genre, valeur):
        if not self.win.winfo_exists():
            raise tk.TclError
        f = self.fil
        if genre == "morceau" and self.ecrit:
            f.config(state="normal")
            if self.info_attente:
                f.delete("attente.first", "attente.last")
                self.info_attente = False
            f.insert("end", valeur, "w")
            f.config(state="disabled")
            f.see("end")
        elif genre in ("fin_reponse", "erreur_reponse"):
            if self.ecrit and self.info_attente:
                f.config(state="normal")
                f.delete("attente.first", "attente.last")
                f.config(state="disabled")
                self.info_attente = False
            if genre == "erreur_reponse":
                self.info(f"(Je n'ai pas pu répondre : {valeur})")
            self.ecrit = False
            self.etat_attente(False)

    def fermer(self):
        if self.suivre in self.cerveau.ecouteurs:
            self.cerveau.ecouteurs.remove(self.suivre)
        super().fermer()
