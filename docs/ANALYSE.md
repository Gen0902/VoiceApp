# Lecteur vocal : analyse et périmètre du prototype

## 1. Le problème

Écouter un texte sur son ordinateur demande aujourd'hui de passer par un outil différent selon l'endroit où il se trouve :

- le navigateur (lecture à voix haute d'Edge, extensions Speechify, ElevenReader…) ;
- un lecteur de PDF ;
- une app qui exige un compte puis l'import du fichier (Speechify, ElevenReader).

Rien ne permet de **lire n'importe quel texte, dans n'importe quelle application Windows, en un geste, en français, avec une voix de qualité**. L'app Windows de Speechify s'en approche, mais elle exige un compte et ne parle qu'anglais.

## 2. La promesse

> Je vois un texte, je le sélectionne (ou je pointe un mot), je clique sur la bulle : ça lit, avec une belle voix, et ça continue tout seul.

## 3. Principes de conception

| Principe | Ce que ça veut dire concrètement |
|---|---|
| **Un geste** | Lire ne demande jamais plus d'un clic ou d'un raccourci. Pas de compte, pas d'import. |
| **Discrète** | L'app vit dans la barre des tâches. La fenêtre se ferme sans arrêter l'app. La bulle ne vole jamais le focus. |
| **Minimale** | Une seule fenêtre, un seul écran de réglages. Aucune option qui n'a pas de raison d'être. |
| **Robuste** | Chaque étape a un repli : UI Automation → presse-papiers ; moteur premium → Edge ; erreur → message clair, jamais de plantage silencieux. |
| **Respectueuse** | Pas d'écoute du clavier ni de la souris (raccourcis déclarés à Windows). Presse-papiers rétabli après usage. Clés API dans le coffre Windows, pas en clair. |

## 4. Fonctionnalités

### Prototype (v0.1, ce dépôt)

**Lecture**
- Lire la sélection.
- **Lire à partir d'ici** : depuis le début de la sélection jusqu'à la fin du document, ou, sans sélection, depuis le mot sous le pointeur.
- Pause, reprise, arrêt.
- Lecture qui démarre vite : un premier morceau court, la suite préparée pendant que le premier joue (jamais plus de 3 morceaux d'avance, pour ne pas payer ce qu'on n'écoute pas).
- Nettoyage du texte : markdown, liens, puces, lignes coupées des PDF, mots coupés en fin de ligne.

**Récupération du texte**
- Par **UI Automation** (l'interface d'accessibilité de Windows) : sélection, suite du document, mot sous le pointeur, sans toucher au presse-papiers.
- En repli, par Ctrl+C simulé, avec rétablissement du presse-papiers.

**Moteurs de voix**
- **Edge** (gratuit, sans clé), par défaut.
- **Gemini** et **ElevenLabs** (clé API).
- Option « basculer sur Edge si le moteur choisi échoue », activée par défaut.

**Interface**
- **Bulle flottante** toujours visible, déplaçable, qui ne prend pas le focus.
  - Clic : lit à partir de la sélection (ou met en pause si ça lit déjà).
  - Survol : un petit menu apparaît (à partir d'ici, sélection seule, pause, stop, ouvrir l'app).
  - Elle indique l'état : prêt, préparation, lecture, pause, erreur.
- **Fenêtre principale** (se ferme sans quitter l'app) :
  - état en cours, texte lu, progression ;
  - zone « coller un texte » pour lire sans sélectionner ;
  - réglages : moteur, voix, vitesse, clés API, bulle affichée ou non, démarrage avec Windows.
- **Icône de barre des tâches** : ouvrir, afficher ou masquer la bulle, quitter.

**Raccourcis** (déclarés à Windows, donc sans écoute du clavier)
- `Ctrl+Alt+K` : lire à partir d'ici
- `Ctrl+Alt+L` : lire la sélection seule
- `Ctrl+Alt+P` : pause / reprise
- `Ctrl+Alt+S` : arrêt

**Robustesse**
- Une seule instance : relancer l'app ramène la fenêtre existante.
- Journal dans `%APPDATA%\LecteurVocal\app.log`.
- Réglages dans `%APPDATA%\LecteurVocal\config.json`, réparés automatiquement s'ils sont abîmés.

### Ensuite (par ordre de valeur)

1. **Surligner la phrase lue** dans le document quand l'application le permet (UI Automation sait sélectionner une plage de texte).
2. **Moteur local Piper** : gratuit, hors ligne, confidentiel (qualité moindre).
3. **Mode OCR** : lire une zone de l'écran quand le texte est une image.
4. **Extension Brave/Chrome** : vrai « Lire à partir d'ici » dans le clic droit.
5. Raccourcis modifiables dans l'interface.
6. Exécutable signé et installateur (moins de faux positifs antivirus, pas besoin de Python).

### Volontairement exclu

- Compte utilisateur, bibliothèque de documents, synchronisation : c'est le modèle de Speechify, et c'est précisément la friction qu'on veut éviter.
- Écoute globale de la souris (Alt+clic) : trop proche du comportement d'un logiciel espion pour les antivirus.
- Ajout au clic droit de toutes les applications : Windows ne le permet pas.

## 5. Architecture

```
lecteur/
  app.py        assemble tout : instance unique, barre des tâches, signaux
  config.py     réglages (JSON) + clés API (coffre Windows via keyring)
  text.py       nettoyage et découpage du texte (testé)
  engines.py    Edge, Gemini, ElevenLabs : texte -> fichier audio
  player.py     file de synthèse + lecture audio, annulable
  capture.py    UI Automation (sélection, suite, pointeur) + repli presse-papiers
  hotkeys.py    raccourcis globaux (RegisterHotKey)
  winutil.py    focus de la bulle, démarrage avec Windows
  ui/
    theme.py    couleurs et style communs
    bubble.py   bulle flottante + menu au survol
    window.py   fenêtre principale
```

**Fils d'exécution**
- Interface Qt sur le fil principal.
- Raccourcis : un fil Windows dédié, qui envoie des signaux Qt.
- Capture : un fil à part (UI Automation peut être lent ou bloquer sur une app figée).
- Synthèse et lecture : deux fils par session, annulés par un numéro de session.

**Choix techniques**
- **Python + PySide6 (Qt)** : une seule bibliothèque pour la fenêtre, la bulle transparente et l'icône de barre des tâches.
- **pygame** pour l'audio : simple, fiable sur Windows (mp3/wav, pause, reprise).
- **uiautomation** pour l'accessibilité Windows.

## 6. Risques et limites connus

| Risque | Parade |
|---|---|
| Une app n'expose pas son texte à UI Automation (certaines apps Electron, PDF scannés) | Repli presse-papiers ; OCR plus tard |
| Page web chargée au fil du défilement | La lecture s'arrête à ce qui est chargé |
| Coût d'une voix premium (environ 1 à 2 $ par heure d'écoute) | Edge par défaut ; synthèse limitée à 3 morceaux d'avance |
| Service Edge non officiel, peut être coupé | Autres moteurs disponibles ; Piper local prévu |
| Faux positif antivirus | Pas d'écoute clavier/souris, pas de script caché ; exécutable signé plus tard |
| Lancement non testé sur toutes les versions de Windows | Journal détaillé pour diagnostiquer |
