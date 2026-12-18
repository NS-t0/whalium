# Whalium

Une petite baleine en pixel art qui nage sur ton bureau Windows.

Elle trie tes tâches, lance des pomodoros, te rappelle des choses, prend des notes, ouvre tes favoris,
range ton dossier Téléchargements et surveille la batterie. En option, elle a un cerveau : une IA locale (Ollama) pour discuter, traduire ou rédiger, sans compte et sans rien envoyer sur Internet. Elle sait aussi inonder ton écran
et le fissurer d'un coup de queue (pour de faux).

**Télécharger :** voir la page [Releases](../../releases/latest), ou le site du projet.

## Lancer depuis le code

Il faut Python 3 avec Tkinter.

```powershell
pythonw whalium.pyw
```

| Fichier | Rôle |
|---|---|
| `whalium.pyw` | la baleine : déplacements, menu, humeur |
| `whalium_coeur.py` | sprite, couleurs, bulle, inondation, fissures |
| `whalium_outils.py` | tâches, pomodoro, rappels, notes, infos PC, favoris, rangement |
| `whalium_systeme.py` | installation, raccourcis, démarrage avec Windows |
| `whalium_maj.py` | numéro de version et mises à jour |
| `whalium_cerveau.py` | le cerveau : IA locale via Ollama, choix du modèle selon le PC, discussion, souvenirs |
| `whalium_dialogues.py` | toutes ses phrases et la fenêtre « Ses dialogues » pour les réécrire |
| `whalium_vie.py` | humeur, modes, garde-robe, journée, réactions au PC (musique, plein écran), contrôles de Windows |
| `whalium_extras.py` | agenda, recherche de fichiers, mini-jeu, garde-robe, personnalité, souvenirs |
| `whalium_ecoute.ps1` | voix française et musique en cours, via Windows (inclus dans l'exe) |
| `docs/` | le site (GitHub Pages) |

Les données de chaque personne (tâches, notes, réglages) restent sur son PC, dans `Documents\Whalium`.

## Publier une nouvelle version

```powershell
powershell -ExecutionPolicy Bypass -File .\publier_version.ps1 -Version 1.1.0 -Notes "Ce qui change"
```

Le script fabrique `Whalium.exe`, l'envoie sur GitHub avec son empreinte SHA-256,
et toutes les baleines installées proposent la mise à jour.
