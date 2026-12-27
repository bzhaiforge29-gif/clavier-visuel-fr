# Checklist de recette manuelle — Windows 11

Cette checklist couvre ce qui ne peut pas être automatisé : l'API `SendInput`
réelle, le comportement de focus Win32, le rendu, l'écran tactile, le multi-écrans
et Word/Outlook. Cochez chaque case et notez le résultat dans la colonne « OK /
Échec + observation ».

**Poste de test** : Windows 11 x64, **sans Python installé** (machine vierge ou
profil neuf). Version de l'exécutable : `ClavierVisuel.exe` 1.0.0 (build léger ou
complet : ………). Date : ……… Testeur : ………

Commandes utiles :

```powershell
ClavierVisuel.exe --version
ClavierVisuel.exe --self-test --self-test-report "$env:TEMP\cv-selftest.json"; Get-Content "$env:TEMP\cv-selftest.json"
```

## A. Préparation de la machine

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| A1 | Machine sans Python : `python --version` échoue ou n'existe pas | Aucun Python prérequis | |
| A2 | Copier `ClavierVisuel.exe` seul dans `C:\Temp\CV\` | Fichier ≈ 130 Mo (build complet livré) ou ≈ 35 Mo (variante légère) | |
| A3 | Double-clic sur l'exécutable | Avertissement SmartScreen éventuel → Informations complémentaires → Exécuter quand même | |
| A4 | `ClavierVisuel.exe --version` | Affiche `Clavier Visuel FR 1.0.0` (ou rien en build fenêtré : comportement toléré) | |
| A5 | `ClavierVisuel.exe --self-test --self-test-report %TEMP%\cv.json` | Code de sortie 0 ; JSON `"ok": true`, 10 vérifications `ok` (+ `dictee` informationnel : `true` en build complet) | |

## B. Installation

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| B1 | `powershell -ExecutionPolicy Bypass -File packaging\install.ps1` | Copie dans `%LOCALAPPDATA%\Programs\ClavierVisuel`, aucune demande d'admin | |
| B2 | Menu Démarrer → « Clavier Visuel FR » | Raccourci présent, avec icône clavier | |
| B3 | Lancer via le raccourci | Fenêtre du clavier visible | |
| B4 | `install.ps1 -StartWithWindows` puis Paramètres → Applications → Démarrage | « Clavier Visuel FR » listé et activé | |
| B5 | Paramètres → Applications → Applications installées | « Clavier Visuel FR 1.0.0 » présent | |
| B6 | Lancer une **deuxième** instance | Message « déjà en cours d'exécution », pas de second clavier | |

## C. Fenêtre et focus

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| C1 | Ouvrir le Bloc-notes, cliquer dans la zone de texte, puis cliquer sur une touche du clavier (« a ») | « a » s'écrit dans le Bloc-notes ; **le curseur reste dans le Bloc-notes** | |
| C2 | Taper plusieurs lettres espacées dans le temps | Chaque lettre arrive une seule fois, sans doublon | |
| C3 | Cliquer sur la barre de titre et glisser | La fenêtre suit le curseur ; l'application cible garde le focus | |
| C4 | Tirer le coin inférieur droit (poignée) | Redimensionnement fluide, touches qui s'adaptent | |
| C5 | Cliquer sur « ⚙ » puis revenir « ← Clavier » | Le panneau s'ouvre/se ferme sans perdre le focus du Bloc-notes | |
| C6 | Cliquer sur « ▁ » puis « ▢ » | Réduction à la barre de titre puis retour à la taille précédente | |
| C7 | Cliquer sur « ✕ » | L'application quitte proprement (aucun processus résiduel dans le Gestionnaire des tâches) | |
| C8 | Relancer | Position, taille, opacité, échelle conservées | |
| C9 | Ouvrir une autre application par-dessus, puis cliquer une touche | Le clavier reste visible au-dessus (topmost) | |

## D. Clavier AZERTY — Bloc-notes

À tester dans le Bloc-notes, en vérifiant chaque caractère produit :

| # | Touche(s) | Attendu | OK / observation |
|---|---|---|---|
| D1 | `a z e r t y u i o p` | azertyuiop | |
| D2 | `q s d f g h j k l m` | qsdfghjklm | |
| D3 | `w x c v b n` | wxcvbn | |
| D4 | Rangée chiffres sans Maj | `& é " ' ( - è _ ç à ) =` | |
| D5 | Maj + rangée chiffres | `1 2 3 4 5 6 7 8 9 0 ° +` | |
| D6 | AltGr + `e`, `o`, `a` | `€`, `œ`, `æ` | |
| D7 | AltGr + `" ' ( - _ ) =` | `# { [ | \ ] }` | |
| D8 | AltGr + `à`, `²` | `@`, `~` (touche morte) | |
| D9 | Maj + `é` puis Maj + `è` | `2`, `7` | |
| D10 | Verr. Maj puis `é è ç à` | `É È Ç À` | |
| D11 | Verr. Maj + `a`, puis Maj + `a` | `A` puis `a` | |
| D12 | Double-clic sur Maj | Active Verr. Maj (surlignage), double-clic à nouveau le désactive | |
| D13 | `^` puis `e` | `ê` (surlignage « touche morte » disparaît) | |
| D14 | `^` puis `Maj` puis `e` | `Ê` | |
| D15 | `^` puis `Espace` | `^` | |
| D16 | `^` puis `b` | `^b` | |
| D17 | `^` puis `Retour arrière` | Rien n'est effacé, la touche morte est annulée | |
| D18 | Maj + `^` puis `i` | `ï` (touche morte ¨) | |
| D19 | AltGr + `ù` puis `e` | `é` (touche morte ´) | |
| D20 | AltGr + `è` puis `e` | `è` (touche morte `) | |
| D21 | Rangée Accents : clic sur `é`, `è`, `ç`, `à`, `œ`, `æ`, `€`, `«`, `»` | Caractères correspondants | |
| D22 | Accents : Maj + `é` / `è` / `ç` | `É` / `È` / `Ç` | |
| D23 | Accents : `´` puis `e` ; `` ` `` puis `a` | `é` ; `à` | |
| D24 | `Tab`, `Entrée`, `⌫` | Tabulation, saut de ligne, effacement du dernier caractère | |
| D25 | Flèches `◀ ▲ ▼ ▶` | Déplacement du curseur (pas de caractère inséré) | |
| D26 | Appui long sur `b`, sur `⌫`, sur `Espace` | Répétition automatique après ~0,5 s | |
| D27 | `Ctrl` puis `a` (après avoir écrit un mot) | Sélectionne tout le texte du Bloc-notes (Ctrl+A) | |
| D28 | `Ctrl` puis `c`, `Ctrl` puis `v` | Copie puis colle le texte sélectionné | |
| D29 | Touche `⊞` | Ouvre le menu Démarrer | |
| D30 | Touche `☰` | Ouvre le menu contextuel (clic droit) | |

## E. Navigateur (Edge ou Chrome)

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| E1 | Page de recherche, champ de saisie : taper `vraimment ` | La barre de suggestions propose `vraiment` ; le clic remplace le mot | |
| E2 | Champ d'adresse : `Tab`, `Entrée` | Navigation clavier fonctionnelle | |
| E3 | Zone de texte web (webmail, formulaire) : taper `ecole ` puis cliquer `école` | Le mot est remplacé, le focus reste dans la page | |
| E4 | Accents dans un champ : `ê`, `ï`, `œ`, `€` | Caractères corrects | |
| E5 | Copier un texte dans la page (Ctrl+C physique), ouvrir le presse-papiers du clavier | L'entrée apparaît avec aperçu et horodatage ; clic → texte collé dans la page | |
| E6 | Double-clic sur une suggestion puis frappe suivante | Pas de double insertion | |

## F. Word / Outlook (si disponibles)

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| F1 | Word : taper une phrase accentuée (`L'élève a été reçu à l'école.`) | Phrase exacte, apostrophe et accents corrects | |
| F2 | Word : suggestion `école`, `élève` | Remplacement correct, mise en forme inchangée | |
| F3 | Word : Entrée, Tab, flèches | Fonctionnent | |
| F4 | Outlook : nouveau message, objet + corps | Saisie, accents, suggestion, Entrée (nouvelle ligne) | |
| F5 | Outlook : dictée d'une phrase (build complet) | Texte inséré dans le corps, focus conservé | |
| F6 | Word/Outlook : Ctrl+C / Ctrl+V via panneau presse-papiers | Fonctionnent | |

## G. Dictée vocale (build complet, micro présent)

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| G1 | Cliquer sur « Dictée », dire « Bonjour, ceci est un test. », attendre | Bouton vert « ● Écoute… », puis « … Transcription », puis texte inséré dans le Bloc-notes | |
| G2 | Arrêt automatique après silence (1,5 s par défaut) | L'enregistrement s'arrête seul, transcription lancée | |
| G3 | Cliquer « Dictée », parler, puis cliquer « ● Écoute… » | Arrêt manuel, transcription lancée | |
| G4 | Vérifier le focus pendant toute l'opération | Le Bloc-notes garde le focus et le curseur | |
| G5 | Réglage « Silence avant arrêt » à 3,0 s puis refaire G1 | L'arrêt attend ~3 s de silence | |
| G6 | Dicter une phrase avec des chiffres et un nom propre | Observation notée (limite connue du moteur) | |
| G7 | Durée > 30 s en parlant sans pause | L'enregistrement s'arrête à 30 s et transcrit | |
| G8 | Désactiver le micro (Paramètres → Confidentialité → Microphone), cliquer Dictée | Message d'erreur clair, pas de plantage | |
| G9 | Build léger : cliquer Dictée | Message « Dictée indisponible : … faster-whisper … », pas de plantage | |
| G10 | Premier usage sans Internet | Message « Modèle … indisponible… », pas de plantage | |
| G11 | Deuxième usage hors-ligne après téléchargement | Transcription fonctionne sans réseau | |
| G12 | Fermer l'application **pendant** l'écoute | Fermeture immédiate (< 2 s), micro libéré | |

## H. Presse-papiers

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| H1 | Copier successivement 3 textes différents (Bloc-notes ×2, navigateur ×1) | 3 entrées dans le panneau, la plus récente en tête, icône ● sur le bouton | |
| H2 | Copier deux fois le même texte consécutivement | Une seule entrée (doublon ignoré) | |
| H3 | Cliquer sur une entrée | Texte recollé dans l'application active, retour au clavier, focus conservé | |
| H4 | Copier un texte long (> 1 ligne) | Aperçu tronqué sur une ligne, mention du nombre de lignes ; collage correct | |
| H5 | Supprimer une entrée (✕) | Entrée disparue, les autres conservées | |
| H6 | « Tout effacer » | Liste vide, message « Aucun texte… » | |
| H7 | Boutons Copier / Couper / Coller sur une sélection du Bloc-notes | Ctrl+C / Ctrl+X / Ctrl+V réels | |
| H8 | Persistance désactivée (défaut), fermer puis relancer | Historique vide, **aucun** `%APPDATA%\ClavierVisuel\clipboard.json` | |
| H9 | Activer « Conserver l'historique sur le disque », copier, relancer | Entrées restaurées ; `clipboard.json` présent | |
| H10 | Désactiver la persistance | Le fichier `clipboard.json` est supprimé immédiatement | |
| H11 | Copier un texte pendant l'ouverture du panneau | L'entrée apparaît en tête sans perdre le focus | |

## I. Correcteur orthographique

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| I1 | Taper `ecole ` | Barre « « ecole » inconnu : école écoles écoule… » | |
| I2 | Cliquer `école` | « ecole » remplacé par « école » (6 retours arrière), espace conservé | |
| I3 | Taper `Ecole ` puis cliquer `école` | `École ` (majuscule conservée) | |
| I4 | Taper `coeur ` puis cliquer `cœur` | `cœur ` | |
| I5 | Taper `fenetre `, `vraimment ` | `fenêtre`, `vraiment` en tête des suggestions | |
| I6 | Taper `bonjour ` | Aucune suggestion | |
| I7 | Taper `j'ai` / `aujourd'hui` / `c'est` | Aucune suggestion (élisions) | |
| I8 | Taper `xyzabc ` | Barre vide ou sans suggestion pertinente ; pas de plantage | |
| I9 | Sur suggestion, cliquer « ＋ Lexique » puis retaper le même mot | Mot accepté, plus de suggestion | |
| I10 | Activer « Correction automatique », taper `bcp ` | Devient `beaucoup `, message « Corrigé : … » | |
| I11 | Désactiver le correcteur (bouton ✓ ou réglage), taper `ecole ` | Aucune suggestion | |
| I12 | Taper un mot inconnu puis taper une nouvelle lettre sans cliquer | La barre de suggestions disparaît | |
| I13 | Taper `ecole` puis `Retour arrière` puis `e` puis Espace | Suggestion correcte (le tampon suit l'effacement) | |
| I14 | Vérifier qu'aucune fenêtre du correcteur ne vole le focus | Le curseur reste dans l'application cible | |

## J. Réglages

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| J1 | Taille du clavier 130 % | Les touches grandissent, la fenêtre s'adapte | |
| J2 | Opacité 60 % | La fenêtre devient translucide immédiatement | |
| J3 | Décocher « Afficher la rangée Accents » | Rangée masquée, fenêtre plus compacte | |
| J4 | Langue → English (US) puis dictée (si micro) | La langue passée au moteur est `en` | |
| J5 | Décocher « Activer la dictée » | Bouton Dictée masqué | |
| J6 | Décocher « Activer le presse-papiers » | Bouton masqué, aucune capture de copie (vérifier qu'après recochage plus rien n'est capturé rétroactivement) | |
| J7 | « Recentrer la fenêtre » | Fenêtre recentrée en bas de l'écran | |
| J8 | « Réinitialiser les réglages » | Tous les réglages reviennent aux valeurs par défaut (taille 100 %, opacité 96 %, etc.) | |
| J9 | Modifier des réglages, fermer, relancer | Réglages conservés | |
| J10 | Corrompre `%APPDATA%\ClavierVisuel\settings.json` (texte invalide), relancer | Démarrage normal avec les valeurs par défaut | |

## K. Écran tactile (si disponible)

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| K1 | Toucher une lettre | Caractère inséré, pas de vol de focus | |
| K2 | Appui long sur `⌫` | Répétition | |
| K3 | Toucher Maj puis une lettre | Majuscule | |
| K4 | Toucher deux fois rapidement sur Maj | Verr. Maj | |
| K5 | Touches de la rangée Accents (petites touches) | Accessibles au doigt (sinon augmenter la taille à 130 %) | |
| K6 | Faire glisser la barre de titre au doigt | Déplacement de la fenêtre | |

## L. Multi-écrans

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| L1 | Deux écrans : déplacer le clavier sur le second écran | La fenêtre s'y affiche entièrement | |
| L2 | Fermer, relancer | Le clavier réapparaît sur le second écran, à la même position | |
| L3 | Débrancher le second écran puis relancer | La fenêtre est recentrée sur l'écran restant (jamais hors écran) | |
| L4 | Échelles d'affichage différentes (100 % / 150 %) | Le clavier reste lisible et cliquable sur les deux écrans | |
| L5 | Saisie depuis le second écran vers une application du premier | Le texte arrive dans l'application active | |

## M. Redémarrage de session

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| M1 | Avec `-StartWithWindows`, redémarrer puis ouvrir une session | Le clavier se lance automatiquement | |
| M2 | Vérifier position, taille, opacité, réglages | Conservés | |
| M3 | Vérifier qu'aucun `instance.lock` résiduel ne bloque le lancement | Démarrage normal | |
| M4 | `ClavierVisuel.exe --self-test` après redémarrage | `ok: true` | |

## N. Applications élevées (limite connue)

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| N1 | Ouvrir le Bloc-notes **en administrateur**, taper avec le clavier (non élevé) | Aucun texte n'arrive (UIPI) — comportement Windows attendu, documenté au README | |
| N2 | Lancer ClavierVisuel en administrateur et refaire N1 | Le texte arrive | |

## O. Désinstallation

| # | Étape | Attendu | OK / observation |
|---|---|---|---|
| O1 | Paramètres → Applications → Clavier Visuel FR → Désinstaller | Dossier `%LOCALAPPDATA%\Programs\ClavierVisuel`, raccourcis et entrée registre supprimés | |
| O2 | Vérifier `%APPDATA%\ClavierVisuel` | Supprimé (ou conservé avec `uninstall.ps1 -KeepUserData`) | |
| O3 | Menu Démarrer | Plus de raccourci « Clavier Visuel FR » | |

## Résultat global

| Critère d'acceptation | OK / Échec |
|---|---|
| Exécutable lancé sur Windows 11 vierge (sans Python) | |
| Clavier AZERTY complet, accents, Maj/AltGr/touches mortes | |
| Dictée opérationnelle (ou message clair en build léger) | |
| Presse-papiers multi-entrées opérationnel | |
| Correcteur : suggestions et remplacement | |
| Panneau de réglages complet et persistant | |
| Aucune régression de focus (application cible garde le focus) | |
| Aucune double injection | |
| Arrêt propre (fermeture pendant dictée, relance) | |
| README complet et exact | |

Observations / anomalies : ………………………………………………………………………………………………………………

…………………………………………………………………………………………………………………………………………………………

Signature : ……………………………  Date : ……………………………
