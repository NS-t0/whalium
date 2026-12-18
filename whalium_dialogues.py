# -*- coding: utf-8 -*-
"""
Tout ce que Whalium dit, rangé par situation.
"""

import random

from whalium_coeur import BAVARDAGES, BRAVOS, CARESSES, RAPPELS_PAUSE

# (groupe, clé, nom affiché, quand elle le dit, phrases d'origine)
DIALOGUES = [
    ("Quand tu t'occupes d'elle", "accueil", "Quand elle arrive",
     "Au lancement de Whalium.",
     ["Salut, moi c'est Whalium !\nEssaye de cliquer sur moi, ou fais un clic droit pour le menu."]),
    ("Quand tu t'occupes d'elle", "caresse", "Caresse (clic)",
     "Quand tu cliques sur elle.",
     list(CARESSES)),
    ("Quand tu t'occupes d'elle", "caresses_compte", "Caresses en série",
     "Toutes les 10 caresses. {n} est remplacé par le nombre de caresses.",
     ["{n} caresses ! Je suis la baleine la plus gâtée de l'océan."]),
    ("Quand tu t'occupes d'elle", "chatouille", "Chatouilles (double-clic)",
     "Quand tu double-cliques sur elle.",
     ["Hihihi ! Arrête, ça chatouille !", "Pas les nageoires, pas les nageoires !", "Glouahahaha !"]),
    ("Quand tu t'occupes d'elle", "caresse_douce", "Caresse à la souris",
     "Quand tu passes doucement la souris sur elle, sans cliquer.",
     ["Mmmh... des caresses. Je ronronne en ultrasons.", "Oh oui, juste là, derrière l'évent.", "Glou... trop bien."]),
    ("Quand tu t'occupes d'elle", "souleve", "Quand tu la soulèves",
     "Quand tu la déplaces en la faisant glisser (pas à chaque fois).",
     ["Ho ! Repose-moi dans l'eau !"]),
    ("Quand tu t'occupes d'elle", "reveil", "Réveillée par une caresse",
     "Quand tu la caresses pendant sa sieste.",
     ["Hein ? Je dormais pas, j'écoutais les vagues !"]),
    ("Quand tu t'occupes d'elle", "suit", "Quand elle te rejoint",
     "Quand elle nage jusqu'à ta souris.",
     ["Coucou !", "Te voilà !", "Bloup !"]),
    ("Quand tu t'occupes d'elle", "solitude", "Quand elle s'ennuie",
     "Quand tu ne t'es pas occupé d'elle depuis longtemps.",
     ["Tu m'as un peu oubliée...", "Une petite caresse ? Glou...", "Je m'ennuie dans ma flaque..."]),
    ("Quand tu t'occupes d'elle", "garde_robe", "Nouvel accessoire",
     "Quand tu lui mets un accessoire dans sa garde-robe.",
     ["Ça me va bien, non ?", "Je suis magnifique.", "Je me sens élégante."]),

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


def phrases(cle):
    """Les phrases de Whalium pour cette situation."""
    return PAR_CLE[cle][3]


def phrase(cle, **valeurs):
    """Une phrase au hasard pour cette situation, avec {n}, {titre}... remplacés."""
    texte = random.choice(phrases(cle))
    for k, v in valeurs.items():
        texte = texte.replace("{" + k + "}", str(v))
    return texte
