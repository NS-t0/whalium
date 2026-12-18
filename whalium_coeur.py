# -*- coding: utf-8 -*-
"""Le cœur de Whalium : écran, sprite, bulle de dialogue et effets (inondation, fissures)."""

import ctypes
import math
import random
import time
import tkinter as tk
import tkinter.font as tkfont

# ------------------------------------------------------------------ réglages
TAILLE = 4                # taille d'un "pixel" du sprite (avant mise à l'échelle)
RAPPEL_MINUTES = 45       # intervalle entre deux rappels de pause
VITESSE = 1.4             # vitesse de nage
IMAGES_PAR_SECONDE = 30
DUREE_INONDATION = 14     # secondes, montée et descente comprises
HAUTEUR_INONDATION = 0.45 # part de l'écran recouverte au maximum
DUREE_FISSURES = 7        # secondes avant que les fissures disparaissent

# ------------------------------------------------------------------ écran
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
try:
    DPI = ctypes.windll.user32.GetDpiForSystem()
except Exception:
    DPI = 96
U = DPI / 96
S = max(2, round(TAILLE * U))
GW, GH = 24, 20           # taille du sprite en "pixels"
W, H = GW * S, GH * S
CLE = "#ff00fe"           # couleur rendue transparente


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


def zone_de_travail(root):
    """Écran principal sans la barre des tâches."""
    r = RECT()
    try:
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):
            return r.left, r.top, r.right, r.bottom
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - int(48 * U)


def fenetre_fantome(win):
    """Rend une fenêtre transparente aux clics et absente d'Alt+Tab."""
    win.update_idletasks()
    try:
        u32 = ctypes.windll.user32
        hwnd = u32.GetAncestor(win.winfo_id(), 2)
        style = u32.GetWindowLongW(hwnd, -20)
        # WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        u32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x80 | 0x08000000)
    except Exception:
        pass


def calque_plein_ecran(root, alpha):
    w = tk.Toplevel(root)
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    w.attributes("-transparentcolor", CLE)
    w.attributes("-alpha", alpha)
    w.config(bg=CLE)
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    w.geometry(f"{sw}x{sh}+0+0")
    c = tk.Canvas(w, width=sw, height=sh, bg=CLE, highlightthickness=0, bd=0)
    c.pack()
    fenetre_fantome(w)
    return w, c, sw, sh


# ------------------------------------------------------------------ sprite
PALETTE = {
    "B": "#3D7CC9",  # corps
    "D": "#1F4F8A",  # contour
    "L": "#CDEBFA",  # ventre
    "K": "#10233A",  # yeux, bouche
    "W": "#FFFFFF",  # éclat de l'œil
    "P": "#F4A3B5",  # joue
    "A": "#4FB3E8",  # eau
    "E": "#2C8AD0",  # eau profonde
    "a": "#CFF1FF",  # écume
    "S": "#9AD9F8",  # jet d'eau
    "Y": "#FFFFFF",  # cœur d'une étincelle
    "G": "#FFE680",  # branches d'une étincelle
    # accessoires et décor
    "N": "#1B1B24",  # noir
    "R": "#D23B3B",  # rouge
    "O": "#F39C34",  # orange
    "V": "#3BAA5C",  # vert algue
    "T": "#F7EDD5",  # crème
    "M": "#7A4A22",  # bois
    "U": "#F2C230",  # or
}

# Couleurs de la baleine : (nom affiché, remplacements dans la palette).
COULEURS = {
    "bleu": ("Bleu", {}),
    "rose": ("Rose", {"B": "#F28DB5", "D": "#B04A78", "L": "#FFE1EE", "P": "#E0567F"}),
    "vert": ("Vert", {"B": "#4CB87A", "D": "#22704A", "L": "#D3F2DF"}),
    "rouge": ("Rouge", {"B": "#E0524F", "D": "#8E2829", "L": "#FBD9D5", "P": "#FFB0A8"}),
    "jaune": ("Jaune", {"B": "#F2C94C", "D": "#A87C14", "L": "#FFF4C9", "P": "#F59E8B"}),
    "violet": ("Violet", {"B": "#9B6BD3", "D": "#57318E", "L": "#E9DBFA"}),
    "dore": ("Doré avec étincelles", {"B": "#D29A1A", "D": "#6E4A05", "L": "#FFE39A", "P": "#F2A07B",
                                      "H": "#FFF1B8"}),
}

# Reflet métallique permanent sur le dos de la baleine dorée.
REFLET_DORE = [(7, 12), (7, 13), (7, 14), (8, 10), (8, 11)]

# Étincelles de la baleine dorée : 4 étapes qui s'enchaînent pour scintiller.
ETINCELLES = [
    [(2, 3), (9, 1), (8, 16), (4, 21)],
    [(1, 9), (3, 22), (12, 9), (5, 6)],
    [(4, 1), (6, 23), (10, 14), (1, 11)],
    [(0, 21), (11, 1), (9, 8), (3, 7)],
]


def ajouter_etincelles(lignes, etape):
    g = [list(l) for l in lignes]
    for r, c in ETINCELLES[etape % len(ETINCELLES)]:
        if g[r][c] == ".":                      # dans le vide : petite croix
            g[r][c] = "Y"
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                rr, cc = r + dr, c + dc
                if 0 <= rr < len(g) and 0 <= cc < len(g[0]) and g[rr][cc] == ".":
                    g[rr][cc] = "G"
        elif g[r][c] in "BL":                   # sur le corps : reflet
            g[r][c] = "Y"
    return ["".join(l) for l in g]

# Baleine tournée vers la droite (lignes 0 à 4 : place pour le jet d'eau).
BALEINE = ["." * 24] * 5 + [
    "." + "DD" + "." * 10 + "D" * 6 + "." * 5,
    "DBBD" + "." * 7 + "DD" + "B" * 6 + "DD" + "." * 3,
    "DBBBD" + "." * 4 + "DD" + "B" * 10 + "D" + "..",
    ".DBBBD." + "DD" + "B" * 13 + "D" + ".",
    ".." + "D" + "B" * 16 + "KW" + "BB" + "D",
    "..." + "D" + "B" * 15 + "KK" + "BB" + "D",
    "..." + "D" + "B" * 14 + "PP" + "B" + "K" + "B" + "D",
    "...." + "D" + "BB" + "L" * 15 + "B" + "D",
    "....." + "D" + "L" * 16 + "D" + ".",
    "......" + "D" * 16 + "..",
]
assert len(BALEINE) == 15 and all(len(l) == GW for l in BALEINE)

POSES = {
    "base": {},
    "cligne": {(9, 19): "B", (9, 20): "B"},
    "content": {(10, 19): "B", (10, 20): "B", (11, 20): "K", (11, 21): "K"},
    "surpris": {(8, 19): "W", (8, 20): "K", (9, 19): "K", (9, 20): "K",
                (11, 21): "K", (12, 21): "K"},
    # œil tombant, bouche en coin et petite larme
    "triste": {(9, 19): "B", (9, 20): "B", (11, 21): "B", (11, 20): "K", (12, 19): "S"},
    # regarde en l'air, bouche de côté
    "pense": {(8, 19): "K", (8, 20): "W", (9, 20): "K", (10, 19): "B", (10, 20): "B",
              (11, 21): "B", (11, 20): "K"},
}

# Accessoires (débloqués avec les niveaux). « place » : un seul accessoire par place.
ACCESSOIRES = {
    "bonnet": {"nom": "Bonnet rouge", "niveau": 2, "place": "tete", "pixels": {
        **{(5, c): "T" for c in range(15, 21)}, **{(4, c): "R" for c in range(15, 21)},
        **{(3, c): "R" for c in range(16, 20)}, (2, 17): "T", (2, 18): "T"}},
    "lunettes": {"nom": "Lunettes de soleil", "niveau": 3, "place": "visage", "pixels": {
        **{(8, c): "N" for c in range(18, 22)}, **{(9, c): "N" for c in range(18, 22)},
        (8, 19): "W", (8, 17): "N"}},
    "noeud": {"nom": "Nœud papillon", "niveau": 4, "place": "cou", "pixels": {
        (11, 14): "R", (12, 14): "R", (13, 14): "R", (12, 15): "R", (12, 16): "M",
        (12, 17): "R", (11, 18): "R", (12, 18): "R", (13, 18): "R"}},
    "pirate": {"nom": "Chapeau de pirate", "niveau": 5, "place": "tete", "pixels": {
        **{(5, c): "N" for c in range(14, 22)}, **{(4, c): "N" for c in range(15, 21)},
        **{(3, c): "N" for c in range(16, 20)}, (4, 17): "W", (4, 18): "W"}},
    "couronne": {"nom": "Couronne", "niveau": 7, "place": "tete", "pixels": {
        **{(5, c): "U" for c in range(15, 21)}, (4, 15): "U", (4, 17): "R", (4, 18): "U", (4, 20): "U",
        (3, 15): "U", (3, 18): "U", (3, 20): "U", (4, 16): "U", (4, 19): "U"}},
}

# Décor de la flaque (débloqué aussi avec les niveaux). Les lignes 15 à 19 sont l'eau.
DECORS = {
    "algue": {"nom": "Algues", "niveau": 2, "pixels": {
        (17, 2): "V", (16, 2): "V", (15, 1): "V", (14, 2): "V", (13, 1): "V", (12, 1): "V",
        (16, 3): "V", (15, 3): "V"}},
    "etoile": {"nom": "Étoile de mer", "niveau": 4, "pixels": {
        (18, 19): "O", (18, 18): "O", (18, 20): "O", (17, 19): "O", (19, 19): "O"}},
    "poisson": {"nom": "Un poisson ami", "niveau": 6, "pixels": None},     # il nage (voir construire)
    "coffre": {"nom": "Coffre au trésor", "niveau": 8, "pixels": {
        **{(17, c): "M" for c in range(14, 18)}, **{(18, c): "M" for c in range(14, 18)},
        **{(16, c): "U" for c in range(14, 18)}, (17, 16): "U"}},
}


def poisson(phase):
    """Le petit poisson ami fait des allers-retours dans la flaque."""
    c = [6, 9, 12, 9][phase]
    return {(17, c): "O", (17, c + 1): "O", (17, c + 2): "K", (16, c): "O", (18, c): "O"}
QUEUE_BASSE = {(5, 1): ".", (5, 2): ".", (6, 0): ".", (6, 1): "D", (6, 2): "D"}
SOUFFLES = [
    {},
    {(3, 15): "S", (3, 17): "S", (4, 16): "S"},
    {(0, 13): "S", (0, 16): "S", (0, 19): "S",
     (1, 14): "S", (1, 15): "a", (1, 16): "S", (1, 17): "a", (1, 18): "S",
     (2, 15): "S", (2, 16): "S", (2, 17): "S", (3, 16): "S", (4, 16): "S"},
]


def eau(phase):
    """La flaque sous la baleine (5 lignes), avec des vagues qui bougent."""
    lignes = []
    for r in range(5):
        l = []
        bord = [0, 0, 1, 2, 4][r]
        for c in range(GW):
            if c < bord or c > GW - 1 - bord:
                l.append(".")
                continue
            crete = 0.9 + 0.9 * math.sin(c * 0.75 + phase * math.pi / 2)
            if r + 0.5 < crete:
                l.append(".")
            elif r < crete + 0.9:
                l.append("a")
            else:
                l.append("E" if r >= 3 else "A")
        lignes.append("".join(l))
    return lignes


EAUX = [eau(p) for p in range(4)]


def modif(lignes, changements):
    g = [list(l) for l in lignes]
    for (r, c), ch in changements.items():
        g[r][c] = ch
    return ["".join(l) for l in g]


def construire(expr, queue, souffle, phase, sens, couleur="bleu", etincelle=0, tenue=(), decor=()):
    palette = {**PALETTE, **COULEURS.get(couleur, COULEURS["bleu"])[1]}
    ch = dict(POSES[expr])
    if queue:
        ch.update(QUEUE_BASSE)
    ch.update(SOUFFLES[souffle])
    for nom in tenue:
        if nom in ACCESSOIRES:
            ch.update(ACCESSOIRES[nom]["pixels"])
    lignes = modif(BALEINE, ch) + EAUX[phase]
    deco = {}
    for nom in decor:
        if nom == "poisson":
            deco.update(poisson(phase))
        elif nom in DECORS:
            deco.update(DECORS[nom]["pixels"])
    if deco:
        lignes = modif(lignes, deco)
    if couleur == "dore":
        lignes = modif(lignes, {p: "H" for p in REFLET_DORE if lignes[p[0]][p[1]] == "B"})
        lignes = ajouter_etincelles(lignes, etincelle)
    if sens < 0:
        lignes = [l[::-1] for l in lignes]
    petite = tk.PhotoImage(width=GW, height=GH)
    for y, l in enumerate(lignes):
        for x, c in enumerate(l):
            if c != ".":
                petite.put(palette[c], to=(x, y, x + 1, y + 1))
    return petite.zoom(S)


# ------------------------------------------------------------------ textes
CARESSES = [
    "Pfffiou ! (c'est mon évent)",
    "Hihi, ça chatouille les nageoires !",
    "Glou glou !",
    "Encore, encore !",
    "Je suis une baleine de bureau. Espèce très rare.",
    "Tu veux voir un coup de queue ? Clic droit, puis Jouer !",
    "Bloup.",
]
BAVARDAGES = [
    "Il manque un peu d'eau sur ce bureau, non ?",
    "Je chante, mais tu n'entends que les basses.",
    "Ma flaque me suit partout. On est inséparables.",
    "Petite balade aquatique.",
    "Si je tombe de haut, ton écran risque de se fissurer. Je dis ça, je dis rien.",
    "Du krill... j'ai faim de krill.",
    "Tu as plein de choses à faire ? Clic droit, puis « Mes tâches » : je les trie pour toi.",
]
RAPPELS_PAUSE = [
    f"Petite pause ? Ça fait {RAPPEL_MINUTES} minutes que tu es sur l'écran.",
    "Pense à boire de l'eau ! Moi, j'en ai plein.",
    "Étire-toi un peu, ton dos te dira merci.",
    "Regarde au loin 20 secondes, comme une baleine qui scrute l'horizon.",
    "Et ta posture ? Redresse le dos !",
]
BRAVOS = [
    "Bravo ! Une de moins.",
    "Bien joué ! *souffle de joie*",
    "Tâche terminée ! Tu nages comme un chef.",
    "Et hop ! Au fond de l'océan, cette tâche.",
    "Splendide ! Je suis fière de toi.",
]


# ------------------------------------------------------------------ bulle
# Thème des abysses, partagé avec les fenêtres d'outils
ABYSSE = "#0B1F33"        # fond des fenêtres
FOSSE = "#12304D"         # champs, listes
COURANT = "#28557D"       # bordures
ECUME = "#E4F2FA"         # texte
BRUME = "#8FB0C8"         # texte secondaire
LUMIERE = "#5EE6D0"       # accent bioluminescent
OR = "#FFD36E"            # ce qui est cliquable / important

BULLE_FOND, BULLE_TEXTE, BULLE_LUEUR, BULLE_OR = "#0E2A44", ECUME, LUMIERE, OR
BULLE_HALO, BULLE_REFLET = "#1C4A63", "#7FA9C4"


def rect_arrondi(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Bulle:
    def __init__(self, root):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", CLE)
        self.win.config(bg=CLE)
        self.c = tk.Canvas(self.win, bg=CLE, highlightthickness=0, bd=0, cursor="hand2")
        self.c.pack()
        self.c.bind("<Button-1>", lambda e: self.clic())
        self.police = tkfont.Font(family="Segoe UI", size=10)
        self.police_aide = tkfont.Font(family="Segoe UI Semibold", size=9)
        self.taille = (1, 1)
        self.dx = 0
        self.fin = 0.0
        self.visible = False
        self.action = None          # ce qui se passe quand on clique sur la bulle
        self.win.withdraw()

    def clic(self):
        action, self.action = self.action, None
        self.cacher()
        if action:
            action()

    def dire(self, texte, secondes=4.0, action=None):
        """Bulle des abysses : fond bleu nuit, bord lumineux, et une traînée de
        bulles d'air qui descend vers la baleine. Cliquable : bord doré."""
        self.action = action
        c = self.c
        c.delete("all")
        pad, rayon, trait = round(12 * U), round(14 * U), max(2, round(2 * U))
        queue = round(32 * U)
        lueur = BULLE_OR if action else BULLE_LUEUR
        t = c.create_text(pad + trait, pad + trait, text=texte, anchor="nw",
                          width=round(250 * U), font=self.police, fill=BULLE_TEXTE, tags="texte")
        _, _, x2, y2 = c.bbox(t)
        if action:      # une invitation à cliquer, sous le texte
            y2 = c.bbox(c.create_text(pad + trait, y2 + round(5 * U), anchor="nw",
                                      text="▸ clique sur la bulle", font=self.police_aide,
                                      fill=BULLE_OR, tags="texte"))[3]
        w, h = max(x2, round(70 * U)) + pad + trait, y2 + pad + trait
        # halo doux autour, puis le corps de la bulle
        rect_arrondi(c, 0, 0, w, h, rayon + trait, fill=BULLE_HALO, outline="")
        rect_arrondi(c, trait, trait, w - trait, h - trait, rayon,
                     fill=BULLE_FOND, outline=lueur, width=trait)
        # reflet, comme sur une vraie bulle
        r = round(3 * U)
        c.create_oval(rayon, trait + 2 * r, rayon + 2 * r, trait + 4 * r, fill=BULLE_REFLET, outline="")
        # bulles d'air vers la baleine (repositionnées dans suivre)
        y = h
        for rb in (round(5 * U), round(3.5 * U), round(2.5 * U)):
            c.create_oval(-rb, y, rb, y + 2 * rb, outline=lueur, width=max(1, round(1.5 * U)),
                          fill=BULLE_FOND, tags="queue")
            y += 2 * rb + round(2 * U)
        c.tag_raise("texte")
        c.config(width=w, height=h + queue)
        self.taille = (w, h + queue)
        self.dx = 0
        self.fin = time.monotonic() + secondes
        if not self.visible:
            self.win.deiconify()
            self.visible = True
        self.win.lift()

    def cacher(self):
        self.fin = 0.0

    def suivre(self, cx, haut, zone):
        if not self.visible:
            return
        if time.monotonic() > self.fin:
            self.win.withdraw()
            self.visible = False
            return
        w, h = self.taille
        bx = int(min(max(cx - w / 2, zone[0]), zone[2] - w))
        by = int(max(haut - h + 4 * U, zone[1]))
        # la traînée de bulles pointe toujours vers la baleine, même si la bulle est décalée
        dx = int(min(max(cx - bx, 16 * U), w - 16 * U))
        if dx != self.dx:
            self.c.move("queue", dx - self.dx, 0)
            self.dx = dx
        self.win.geometry(f"{w}x{h}+{bx}+{by}")


# ------------------------------------------------------------------ inondation
class Inondation:
    """L'eau monte depuis le bas de l'écran, ondule, puis redescend."""

    def __init__(self, root, duree=None):
        self.duree = duree or DUREE_INONDATION
        self.win, self.c, self.sw, self.sh = calque_plein_ecran(root, 0.6)
        self.eau = self.c.create_polygon(0, 0, 0, 0, 0, 0, fill="#2F8FE0", outline="")
        self.ecume = self.c.create_line(0, 0, 1, 1, fill="#CFF1FF",
                                        width=max(2, round(4 * U)), smooth=True)
        self.bulles = []
        self.debut = time.monotonic()
        self.niveau = 0.0
        self.pas = max(8, round(24 * U))
        self.fini = False

    def surface(self, x, t):
        amp = min(1.0, self.niveau / (40 * U))
        vague = 9 * U * math.sin(x * 0.012 / U + t * 2.2) + 5 * U * math.sin(x * 0.031 / U - t * 3.1)
        return self.sh - self.niveau + vague * amp

    def etape(self, t):
        e = t - self.debut
        if e >= self.duree:
            self.fermer()
            return
        montee = descente = min(4.0, self.duree / 3)
        if e < montee:
            f = e / montee
        elif e > self.duree - descente:
            f = (self.duree - e) / descente
        else:
            f = 1.0
        f = f * f * (3 - 2 * f)
        self.niveau = self.sh * HAUTEUR_INONDATION * f

        crete = []
        for x in range(0, self.sw + self.pas, self.pas):
            crete += [x, self.surface(x, t)]
        self.c.coords(self.eau, *crete, self.sw, self.sh, 0, self.sh)
        self.c.coords(self.ecume, *crete)

        if self.niveau > 40 * U and random.random() < 0.35 and len(self.bulles) < 30:
            r = random.uniform(3, 9) * U
            x = random.uniform(0, self.sw)
            y = self.sh - random.uniform(0.05, 0.8) * self.niveau
            item = self.c.create_oval(x - r, y - r, x + r, y + r,
                                      outline="#DFF6FF", width=max(1, round(2 * U)))
            self.bulles.append([item, x, y, r, random.uniform(1, 3) * U])
        restantes = []
        for b in self.bulles:
            item, x, y, r, vy = b
            y -= vy
            x += math.sin(t * 3 + y * 0.05) * 0.6 * U
            if y - r < self.surface(x, t):
                self.c.delete(item)
                continue
            b[1], b[2] = x, y
            self.c.coords(item, x - r, y - r, x + r, y + r)
            restantes.append(b)
        self.bulles = restantes

    def fermer(self):
        if not self.fini:
            self.fini = True
            self.win.destroy()


# ------------------------------------------------------------------ fissures
class Fissures:
    """Un impact façon vitre cassée, qui s'efface au bout de quelques secondes."""

    def __init__(self, root, cx, cy):
        self.win, self.c, _, _ = calque_plein_ecran(root, 0.92)
        self.debut = time.monotonic()
        self.fini = False
        self.ep = max(1, round(1.6 * U))
        rayons = []
        n = random.randint(8, 12)
        for i in range(n):
            a = 2 * math.pi * i / n + random.uniform(-0.25, 0.25)
            rayons.append(self.branche(cx, cy, a, random.uniform(140, 420) * U, 0))
        for k in (2, 4):  # toile d'araignée autour de l'impact
            anneau = [pts[k] for pts in rayons if len(pts) > k]
            for p, q in zip(anneau, anneau[1:] + anneau[:1]):
                milieu = ((p[0] + q[0]) / 2 + random.uniform(-6, 6) * U,
                          (p[1] + q[1]) / 2 + random.uniform(-6, 6) * U)
                self.trait([p, milieu, q], self.ep)
        trou = []
        for i in range(8):
            a = 2 * math.pi * i / 8
            r = random.uniform(5, 11) * U
            trou += [cx + math.cos(a) * r, cy + math.sin(a) * r]
        self.c.create_polygon(*trou, fill="#1A2028", outline="#F2F8FF", width=self.ep)

    def branche(self, x, y, a, longueur, niveau):
        pts, d = [(x, y)], 0.0
        while d < longueur:
            seg = random.uniform(14, 34) * U
            a += random.uniform(-0.3, 0.3)
            x, y = x + math.cos(a) * seg, y + math.sin(a) * seg
            d += seg
            pts.append((x, y))
            if niveau < 2 and d > 50 * U and random.random() < 0.15:
                self.branche(x, y, a + random.choice((-1, 1)) * random.uniform(0.5, 1.1),
                             longueur * random.uniform(0.2, 0.45), niveau + 1)
        self.trait(pts, max(1, self.ep - niveau))
        return pts

    def trait(self, pts, ep):
        plat = [v for p in pts for v in p]
        self.c.create_line(*[v + ep for v in plat], fill="#2A323C", width=ep)
        self.c.create_line(*plat, fill="#F2F8FF", width=ep)

    def etape(self, t):
        e = t - self.debut
        if e >= DUREE_FISSURES:
            self.fermer()
        elif e > DUREE_FISSURES - 1.5:
            self.win.attributes("-alpha", max(0.0, 0.92 * (DUREE_FISSURES - e) / 1.5))

    def fermer(self):
        if not self.fini:
            self.fini = True
            self.win.destroy()
