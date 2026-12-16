# Lecteur vocal

Lit à voix haute n'importe quel texte sous Windows, dans n'importe quelle application, avec une voix de qualité. Pas de compte, pas d'import : on sélectionne, on clique sur la bulle, ça lit et ça continue.

> Prototype v0.1. L'analyse produit et la feuille de route sont dans [docs/ANALYSE.md](docs/ANALYSE.md).

<p>
  <img src="docs/captures/window_lecture.png" width="300" alt="Fenêtre, onglet Lecture">
  <img src="docs/captures/window_reglages.png" width="300" alt="Fenêtre, onglet Réglages">
</p>
<p><img src="docs/captures/bubble.png" width="620" alt="La bulle : prête, en lecture, en pause, en erreur, et son menu au survol"></p>

## Installation (Windows)

1. Installez Python 3.11 ou plus récent depuis [python.org](https://www.python.org/downloads/) en cochant **Add python.exe to PATH**.
2. Clonez ou téléchargez ce dépôt.
3. Double-cliquez sur `installer.bat`. L'app démarre à la fin.
4. Ensuite, lancez-la avec `lancer.bat` (ou cochez « Démarrer avec Windows » dans les réglages).

## Utilisation

**La bulle** (en bas à droite, déplaçable)
- **Clic** : lit à partir de la sélection jusqu'à la fin du document. Pendant la lecture, le clic met en pause ou reprend.
- **Survol** : un menu apparaît : à partir d'ici, sélection seule, pause, stop, ouvrir l'app.

**Raccourcis**

| Raccourci | Action |
|---|---|
| `Ctrl+Alt+K` | Lire à partir d'ici : depuis la sélection, ou depuis le mot sous le pointeur s'il n'y a pas de sélection |
| `Ctrl+Alt+L` | Lire la sélection seule |
| `Ctrl+Alt+P` | Pause / reprise |
| `Ctrl+Alt+S` | Arrêter |

**La fenêtre** montre ce qui est lu, permet de coller un texte et de régler la voix. La fermer ne quitte pas l'app : celle-ci reste dans la barre des tâches. Pour quitter : bouton « Quitter l'app » ou clic droit sur l'icône.

## Moteurs de voix

| Moteur | Coût | Clé |
|---|---|---|
| Edge (par défaut) | Gratuit | Aucune |
| Gemini | Environ 1 à 2 $ par heure d'écoute | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| ElevenLabs | Selon l'abonnement | ElevenLabs > Profil > API Keys |

Les clés sont gardées dans le coffre de Windows (Gestionnaire d'identification), pas dans un fichier. Dans tous les cas, le texte lu est envoyé au service choisi.

## Confidentialité et antivirus

- L'app n'écoute ni le clavier ni la souris : ses raccourcis sont déclarés à Windows, qui la prévient seulement quand on les utilise.
- Le texte est lu via l'accessibilité de Windows (UI Automation). Le presse-papiers n'est utilisé qu'en dernier recours, puis rétabli.

## Fichiers

- Réglages : `%APPDATA%\LecteurVocal\config.json`
- Journal (à joindre en cas de souci) : `%APPDATA%\LecteurVocal\app.log`

## Développement

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt pytest
.venv\Scripts\python -m pytest
.venv\Scripts\python -m lecteur
```

Structure : voir la section Architecture de [docs/ANALYSE.md](docs/ANALYSE.md).
