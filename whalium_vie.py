# -*- coding: utf-8 -*-
"""
La vie de Whalium : humeur, modes, voix, musique, expérience et niveaux, journée,
réactions au PC (jeux en plein écran, musique, fenêtre active) et contrôles de Windows.
"""

import ctypes
import json
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from datetime import date, datetime, timedelta
from pathlib import Path

from whalium_coeur import ACCESSOIRES, DECORS
from whalium_outils import Stockage, ordonner

SANS_FENETRE = 0x08000000
u32 = ctypes.windll.user32

MODES = {
    "normal": "Normale",
    "discret": "Discrète (je parle peu)",
    "bavard": "Bavarde (je parle souvent)",
    "concentre": "Concentrée (je ne dérange pas)",
}
CARACTERES = {
    "espiegle": ("Espiègle", "un ton chaleureux et un peu espiègle"),
    "calme": ("Calme et douce", "un ton calme, doux et posé"),
    "enthousiaste": ("Très enthousiaste", "un ton très enthousiaste et encourageant"),
    "pince": ("Pince-sans-rire", "un humour pince-sans-rire, sobre et malicieux"),
}


# ================================================================== voix et musique

def chemin_script():
    """whalium_ecoute.ps1, à côté du code ou dans l'exe (PyInstaller)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "whalium_ecoute.ps1"


class Ecoute:
    """Un processus PowerShell compagnon : voix française (hors ligne) et musique en cours."""

    def __init__(self):
        self.proc = None
        self.reponses = queue.Queue()
        self.verrou = threading.Lock()
        self.indispo = False

    def _lancer(self):
        if self.proc and self.proc.poll() is None:
            return True
        if self.indispo or not chemin_script().is_file():
            return False
        try:
            self.proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                 "-File", str(chemin_script())],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=SANS_FENETRE, encoding="utf-8", bufsize=1)
        except OSError:
            self.indispo = True
            return False
        threading.Thread(target=self._lire, args=(self.proc,), daemon=True).start()
        return True

    def _lire(self, proc):
        for ligne in proc.stdout:
            self.reponses.put(ligne.strip())

    def envoyer(self, ordre):
        with self.verrou:
            if not self._lancer():
                return False
            try:
                self.proc.stdin.write(ordre.replace("\n", " ") + "\n")
                self.proc.stdin.flush()
                return True
            except OSError:
                self.proc = None
                return False

    def dire(self, texte):
        texte = re.sub(r"[^\w\s,.;:!?'’«»()\-%/éèêëàâäîïôöùûüçÉÈÀÇ]", " ", texte)
        texte = texte.replace("*", " ")
        if texte.strip():
            self.envoyer("DIRE " + texte.strip())

    def taire(self):
        if self.proc and self.proc.poll() is None:
            self.envoyer("TAIRE")

    def musique(self, delai=4):
        """Interroge la musique en cours (à appeler dans un thread)."""
        while not self.reponses.empty():
            self.reponses.get_nowait()
        if not self.envoyer("MUSIQUE"):
            return None
        try:
            return json.loads(self.reponses.get(timeout=delai))
        except Exception:
            return None

    def fermer(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write("FIN\n")
                self.proc.stdin.flush()
            except OSError:
                pass


# ================================================================== fenêtres de Windows

class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class INFO_ECRAN(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]


def fenetre_active():
    """(titre, classe, nom du programme, plein écran ?) de la fenêtre au premier plan."""
    hwnd = u32.GetForegroundWindow()
    if not hwnd:
        return "", "", "", False
    titre = ctypes.create_unicode_buffer(512)
    u32.GetWindowTextW(hwnd, titre, 512)
    classe = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(hwnd, classe, 256)
    pid = wintypes.DWORD()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    programme = ""
    try:
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid.value)   # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            if ctypes.windll.kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                programme = Path(buf.value).name.lower()
            ctypes.windll.kernel32.CloseHandle(h)
    except Exception:
        pass
    plein = False
    if classe.value not in ("Progman", "WorkerW", "Shell_TrayWnd") and pid.value != os.getpid():
        r = RECT()
        u32.GetWindowRect(hwnd, ctypes.byref(r))
        ecran = u32.MonitorFromWindow(hwnd, 2)
        info = INFO_ECRAN()
        info.cbSize = ctypes.sizeof(info)
        if u32.GetMonitorInfoW(ecran, ctypes.byref(info)):
            m = info.rcMonitor
            plein = r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    return titre.value, classe.value, programme, plein


# Ce que Whalium peut dire en voyant certaines applis (une fois de temps en temps)
APPLIS = [
    (("code.exe", "devenv.exe", "pycharm", "idea64.exe", "sublime_text.exe", "notepad++.exe"),
     "code", ["Tu codes ? Si tu bloques, colle-moi ton code dans « Discuter avec moi ».",
              "Une erreur bizarre ? Mon cerveau aime bien les énigmes de code."]),
    (("winword.exe", "soffice.bin", "wordpad.exe"),
     "texte", ["Tu écris ? Je peux t'aider à reformuler un passage, clic droit puis « Discuter avec moi ».",
               "Un document en cours ! Pense à enregistrer de temps en temps."]),
    (("outlook.exe", "thunderbird.exe", "olk.exe"),
     "mail", ["Un mail délicat à écrire ? Je peux t'en proposer une version."]),
    (("excel.exe",), "tableur", ["Des tableaux ! Je préfère les tableaux de corail, mais je compatis."]),
    (("discord.exe", "whatsapp.exe", "teams.exe", "ms-teams.exe", "slack.exe"),
     "discussion", ["Dis bonjour de ma part !"]),
]


# ================================================================== contrôles de Windows

def touche(vk):
    u32.keybd_event(vk, 0, 0, 0)
    u32.keybd_event(vk, 0, 2, 0)


def volume_plus():
    for _ in range(3):
        touche(0xAF)


def volume_moins():
    for _ in range(3):
        touche(0xAE)


def couper_son():
    touche(0xAD)


def verrouiller():
    u32.LockWorkStation()


def ecran_veille():
    u32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)     # HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, éteint


def vider_corbeille():
    """Vide la corbeille (Windows demande lui-même confirmation). Renvoie True si c'est fait."""
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0) in (0, -2147418113)


def dictee():
    """Ouvre la saisie vocale de Windows (Win+H) dans le champ actif."""
    u32.keybd_event(0x5B, 0, 0, 0)
    touche(0x48)
    u32.keybd_event(0x5B, 0, 2, 0)


# ================================================================== expérience et niveaux

def seuil(niveau):
    """Expérience totale pour atteindre ce niveau : 40, 120, 240, 400, 600..."""
    return 20 * niveau * (niveau - 1)


GAINS = {"caresse": 1, "tache": 10, "pomodoro": 15, "discussion": 2, "jeu": 0, "bonjour": 5, "note": 2}
PLAFONDS = {"caresse": 20, "discussion": 20, "note": 10}       # par jour


class Vie:
    def __init__(self, app):
        self.app = app
        self.store = Stockage("vie.json", {
            "xp": 0, "humeur": 70, "tenue": [], "decor": [], "mode": "normal", "caractere": "espiegle",
            "voix": False, "voir_fenetre": False, "reactions_pc": True, "jour": "", "gains_jour": {},
            "dernier_bonjour": "", "dernier_bilan": "", "meilleur_jeu": 0, "stats_jour": {}})
        self.d = self.store.lire()
        self.ecoute = Ecoute()
        self.musique = None             # dernière info musique
        self.titre_musique = None
        self.cache_plein_ecran = False
        self.derniere_interaction = time.monotonic()
        self.prochaine_humeur = time.monotonic() + 600
        self.prochain_pc = time.monotonic() + 3
        self.prochaine_musique = time.monotonic() + 8
        self.prochaine_appli = time.monotonic() + 120
        self.prochaine_journee = time.monotonic() + 20
        self.prochain_oubli = time.monotonic() + 3 * 3600
        self.prochaine_routine = time.monotonic() + 60
        self.applis_vues = {}
        self.messages = queue.Queue()
        self.nouveau_jour()

    def sauver(self):
        self.store.ecrire(self.d)

    # ---------- niveaux
    @property
    def niveau(self):
        n = 1
        while self.d["xp"] >= seuil(n + 1):
            n += 1
        return n

    def nouveau_jour(self):
        auj = date.today().isoformat()
        if self.d["jour"] != auj:
            self.d["jour"], self.d["gains_jour"], self.d["stats_jour"] = auj, {}, {}
            self.sauver()

    def gagner(self, raison, points=None):
        self.nouveau_jour()
        points = GAINS.get(raison, 0) if points is None else points
        deja = self.d["gains_jour"].get(raison, 0)
        if raison in PLAFONDS:
            points = max(0, min(points, PLAFONDS[raison] - deja))
        self.d["gains_jour"][raison] = deja + points
        self.d["stats_jour"][raison] = self.d["stats_jour"].get(raison, 0) + 1
        if points <= 0:
            self.sauver()
            return
        avant = self.niveau
        self.d["xp"] += points
        self.sauver()
        if self.niveau > avant:
            self.monter_niveau(self.niveau)

    def debloques(self, niveau):
        objets = [v["nom"] for v in ACCESSOIRES.values() if v["niveau"] == niveau]
        objets += [v["nom"] for v in DECORS.values() if v["niveau"] == niveau]
        return objets

    def monter_niveau(self, n):
        objets = self.debloques(n)
        texte = f"Niveau {n} ! Je grandis, glou !"
        if objets:
            texte += "\nDébloqué : " + ", ".join(objets) + ".\nClic droit, Ma garde-robe."
        self.app.annoncer(texte, 10)
        self.app.inonder(silencieux=True) if n % 3 == 0 else None
        self.humeur(+10)

    def progression(self):
        n = self.niveau
        return n, self.d["xp"] - seuil(n), seuil(n + 1) - seuil(n)

    def porter(self, nom):
        place = ACCESSOIRES[nom]["place"]
        tenue = [t for t in self.d["tenue"] if t in ACCESSOIRES and ACCESSOIRES[t]["place"] != place]
        if nom not in self.d["tenue"]:
            tenue.append(nom)
        self.d["tenue"] = tenue
        self.sauver()

    def enlever(self, place):
        self.d["tenue"] = [t for t in self.d["tenue"] if ACCESSOIRES.get(t, {}).get("place") != place]
        self.sauver()

    def basculer_decor(self, nom):
        dec = self.d["decor"]
        self.d["decor"] = [x for x in dec if x != nom] if nom in dec else dec + [nom]
        self.sauver()

    def tenue(self):
        n = self.niveau
        return tuple(t for t in self.d["tenue"] if ACCESSOIRES.get(t, {}).get("niveau", 99) <= n)

    def decor(self):
        n = self.niveau
        return tuple(x for x in self.d["decor"] if DECORS.get(x, {}).get("niveau", 99) <= n)

    # ---------- humeur
    def humeur(self, delta=0):
        if delta:
            self.d["humeur"] = max(0, min(100, self.d["humeur"] + delta))
            self.sauver()
        return self.d["humeur"]

    def interaction(self, raison=None, humeur=2):
        self.derniere_interaction = time.monotonic()
        self.humeur(humeur)
        if raison:
            self.gagner(raison)

    def expression_repos(self):
        """Expression au repos selon l'humeur et l'heure."""
        h = self.d["humeur"]
        if h < 30:
            return "triste"
        if h >= 90:
            return "content"
        return None

    # ---------- modes
    @property
    def mode(self):
        return self.d.get("mode", "normal")

    def bavardage_permis(self):
        return self.mode in ("normal", "bavard") and not self.cache_plein_ecran

    def proba_bavardage(self):
        return {"bavard": 0.8, "normal": 0.5}.get(self.mode, 0.0)

    def parler(self, texte):
        if self.d.get("voix"):
            self.ecoute.dire(texte)

    # ---------- journée
    def taches_ouvertes(self):
        return [(t, jours) for cle, _, lignes in ordonner(self.app.outils.taches.liste)
                if cle != "fait" for t, _, jours in lignes]

    def oubliees(self):
        return [t for t, jours in self.taches_ouvertes() if jours is not None and jours < 0]

    def bonjour(self):
        h = datetime.now().hour
        salut = "Bonjour" if 5 <= h < 18 else "Bonsoir"
        lignes = [f"{salut} ! Contente de te revoir."]
        ouvertes = self.taches_ouvertes()
        if ouvertes:
            urgentes = sum(1 for t, j in ouvertes if j is not None and j <= 0 or t.get("urgent"))
            lignes.append(f"{len(ouvertes)} tâche{'s' if len(ouvertes) > 1 else ''} à faire"
                          + (f", dont {urgentes} pour aujourd'hui" if urgentes else "") + ".")
            lignes.append(f"Je te conseille de commencer par « {ouvertes[0][0]['texte']} ».")
        agenda = getattr(self.app, "agenda", None)
        if agenda:
            evts = agenda.du_jour(date.today())
            if evts:
                lignes.append("Aujourd'hui : " + ", ".join(agenda.libelle(e) for e in evts[:3]) + ".")
        oubli = self.oubliees()
        if oubli:
            lignes.append(f"Petit oubli ? « {oubli[0]['texte']} » était prévu avant aujourd'hui.")
        return "\n".join(lignes)

    def bilan(self):
        s = self.d.get("stats_jour", {})
        faites, pomos = s.get("tache", 0), s.get("pomodoro", 0)
        if not faites and not pomos:
            return None
        morceaux = []
        if faites:
            morceaux.append(f"{faites} tâche{'s' if faites > 1 else ''} terminée{'s' if faites > 1 else ''}")
        if pomos:
            morceaux.append(f"{pomos} pomodoro{'s' if pomos > 1 else ''}")
        n, xp, total = self.progression()
        return (f"Bilan du jour : {' et '.join(morceaux)}. Bravo !\n"
                f"Je suis niveau {n} ({xp}/{total} vers le suivant). Repose-toi bien ce soir.")

    # ---------- boucle (appelée à chaque image)
    def etape(self, t):
        a = self.app
        while True:
            try:
                genre, valeur = self.messages.get_nowait()
            except queue.Empty:
                break
            if genre == "musique":
                self.sur_musique(valeur)

        if t > self.prochaine_journee:
            self.prochaine_journee = t + 600
            self.nouveau_jour()
            auj = date.today().isoformat()
            h = datetime.now().hour
            if self.d["dernier_bonjour"] != auj and h >= 5:
                self.d["dernier_bonjour"] = auj
                self.sauver()
                self.gagner("bonjour")
                a.annoncer(self.bonjour(), 14)
            elif h >= 18 and self.d["dernier_bilan"] != auj:
                texte = self.bilan()
                if texte:
                    self.d["dernier_bilan"] = auj
                    self.sauver()
                    a.annoncer(texte, 12)

        if t > self.prochain_oubli:
            self.prochain_oubli = t + 3 * 3600
            oubli = self.oubliees()
            if oubli and self.mode != "concentre":
                a.annoncer(f"Tu n'aurais pas oublié « {oubli[0]['texte']} » ? "
                           "Elle était prévue avant aujourd'hui.", 8)

        if t > self.prochaine_routine:
            self.prochaine_routine = t + 300
            self.routine(datetime.now())

        if t > self.prochaine_humeur:
            self.prochaine_humeur = t + 1800
            if t - self.derniere_interaction > 1800:
                self.humeur(-4)
                if self.d["humeur"] < 30 and self.bavardage_permis() and random.random() < 0.5:
                    a.annoncer(random.choice(["Tu m'as un peu oubliée...", "Une petite caresse ? Glou...",
                                              "Je m'ennuie dans ma flaque."]), 5, sauter=False)

        if self.d.get("reactions_pc", True) and t > self.prochain_pc:
            self.prochain_pc = t + 2
            titre, classe, prog, plein = fenetre_active()
            if plein != self.cache_plein_ecran:
                self.cache_plein_ecran = plein
                a.plein_ecran(plein)
            if t > self.prochaine_appli and not plein:
                self.prochaine_appli = t + 60
                self.reagir_appli(prog, titre)

        if self.d.get("reactions_pc", True) and t > self.prochaine_musique:
            self.prochaine_musique = t + 6
            threading.Thread(target=lambda: self.messages.put(("musique", self.ecoute.musique())),
                             daemon=True).start()

    # Petites habitudes de la journée : une fois par jour chacune, si je peux parler.
    ROUTINE = [
        ("midi", 12, 14, ["C'est l'heure de manger ! Moi, ce sera du krill.",
                          "Pause déjeuner ? Ton cerveau a besoin de carburant."]),
        ("gouter", 16, 17, ["L'heure du goûter ! Un verre d'eau aussi, ça compte."]),
        ("nuit", 23, 24, ["Il se fait tard... Tu devrais penser à dormir.",
                          "Il est plus de 23 h. Même les baleines dorment, tu sais."]),
    ]

    def routine(self, maintenant):
        if not self.bavardage_permis() or self.mode == "discret":
            return
        faites = self.d.setdefault("routine", {})
        auj = maintenant.date().isoformat()
        for cle, debut, fin, phrases in self.ROUTINE:
            if debut <= maintenant.hour < fin and faites.get(cle) != auj:
                faites[cle] = auj
                self.sauver()
                self.app.annoncer(random.choice(phrases), 6, sauter=cle != "nuit")
                if cle == "nuit":
                    self.app.dormir()
                return

    def reagir_appli(self, prog, titre):
        if not self.bavardage_permis() or random.random() > self.proba_bavardage():
            return
        for progs, cle, phrases in APPLIS:
            if any(p in prog for p in progs):
                derniere = self.applis_vues.get(cle, -1e9)
                if time.monotonic() - derniere > 3 * 3600:
                    self.applis_vues[cle] = time.monotonic()
                    self.app.annoncer(random.choice(phrases), 6, sauter=False)
                return

    def sur_musique(self, info):
        if not info or not info.get("dispo", True):
            self.musique = None
            return
        avant = self.musique
        self.musique = info if info.get("joue") else None
        if self.musique:
            titre = (info.get("titre") or "").strip()
            nouveau = titre and titre != self.titre_musique
            self.titre_musique = titre or self.titre_musique
            if nouveau and self.bavardage_permis() and (avant is None or random.random() < 0.3):
                artiste = info.get("artiste") or ""
                court = titre if len(titre) < 50 else titre[:47] + "..."
                self.app.annoncer(random.choice([
                    f"Oh, « {court} » ! Je danse.",
                    f"J'adore ce morceau{' de ' + artiste if artiste and len(artiste) < 30 else ''} !",
                    "De la musique ! Mes nageoires bougent toutes seules.",
                ]), 4, sauter=False)

    def contexte_pc(self):
        """Ce que le cerveau peut savoir de l'instant (seulement si on l'a autorisé)."""
        morceaux = []
        if self.musique and self.musique.get("titre"):
            morceaux.append(f"musique en cours : « {self.musique['titre']} »"
                            + (f" de {self.musique['artiste']}" if self.musique.get("artiste") else ""))
        if self.d.get("voir_fenetre"):
            titre, _, prog, _ = fenetre_active()
            if titre:
                morceaux.append(f"fenêtre ouverte : « {titre} » ({prog})")
        return morceaux
