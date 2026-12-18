# -*- coding: utf-8 -*-
"""
Versions et mises à jour de Whalium.

Whalium regarde la dernière version publiée sur GitHub (Releases). S'il y en a une plus récente,
la baleine le dit ; un clic sur sa bulle télécharge la nouvelle version, vérifie son empreinte,
remplace Whalium.exe et redémarre. Les données (tâches, notes...) ne sont pas touchées.
"""

import hashlib
import json
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import whalium_systeme as systeme

VERSION = "1.0.0"
DEPOT = "NS-t0/whalium"       # dépôt GitHub où sont publiées les versions
NOM_FICHIER = "Whalium.exe"
ENTETES = {"User-Agent": "Whalium-mise-a-jour", "Accept": "application/vnd.github+json"}


def api():
    return f"https://api.github.com/repos/{DEPOT}/releases/latest"


def site():
    if not DEPOT:
        return None
    proprietaire, nom = DEPOT.split("/")
    return f"https://{proprietaire.lower()}.github.io/{nom}/"


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "")[:3]) or (0,)


def ancien_fichier():
    return Path(sys.executable).with_name("Whalium.old.exe")


def nettoyer_ancien():
    """Supprime l'ancienne version laissée par la dernière mise à jour."""
    if systeme.FIGE:
        try:
            ancien_fichier().unlink(missing_ok=True)
        except OSError:
            pass


def lire_release(data):
    tag = data.get("tag_name", "")
    asset = next((a for a in data.get("assets", []) if a.get("name") == NOM_FICHIER), None)
    corps = data.get("body") or ""
    sha = re.search(r"sha256[:\s`]+([0-9a-fA-F]{64})", corps)
    notes = next((l.strip(" -*#") for l in corps.splitlines()
                  if l.strip(" -*#") and "sha256" not in l.lower()), "")
    return {"version": tag.lstrip("vV"), "url": asset["browser_download_url"] if asset else None,
            "sha": sha[1].lower() if sha else None, "notes": notes[:140], "page": data.get("html_url")}


class MiseAJour:
    INTERVALLE = 6 * 3600         # vérifie toutes les 6 heures
    PREMIERE = 30                 # et 30 secondes après le lancement

    def __init__(self, app):
        self.app = app
        self.messages = queue.Queue()
        self.prochaine = time.monotonic() + self.PREMIERE
        self.dispo = None
        self.en_cours = False
        self.manuel = False
        nettoyer_ancien()

    # ---------- boucle (appelée par la baleine à chaque image)
    def etape(self, t):
        if t >= self.prochaine and not self.en_cours:
            nettoyer_ancien()
            self.verifier()
        while True:
            try:
                genre, valeur = self.messages.get_nowait()
            except queue.Empty:
                break
            self.traiter(genre, valeur)

    def verifier(self, manuel=False):
        self.prochaine = time.monotonic() + self.INTERVALLE
        self.manuel = manuel
        if not DEPOT:
            if manuel:
                self.app.annoncer("Les mises à jour ne sont pas encore branchées sur un site.", 4, sauter=False)
            return
        threading.Thread(target=self._verifier, daemon=True).start()

    def _verifier(self):
        try:
            req = urllib.request.Request(api(), headers=ENTETES)
            with urllib.request.urlopen(req, timeout=15) as r:
                self.messages.put(("info", lire_release(json.load(r))))
        except Exception as e:
            self.messages.put(("erreur_verif", str(e)))

    # ---------- réponses
    def traiter(self, genre, valeur):
        a = self.app
        if genre == "info":
            if version_tuple(valeur["version"]) > version_tuple(VERSION):
                nouvelle = not self.dispo or self.dispo["version"] != valeur["version"]
                self.dispo = valeur
                if nouvelle or self.manuel:
                    texte = f"Nouvelle version {valeur['version']} disponible !"
                    if valeur["notes"]:
                        texte += f"\n{valeur['notes']}"
                    texte += "\n\nClique sur cette bulle pour me mettre à jour."
                    a.annoncer(texte, 45, action=self.installer)
            elif self.manuel:
                a.annoncer(f"Tu as déjà la dernière version ({VERSION}). Je suis à jour !", 4, sauter=False)
        elif genre == "erreur_verif":
            if self.manuel:
                a.annoncer("Je n'arrive pas à vérifier les mises à jour. Pas d'Internet ?", 5, sauter=False)
        elif genre == "telecharge":
            self.remplacer(valeur)
        elif genre == "erreur_tel":
            self.en_cours = False
            a.annoncer(f"Le téléchargement de la mise à jour a raté : {valeur}\nOn réessaiera plus tard.", 8,
                       sauter=False)

    # ---------- installation
    def installer(self):
        if not self.dispo or self.en_cours:
            return
        if not systeme.FIGE or not self.dispo["url"]:
            lien = site() or self.dispo["page"]
            if lien:
                os.startfile(lien)
            self.app.annoncer("J'ouvre la page de téléchargement de la nouvelle version.", 4, sauter=False)
            return
        self.en_cours = True
        self.app.annoncer("Je télécharge ma nouvelle version... Ne me ferme pas !", 60, sauter=False)
        threading.Thread(target=self._telecharger, args=(dict(self.dispo),), daemon=True).start()

    def _telecharger(self, info):
        try:
            dossier = Path(tempfile.gettempdir()) / "Whalium-maj"
            dossier.mkdir(exist_ok=True)
            fichier = dossier / NOM_FICHIER
            req = urllib.request.Request(info["url"], headers={"User-Agent": ENTETES["User-Agent"]})
            empreinte = hashlib.sha256()
            with urllib.request.urlopen(req, timeout=180) as r, open(fichier, "wb") as sortie:
                while bloc := r.read(1 << 16):
                    empreinte.update(bloc)
                    sortie.write(bloc)
            with open(fichier, "rb") as f:
                if f.read(2) != b"MZ" or fichier.stat().st_size < 1_000_000:
                    raise ValueError("le fichier reçu n'est pas un programme valide")
            if info["sha"] and empreinte.hexdigest() != info["sha"]:
                raise ValueError("l'empreinte du fichier ne correspond pas (fichier abîmé ?)")
            self.messages.put(("telecharge", fichier))
        except Exception as e:
            self.messages.put(("erreur_tel", str(e)))

    def remplacer(self, nouveau):
        actuel = Path(sys.executable)
        ancien = ancien_fichier()
        try:
            ancien.unlink(missing_ok=True)
            os.replace(actuel, ancien)            # un programme en cours peut être renommé
            try:
                shutil.copy2(nouveau, actuel)
            except Exception:
                os.replace(ancien, actuel)        # on remet l'ancien en place
                raise
        except Exception as e:
            self.en_cours = False
            self.app.annoncer(f"Je n'ai pas pu me mettre à jour : {e}", 8, sauter=False)
            return
        try:
            Path(nouveau).unlink()
        except OSError:
            pass
        self.app.relancer(actuel)
