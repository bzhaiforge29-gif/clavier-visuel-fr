# Clavier Visuel FR

Clavier virtuel **AZERTY** pour **Windows 11**, avec **dictée vocale hors-ligne**,
**presse-papiers multi-entrées** et **correcteur orthographique français**.
Tout fonctionne en local sur l'ordinateur : aucune donnée n'est envoyée sur Internet.

```
┌───────────────────────────────────────────────────────────────────────────────┐
│ ⌨ Clavier Visuel FR                        Dictée  📋 Presse-papiers  ✓ Correcteur  ⚙  ▁  ✕ │
├───────────────────────────────────────────────────────────────────────────────┤
│ « ecole » inconnu :  [ école ] [ écoles ] [ écoule ] [ écoulé ] [ écope ]  + Lexique │
├───────────────────────────────────────────────────────────────────────────────┤
│  ²   &1   é2   "3#  '4{  (5[  -6|  è7`  _8\  ç9^  à0@  )°]  =+}   ⌫            │
│  ⇥  a  z  e€  r  t  y  u  i  oœ  p  ^¨  $£¤        ⏎ Entrée                   │
│ Verr. Maj  q  s  d  f  g  h  j  k  l  m  ù%´  *µ                              │
│  ⇧ Maj  <  w  x  c  v  b  n  ,?  ;.  :/  !§              ⇧ Maj               │
│ Ctrl  Alt   Espace   AltGr  ⊞  ☰  ◀  ▲  ▼  ▶                                  │
│ é è ê ë ç à â î ï ô û ù œ æ € « » ’ ´ `                                       │
├───────────────────────────────────────────────────────────────────────────────┤
│ Prêt.                                                    (glisser ici pour redimensionner) │
└───────────────────────────────────────────────────────────────────────────────┘
```

## Sommaire

1. [Fonctionnalités](#fonctionnalités)
2. [Installation sur Windows 11](#installation-sur-windows-11)
3. [Utilisation](#utilisation)
4. [Raccourcis et gestes](#raccourcis-et-gestes)
5. [Réglages](#réglages)
6. [Dictée vocale : moteur, limites](#dictée-vocale--moteur-limites)
7. [Presse-papiers](#presse-papiers)
8. [Correcteur orthographique](#correcteur-orthographique)
9. [Confidentialité : tout est local](#confidentialité--tout-est-local)
10. [Limites connues et dépannage](#limites-connues-et-dépannage)
11. [Développement, tests, packaging](#développement-tests-packaging)
12. [Fichiers livrés et licences](#fichiers-livrés-et-licences)

---

## Fonctionnalités

| Module | Ce qu'il fait |
|---|---|
| **Clavier AZERTY** | Disposition Windows française complète : rangée des chiffres et symboles (Maj + AltGr), lettres, ponctuation, Tab, Entrée, Retour arrière, Verr. Maj, Maj, Ctrl, Alt, AltGr, touches Windows/Menu, flèches, rangée « Accents » (É È Ê Ë Ç À Â Î Ï Ô Û Ù Œ Æ € « » ’ et touches mortes ´ `), touches mortes `^ ¨ ~` en accès direct ou AltGr. |
| **Dictée vocale** | Bouton « Dictée » : parle en français, le texte est transcrit **hors-ligne** (faster-whisper) puis inséré dans l'application active. Détection automatique du silence, ou arrêt manuel par un second clic. |
| **Presse-papiers** | Historique des 50 derniers textes copiés (dédoublonnage, aperçu, horodatage). Un clic sur une entrée la recolle dans l'application active. Boutons Copier / Couper / Coller agissant sur la cible. |
| **Correcteur** | Lexique français de 90 000 formes, suggestions (jusqu'à 5) sur mot inconnu, restauration des accents (`ecole` → `école`) et ligatures (`coeur` → `cœur`), autocorrection optionnelle, lexique personnel. |
| **Fenêtre** | Sans cadre, toujours au premier plan, **non activable** : cliquer sur le clavier ne vole jamais le focus à l'application cible. Déplaçable, redimensionnable, taille et opacité réglables, position mémorisée, mode réduit. |

---

## Installation sur Windows 11

### Option A — script d'installation (recommandé)

1. Copiez le dossier de l'application (ou le contenu de l'archive livrée) sur la machine Windows 11.
2. Ouvrez **PowerShell** dans ce dossier et lancez :

   ```powershell
   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
   powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -StartWithWindows
   ```

   - `build_windows.ps1` construit `dist\ClavierVisuel.exe` (voir
     [Développement](#développement-tests-packaging) si l'exécutable est déjà fourni).
   - `install.ps1` copie l'exécutable dans `%LOCALAPPDATA%\Programs\ClavierVisuel`,
     crée le **raccourci du menu Démarrer** « Clavier Visuel FR », et ajoute avec
     `-StartWithWindows` un raccourci de **lancement à l'ouverture de session**
     (dossier « Démarrage »). Ajoutez `-DesktopShortcut` pour un raccourci Bureau.
     Aucune élévation n'est demandée : tout reste dans le profil de l'utilisateur.

3. Si l'exécutable est déjà construit (`dist\ClavierVisuel.exe`), l'étape 2 seule suffit :

   ```powershell
   powershell -ExecutionPolicy Bypass -File packaging\install.ps1
   ```

### Option B — installateur Inno Setup (facultatif)

Si [Inno Setup 6](https://jrsoftware.org/isinfo.php) est installé :

```powershell
iscc packaging\installer.iss
```

Le script produit `dist\ClavierVisuel-Setup-1.0.0.exe` (assistant classique avec
raccourcis Bureau, Démarrage et entrée « Applications et fonctionnalités »).

### Option C — exécutable portable

`dist\ClavierVisuel.exe` est autonome (one-file) : il peut être lancé directement
depuis n'importe quel dossier, sans Python installé. Les réglages sont écrits dans
`%APPDATA%\ClavierVisuel`.

> **SmartScreen** : l'exécutable n'est pas signé numériquement. Au premier lancement,
> Windows peut afficher « Windows a protégé votre ordinateur ». Cliquez sur
> **Informations complémentaires → Exécuter quand même**.

### Désinstallation

- Paramètres → Applications → **Clavier Visuel FR** → Désinstaller, ou
- `powershell -ExecutionPolicy Bypass -File packaging\uninstall.ps1`
  (`-KeepUserData` conserve les réglages et l'historique).

### Configuration requise

- Windows 11 (x64). Fonctionne aussi sur Windows 10 21H2 ou ultérieur.
- Aucun Python requis pour l'exécutable ; sourcés : Python 3.11+.
- **Build complet** — c'est l'exécutable livré dans `dist\ClavierVisuel.exe`
  (`build_windows.ps1 -Full`) : clavier, correcteur, presse-papiers **et dictée
  embarquée** (faster-whisper + sounddevice). Taille ≈ 130 Mo.
- **Build léger** (`build_windows.ps1`, défaut du script) — livré à part dans
  `dist\ClavierVisuel-leger.exe` : clavier, correcteur et presse-papiers complets ;
  le bouton Dictée affiche un message invitant à installer le moteur (voir
  [Dictée](#dictée-vocale--moteur-limites)). Taille ≈ 35 Mo.
- Le **modèle de transcription** (~75 Mo à 1,5 Go selon le choix) est téléchargé au
  premier usage puis réutilisé hors-ligne.

---

## Utilisation

1. Lancez **Clavier Visuel FR** depuis le menu Démarrer.
2. Cliquez dans le champ de votre application cible (Bloc-notes, navigateur, Word,
   Outlook, etc.) : elle garde le focus.
3. Cliquez sur les touches du clavier virtuel : le texte s'écrit dans l'application
   active. La fenêtre du clavier reste au-dessus sans jamais prendre le focus.
4. Pour déplacer le clavier : faites glisser la **barre de titre**. Pour le
   redimensionner : tirez le coin inférieur droit (poignée). La position et la
   taille sont mémorisées à la fermeture.
5. Pour le réduire à sa barre de titre : bouton **▁** (puis **▢** pour rouvrir).

---

## Raccourcis et gestes

| Geste | Effet |
|---|---|
| **Maj** (clic) | Majuscule pour la prochaine touche uniquement (s'éteint ensuite). |
| **Double-clic sur Maj** | Active/désactive **Verr. Maj** (équivalent du verrouillage majuscules). |
| **Verr. Maj** (clic) | Bascule le verrouillage majuscules ; avec Maj, la lettre redevient minuscule. |
| **AltGr** (clic) | Accès aux symboles et accents secondaires pour la prochaine touche (`€ œ æ # { [ | \ @ ] }`, touches mortes `` ` ^ ´ ~ ``). |
| **Ctrl** (clic) puis lettre | Envoie Ctrl+lettre à l'application active (`Ctrl+C`, `Ctrl+V`, `Ctrl+X`, `Ctrl+A`, `Ctrl+Z`…). Ctrl s'éteint après la touche. |
| **Touche morte** (`^`, `¨`, `´`, `` ` ``, `~`) | Attend la voyelle suivante : `^` puis `e` → `ê`, `¨` puis `i` → `ï`, `´` puis `e` → `é`. Une touche morte inconnue ou Espace émet le caractère seul ; Retour arrière annule la touche morte. |
| **Appui long** sur une touche | Répétition automatique (caractères, Retour arrière, Espace, flèches). |
| **Bouton Dictée** | Démarre l'écoute (voyant vert « ● Écoute… ») ; un second clic termine l'enregistrement et lance la transcription ; le texte est inséré une seule fois. |
| **Bouton Presse-papiers** | Ouvre l'historique ; cliquer une entrée → la recoller dans l'application active et revenir au clavier. « Copier / Couper / Coller » agissent sur l'application active. |
| **Bouton Correcteur** | Active/désactive le correcteur d'un clic (état coché = actif). |
| **Bouton ⚙** | Ouvre/ferme les réglages. |
| **Bouton ✕** | Quitte l'application (arrêt propre des threads, sauvegarde des réglages). |

> Il n'existe **aucun raccourci clavier global** : le clavier n'installe aucun crochet
> clavier système et n'intercepte jamais le clavier physique. Toutes les actions
> passent par les boutons de la fenêtre.

---

## Réglages

Panneau **⚙ Réglages** (enregistrés immédiatement dans
`%APPDATA%\ClavierVisuel\settings.json`) :

| Réglage | Valeurs | Défaut |
|---|---|---|
| Taille du clavier | 80 % à 160 % | 100 % |
| Opacité de la fenêtre | 40 % à 100 % | 96 % |
| Afficher la rangée « Accents » | oui / non | oui |
| Recentrer la fenêtre | bouton | — |
| Langue (dictée) | fr-FR, en-US, en-GB, de-DE, es-ES, it-IT | fr-FR |
| Activer la dictée vocale | oui / non | oui |
| Activer le presse-papiers | oui / non | oui |
| Activer le correcteur orthographique | oui / non | oui |
| Correction automatique des fautes fréquentes | oui / non | non |
| Conserver l'historique du presse-papiers sur le disque | oui / non | non |
| Nombre d'entrées du presse-papiers | 10 à 200 | 50 |
| Modèle de transcription | tiny / base / small / medium | small |
| Silence avant arrêt automatique de la dictée | 0,6 s à 5,0 s | 1,5 s |
| Réinitialiser les réglages | bouton | — |

Les réglages hors bornes ou corrompus sont ramenés à des valeurs valides au
chargement : un fichier `settings.json` abîmé ne bloque jamais le démarrage.

---

## Dictée vocale : moteur, limites

- **Moteur** : [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
  (réimplémentation de Whisper en CTranslate2), exécuté sur le **CPU** en
  `int8`. Aucun service en ligne, aucune clé API.
- **Fonctionnement** : clic sur « Dictée » → capture micro 16 kHz mono →
  détection de parole (seuil RMS) → arrêt automatique après le silence configuré
  (1,5 s par défaut) ou clic manuel → transcription → insertion du texte dans
  l'application active via le même point d'injection que le clavier.
- **Premier usage** : le modèle choisi est téléchargé une seule fois depuis
  Hugging Face dans `%APPDATA%\ClavierVisuel\models` (connexion Internet requise
  ce jour-là). Les usages suivants sont **100 % hors-ligne**. Pour un poste sans
  Internet, copiez le dossier `models` d'un poste déjà équipé.
- **Tailles des modèles** (approximatif, téléchargement unique) : `tiny` ≈ 75 Mo,
  `base` ≈ 145 Mo, `small` ≈ 470 Mo (défaut), `medium` ≈ 1,5 Go. Plus le modèle est
  grand, plus la transcription est fidèle mais lente sur CPU.
- **Limites connues** :
  - la dictée s'arrête automatiquement après **30 secondes** d'enregistrement
    continu (phrase à découper) ;
  - la qualité dépend du micro, du bruit ambiant et de la vitesse d'élocution ;
    il s'agit d'une transcription automatique, **pas d'une garantie d'orthographe** :
    relisez les textes importants ;
  - les noms propres, sigles, termes techniques et chiffres sont les plus souvent
    mal transcrits ; le lexique personnel du correcteur ne s'applique pas à la dictée ;
  - le français est le cas d'usage de référence ; les autres langues du réglage
    « Langue » fonctionnent si le modèle les couvre ;
  - sur un poste sans micro ou avec micro désactivé, un message clair s'affiche
    (« Impossible d'accéder au microphone… ») sans plantage ;
  - la transcription se fait sur le CPU : comptez de quelques secondes à une
    dizaine de secondes pour une phrase avec le modèle `small`.

---

## Presse-papiers

- **Surveillance** : le contenu texte du presse-papiers Windows est sondé toutes
  les 400 ms (aucun crochet système). Ce qui était déjà copié au démarrage n'est
  pas capturé ; les copies faites par l'application elle-même (recollement) ne
  créent pas de doublon.
- **Historique** : 50 entrées par défaut (10 à 200), la plus récente en tête,
  doublons consécutifs ignorés, textes de plus de 50 000 caractères tronqués.
- **Persistance** : **désactivée par défaut** — l'historique vit uniquement en
  mémoire et disparaît à la fermeture. L'option « Conserver l'historique sur le
  disque » écrit `%APPDATA%\ClavierVisuel\clipboard.json` ; la désactiver supprime
  immédiatement ce fichier.
- **Actions** : clic sur une entrée = copie dans le presse-papiers système puis
  Ctrl+V dans l'application active (le clavier ne prend pas le focus). Boutons
  « Copier », « Couper », « Coller » : Ctrl+C / Ctrl+X / Ctrl+V sur la cible.
  « Tout effacer » vide l'historique ; « ✕ » supprime une entrée ; l'icône ● sur
  le bouton de la barre d'outils signale un nouveau texte capturé.

---

## Correcteur orthographique

- **Lexique** : 90 000 formes françaises issues de Lexique 3.83 (fréquences
  incluses), embarquées dans l'application — aucun accès réseau.
- **Suivi du mot** : le correcteur observe uniquement les caractères émis par le
  clavier virtuel (il ne lit **jamais** le contenu de l'application cible). Un mot
  est validé sur Espace, ponctuation ou Entrée.
- **Suggestions** : jusqu'à 5, classées par distance d'édition (Damerau-Levenshtein
  sur forme sans accents) puis fréquence. La restauration d'accents/ligatures est
  prioritaire : `ecole` → **école**, `coeur` → **cœur**, `fenetre` → **fenêtre**,
  `vraimment` → **vraiment**.
- **Remplacement** : cliquer une suggestion efface le mot et son séparateur
  (Retour arrière × longueur) puis retape le mot corrigé + le séparateur, en
  respectant la casse (`Ecole` → `École`, `ECOLE` → `ÉCOLE`).
- **Lexique personnel** : « ＋ Lexique » ajoute le mot saisi ; il n'est plus jamais
  corrigé (`%APPDATA%\ClavierVisuel\lexique_personnel.json`).
- **Autocorrection** (option, désactivée par défaut) : corrige une liste fermée de
  fautes fréquentes (`bcp` → `beaucoup`, `qd` → `quand`, `tjs` → `toujours`,
  `svp` → `s'il vous plaît`…) ; un mot présent au lexique n'est jamais touché.
- **Ne sont pas signalés** : les mots de 1 lettre, les nombres, les fragments
  d'élision (`j'ai`, `c'est`, `l'école`, `aujourd'hui`, `qu'il`, `peut-être`).
- **Désactivation** : bouton ✓ Correcteur ou case dans les réglages ; le
  correcteur cesse immédiatement de suivre la frappe.

---

## Confidentialité : tout est local

- **Aucune télémétrie, aucun compte, aucune publicité.** L'application n'ouvre
  aucune connexion réseau en fonctionnement normal ; la seule exception est le
  **téléchargement du modèle de dictée** au premier usage (connexion ponctuelle
  vers Hugging Face, déclenchée par vous en cliquant sur « Dictée »).
- **Aucune donnée de frappe n'est transmise ni journalisée** : le texte tapé part
  directement vers l'application active via l'API Windows `SendInput`.
- **Fichiers écrits** (dans `%APPDATA%\ClavierVisuel`) :
  - `settings.json` — vos réglages ;
  - `lexique_personnel.json` — vos mots ajoutés (si vous en ajoutez) ;
  - `clipboard.json` — **uniquement** si la persistance du presse-papiers est
    activée ; sinon ce fichier n'existe pas ;
  - `models/` — modèle de dictée téléchargé (si la dictée est utilisée) ;
  - `instance.lock` — verrou d'instance unique (supprimé à la fermeture).
- Rien n'est écrit dans le dossier de l'application ni dans le registre, sauf
  l'entrée de désinstallation créée par `install.ps1` (et le raccourci de démarrage
  si vous l'avez demandé).

---

## Limites connues et dépannage

| Symptôme | Cause / solution |
|---|---|
| Le texte n'arrive pas dans une application | L'application cible est probablement **élevée** (exécutée en administrateur, jeu, UAC). Windows (UIPI) bloque `SendInput` vers une fenêtre plus privilégiée. Lancez Clavier Visuel FR en administrateur, ou utilisez-le dans une application non élevée. |
| Le clavier passe derrière une fenêtre | Certaines applications plein écran exclusives masquent les fenêtres « topmost ». Utilisez le mode fenêtré. |
| « Windows a protégé votre ordinateur » | Exécutable non signé : Informations complémentaires → Exécuter quand même. |
| « Dictée indisponible : … faster-whisper … » | Build léger : utilisez le build complet (`build_windows.ps1 -Full`) ou installez `faster-whisper` et `sounddevice` depuis les sources. |
| « Modèle … indisponible » | Le premier téléchargement a échoué (hors-ligne ?). Connectez le poste une fois, ou copiez `%APPDATA%\ClavierVisuel\models` depuis un autre poste. |
| « Impossible d'accéder au microphone » | Micro débranché, désactivé dans Windows, ou autorisation « Accès au microphone » refusée (Paramètres → Confidentialité et sécurité → Microphone). |
| La dictée ne s'arrête pas | Parlez : l'arrêt automatique se déclenche après le silence configuré ; sinon cliquez sur « ● Écoute… ». Limite absolue : 30 s. |
| Pas de suggestion pour un mot | Mot inconnu sans candidat proche, mot d'une lettre, nombre, ou correcteur désactivé. Ajoutez-le au lexique personnel si besoin. |
| Double lancement | Une seule instance peut tourner : les lancements suivants affichent un message et s'arrêtent (verrou `instance.lock`). |
| Positions d'écran multiples | La fenêtre est bornée à l'écran principal au démarrage si la position mémorisée n'est plus visible (écran débranché). Bouton « Recentrer la fenêtre » dans les réglages. |
| Windows 11 « Clavier tactile » | Les deux peuvent cohabiter, mais un seul doit être utilisé à la fois pour éviter deux claviers superposés. |

---

## Développement, tests, packaging

### Lancer depuis les sources

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-dev.txt
# dictée (facultatif) :
.venv\Scripts\python -m pip install -r requirements-dictation.txt

.venv\Scripts\python -m app               # lance l'application
.venv\Scripts\python -m app --version     # affiche la version
.venv\Scripts\python -m app --self-test   # vérification complète sans fenêtre
```

Sous Linux/macOS (développement, tests hors écran uniquement) :

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt -r requirements-dev.txt pytest pytest-timeout pillow
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest
QT_QPA_PLATFORM=offscreen .venv/bin/python -m app --self-test
```

### Structure du projet

```
app/            configuration, contrôleur applicatif, point d'entrée, chemins
input/          point d'injection unique (SendInput, API press_key / press_combo / type_text)
ui/             fenêtre principale (Qt/PySide6), clavier AZERTY (keymap.py), panneaux, thème
dictation/      capture micro, moteurs (faster-whisper), contrôleur de dictée
clipboard/      historique et moniteur du presse-papiers
correction/     lexique français (90 000 formes) et moteur de suggestions
tests/          209 tests unitaires et d'intégration (pytest, Qt hors écran)
packaging/      spec PyInstaller, scripts de build/installation, installateur Inno Setup
assets/         icônes (icon.ico, icon.png)
scripts/        génération de l'icône et du lexique
docs/           architecture, checklist de recette Windows 11, rapport de tests
```

### Tests

```powershell
.venv\Scripts\python -m pytest            # 209 tests
.venv\Scripts\python -m app --self-test   # test de fumée de l'exécutable
```

Voir `docs/TEST_REPORT.md` (résultat de la dernière exécution) et
`docs/MANUAL_TEST_WINDOWS11.md` (checklist de recette manuelle sur Windows 11).

### Construire l'exécutable (Windows)

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1          # build léger
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -Full -Clean  # avec dictée
```

Le script crée un venv de build, installe PyInstaller, construit
`dist\ClavierVisuel.exe` (one-file, icône, informations de version) puis exécute
automatiquement `ClavierVisuel.exe --self-test` pour vérifier le binaire.

### Architecture

Voir `docs/ARCHITECTURE.md` : point d'injection unique, absence de vol de focus
(`Qt.WindowDoesNotAcceptFocus` + `WS_EX_NOACTIVATE`), machine à états du clavier,
contrôleur de dictée et arrêt propre des threads, flux du correcteur et du
presse-papiers.

---

## Fichiers livrés et licences

| Fichier | Rôle |
|---|---|
| `dist\ClavierVisuel.exe` | Exécutable one-file pour Windows 11 (sans Python), **build complet** : dictée incluse (≈ 130 Mo) |
| `dist\ClavierVisuel-leger.exe` | Variante légère sans moteur de dictée (≈ 35 Mo) |
| `packaging\install.ps1`, `uninstall.ps1`, `installer.iss` | Installation, raccourcis, démarrage automatique, désinstallation |
| `packaging\build_windows.ps1`, `clavier_visuel.spec`, `version_info.txt` | Construction reproductible de l'exécutable |
| `README.md` | Ce document |
| `docs\MANUAL_TEST_WINDOWS11.md` | Checklist de recette manuelle Windows 11 |
| `docs\TEST_REPORT.md` | Rapport d'exécution des tests |
| `docs\ARCHITECTURE.md` | Documentation technique |
| `correction\data\LICENCE-LEXIQUE.md` | Attribution Lexique 3.83 (CC BY-SA 4.0) |

**Licences** : code de l'application fourni tel quel pour usage libre.
Le lexique français dérivé de Lexique 3.83 est sous **CC BY-SA 4.0** (voir
`correction/data/LICENCE-LEXIQUE.md`). PySide6/Qt 6 est sous LGPL v3 ;
faster-whisper est sous licence MIT.
