# Attribution — lexique français

Le fichier `correction/data/lexique_fr.tsv` embarqué dans l'application est dérivé de
**Lexique 3.83** :

- Auteurs : Boris New, Christophe Pallier et contributeurs (Ronald Peereman,
  Sophie Dufour, Christian Lachaud).
- Source : <https://www.lexique.org/> — archive
  <https://www.lexique.org/databases/Lexique383/Lexique383.zip>
- Licence : **Creative Commons Attribution — Partage dans les mêmes conditions
  4.0 International (CC BY-SA 4.0)** — <https://creativecommons.org/licenses/by-sa/4.0/>

## Modifications apportées pour ce projet

- extraction de la colonne `ortho` (formes orthographiques) et des fréquences
  (`freqlemfilms2`, `freqlemlivres`, `freqfilms2`, `freqlivres`) ;
- suppression des entrées non alphabétiques (espaces, apostrophes, tirets, chiffres) ;
- fusion des doublons et tri par fréquence décroissante, limitation aux
  90 000 formes les plus fréquentes ;
- correction de graphies (`coeur` → `cœur`, `oeuf` → `œuf`, `poele` → `poêle`,
  `noel` → `noël`, etc.).

Le fichier dérivé est distribué sous la même licence CC BY-SA 4.0. Le script de
génération est `scripts/build_lexicon.py` (il télécharge la source Lexique 3.83).

## Autres composants

- **faster-whisper** (moteur de dictée, non embarqué dans le build léger) :
  licence MIT.
- **PySide6 / Qt 6** : licence LGPL v3.
- **PyInstaller** (outil de build uniquement) : GPLv2 avec exception de
  distribution des exécutables.
