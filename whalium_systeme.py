# -*- coding: utf-8 -*-
"""
Whalium comme application Windows : installation, raccourcis, démarrage automatique,
une seule baleine à la fois.

Le démarrage automatique utilise la même entrée que le Gestionnaire des tâches
(onglet « Applications de démarrage ») : on peut le régler d'un côté ou de l'autre.
"""

import ctypes
import os
import shutil
import subprocess
import sys
import tkinter as tk
import winreg
from pathlib import Path
from tkinter import messagebox, ttk

from whalium_coeur import U
from whalium_outils import Panneau, dossier_connu

NOM = "Whalium"
FIGE = getattr(sys, "frozen", False)          # True quand on tourne depuis Whalium.exe
CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
CLE_APPROUVE = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
BUREAU = dossier_connu("B4BFCC3A-DB2C-424C-B029-7FE99A87C641", Path.home() / "Desktop")
MENU_DEMARRER = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
DOSSIER_INSTALL = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / NOM
EXE_INSTALLE = DOSSIER_INSTALL / f"{NOM}.exe"
SANS_FENETRE = 0x08000000

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
_kernel32.CreateEventW.restype = ctypes.c_void_p
_kernel32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.OpenEventW.restype = ctypes.c_void_p
_kernel32.OpenEventW.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.SetEvent.argtypes = [ctypes.c_void_p]
_kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
_kernel32.WaitForSingleObject.restype = ctypes.c_ulong
SIGNAL = "Local\\Whalium-coucou"
_verrou = None
_signal = None


# ------------------------------------------------------------------ une seule baleine
def prendre_verrou():
    """False si Whalium tourne déjà."""
    global _verrou
    _verrou = _kernel32.CreateMutexW(None, False, "Local\\Whalium-baleine-de-bureau")
    return ctypes.get_last_error() != 183   # ERROR_ALREADY_EXISTS


def lacher_verrou():
    global _verrou
    if _verrou:
        _kernel32.CloseHandle(_verrou)
        _verrou = None


def ecouter_signal():
    """La baleine en place écoute si quelqu'un relance Whalium."""
    global _signal
    _signal = _kernel32.CreateEventW(None, False, False, SIGNAL)


def signal_recu():
    return bool(_signal) and _kernel32.WaitForSingleObject(_signal, 0) == 0


def appeler_baleine():
    """Whalium tourne déjà : on lui fait signe au lieu d'ouvrir une seconde baleine."""
    h = _kernel32.OpenEventW(0x0002, False, SIGNAL)   # EVENT_MODIFY_STATE
    if h:
        _kernel32.SetEvent(h)
        _kernel32.CloseHandle(h)


# ------------------------------------------------------------------ comment lancer Whalium
def programme_actuel():
    """Le fichier qui lance Whalium : l'exe, ou le script .pyw."""
    return Path(sys.executable).resolve() if FIGE else Path(sys.argv[0]).resolve()


def commande(exe=None):
    """(cible, arguments, dossier de travail, icône) pour un raccourci ou le démarrage."""
    if exe or FIGE:
        exe = Path(exe or sys.executable).resolve()
        return exe, "", exe.parent, exe
    script = Path(sys.argv[0]).resolve()
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    icone = script.with_name("whalium.ico")
    return pythonw, f'"{script}"', script.parent, icone if icone.exists() else pythonw


def ligne_commande(exe=None):
    cible, args, _, _ = commande(exe)
    return f'"{cible}" {args}'.strip()


# ------------------------------------------------------------------ démarrage avec Windows
def _lire(cle, nom):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle) as k:
            return winreg.QueryValueEx(k, nom)[0]
    except OSError:
        return None


def demarrage_actif():
    if _lire(CLE_RUN, NOM) is None:
        return False
    etat = _lire(CLE_APPROUVE, NOM)        # écrit par le Gestionnaire des tâches
    return not (isinstance(etat, bytes) and etat and etat[0] % 2 == 1)


def regler_demarrage(actif, exe=None):
    if actif:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as k:
            winreg.SetValueEx(k, NOM, 0, winreg.REG_SZ, ligne_commande(exe))
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_APPROUVE) as k:
                winreg.SetValueEx(k, NOM, 0, winreg.REG_BINARY, bytes([2] + [0] * 11))
        except OSError:
            pass
    else:
        for cle in (CLE_RUN, CLE_APPROUVE):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.DeleteValue(k, NOM)
            except OSError:
                pass


def actualiser_demarrage():
    """Si Whalium a été déplacé, le démarrage automatique pointe vers le bon fichier."""
    valeur = _lire(CLE_RUN, NOM)
    if valeur is not None and valeur != ligne_commande():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLE_RUN) as k:
            winreg.SetValueEx(k, NOM, 0, winreg.REG_SZ, ligne_commande())


# ------------------------------------------------------------------ raccourcis
def creer_raccourci(dossier, exe=None):
    cible, args, travail, icone = commande(exe)
    lnk = Path(dossier) / f"{NOM}.lnk"
    lnk.parent.mkdir(parents=True, exist_ok=True)
    script = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:W_LNK);"
              "$s.TargetPath=$env:W_CIBLE;$s.Arguments=$env:W_ARGS;"
              "$s.WorkingDirectory=$env:W_DOSSIER;$s.IconLocation=$env:W_ICONE;"
              "$s.Description='Whalium, la baleine de bureau';$s.Save()")
    env = dict(os.environ, W_LNK=str(lnk), W_CIBLE=str(cible), W_ARGS=args,
               W_DOSSIER=str(travail), W_ICONE=str(icone))
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                   env=env, check=True, creationflags=SANS_FENETRE, timeout=60)
    return lnk


def montrer_fichier():
    subprocess.Popen(["explorer", f"/select,{programme_actuel()}"])


# ------------------------------------------------------------------ installation
def peut_installer():
    return FIGE and programme_actuel().parent != DOSSIER_INSTALL.resolve()


def installer():
    """Copie Whalium.exe dans le dossier des programmes de l'utilisateur."""
    DOSSIER_INSTALL.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sys.executable, EXE_INSTALLE)
    return EXE_INSTALLE


class FenetreAccueil(Panneau):
    """Premier lancement : installer, raccourcis, démarrage automatique."""

    def __init__(self, app):
        super().__init__(app, "accueil", "Bienvenue", 500, 420)
        c = self.cadre
        ttk.Label(c, text="Bienvenue dans l'océan !", style="Titre.TLabel").pack(anchor="w")
        ttk.Label(c, wraplength=int(450 * U), justify="left", text=(
            "Je suis Whalium, ta baleine de bureau. Clique-moi pour me faire sauter, "
            "et fais un clic droit pour mes outils : tâches, pomodoro, rappels, notes...")).pack(
            anchor="w", pady=(6, 12))
        self.choix = {}
        options = []
        if peut_installer():
            options.append(("installer", "Installer Whalium sur ce PC (recommandé)"))
        options += [("bureau", "Créer un raccourci sur le bureau"),
                    ("menu", "Ajouter Whalium au menu Démarrer"),
                    ("demarrage", "Me lancer au démarrage de Windows")]
        for cle, texte in options:
            v = tk.BooleanVar(value=True)
            ttk.Checkbutton(c, text=texte, variable=v).pack(anchor="w", pady=2)
            self.choix[cle] = v
        ttk.Label(c, style="Aide.TLabel", wraplength=int(450 * U), justify="left", text=(
            "Tu pourras changer ça plus tard : clic droit sur moi, puis Réglages. "
            "Le démarrage automatique se règle aussi dans le Gestionnaire des tâches, "
            "onglet « Applications de démarrage ».")).pack(anchor="w", pady=(12, 12))
        f = ttk.Frame(c)
        f.pack(anchor="w")
        ttk.Button(f, text="C'est parti !", style="Accent.TButton", command=self.valider).pack(side="left")
        ttk.Button(f, text="Plus tard", command=self.plus_tard).pack(side="left", padx=int(6 * U))

    def plus_tard(self):
        self.app.marquer_accueil()
        self.fermer()

    def valider(self):
        voulu = {k: v.get() for k, v in self.choix.items()}
        exe = None
        erreurs = []
        if voulu.get("installer"):
            try:
                exe = installer()
            except OSError as e:
                erreurs.append(f"Installation : {e}")
        if voulu.get("bureau"):
            try:
                creer_raccourci(BUREAU, exe)
            except Exception as e:
                erreurs.append(f"Raccourci bureau : {e}")
        if voulu.get("menu"):
            try:
                creer_raccourci(MENU_DEMARRER, exe)
            except Exception as e:
                erreurs.append(f"Menu Démarrer : {e}")
        try:
            regler_demarrage(voulu.get("demarrage", False), exe)
        except OSError as e:
            erreurs.append(f"Démarrage automatique : {e}")
        self.app.marquer_accueil()
        if erreurs:
            messagebox.showwarning("Whalium", "Certaines choses n'ont pas marché :\n\n" + "\n".join(erreurs),
                                   parent=self.win)
        self.fermer()
        if exe is not None and exe.exists():
            self.app.relancer(exe)       # on continue depuis la copie installée
        else:
            self.app.annoncer("Tout est prêt ! Je suis chez moi, maintenant.", 4)
