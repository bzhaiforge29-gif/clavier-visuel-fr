# Architecture — Clavier Visuel FR

## Vue d'ensemble

```
                         ┌──────────────────────────── MainWindow (Qt/PySide6) ───────────────────────────┐
                         │  TitleBar (glisser) │ SuggestionBar │ Stack : Clavier │ Presse-papiers │ Réglages │
                         │  KeyButton × 84 (AZERTY + accents) │ StatusBar │ QSizeGrip                      │
                         └───────────────────────────────────────────────────────────────────────────────────┘
                                                    │ (signaux Qt uniquement)
                                                    ▼
                         ┌──────────────────────────── AppController ─────────────────────────────────┐
                         │  1 seule instance de chaque module, câblée au démarrage                    │
                         │                                                                            │
                         │  KeyStateMachine ──► KeyInjector ──► InjectionBackend (SendInput)         │
                         │        │                  ▲                                                │
                         │        └──► SuggestionEngine (correction) ─┘  (backspaces + texte)         │
                         │  ClipboardHistory ◄── ClipboardWatcher (polling 400 ms)                   │
                         │  DictationController (1 thread micro + 1 backend transcription)           │
                         │  SettingsManager (JSON validé, notifications)                             │
                         └────────────────────────────────────────────────────────────────────────────┘
```

| Module | Rôle | Dépend de Qt ? |
|---|---|---|
| `app/config.py` | `AppSettings` + `SettingsManager` (JSON `%APPDATA%`, bornes, écouteurs) | non |
| `app/controller.py` | `AppController` : câblage des modules, point d'entrée de la frappe | indirect (dictée) |
| `app/main.py` | démarrage, instance unique, `--self-test`, `--version` | oui |
| `input/vk.py` | codes de touches virtuelles Windows | non |
| `input/injector.py` | `KeyInjector` (API publique) + `RecordingBackend` (tests) | non |
| `input/win_backend.py` | `SendInput` / `keybd_event` via ctypes | non |
| `ui/keymap.py` | disposition AZERTY déclarative + `KeyStateMachine` + touches mortes | non |
| `ui/main_window.py` | fenêtre sans cadre, non activable, barre d'outils, pages | oui |
| `ui/widgets.py`, `ui/theme.py` | touches dessinées (dessin manuel), QSS | oui |
| `ui/suggestion_bar.py`, `clipboard_panel.py`, `settings_panel.py` | panneaux | oui |
| `clipboard/history.py` | modèle d'historique (dédup, persistance facultative) | non |
| `clipboard/watcher.py` | `ClipboardMonitor` (pur) + `ClipboardWatcher` (QTimer) | partiel |
| `correction/lexicon.py` | lexique 90 000 formes + lexique personnel | non |
| `correction/engine.py` | suivi du mot, distance d'édition, suggestions, autocorrection | non |
| `dictation/audio.py` | enregistreur sounddevice, niveau RMS | non |
| `dictation/backends.py` | faster-whisper, backends de repli/test | non |
| `dictation/controller.py` | machine à états, thread, signaux, arrêt propre | oui (QObject) |

Les modules sans Qt sont testables directement ; ceux qui en dépendent sont testés
avec la plateforme hors écran (`QT_QPA_PLATFORM=offscreen`).

---

## 1. Un seul point d'injection

Toute frappe vers l'application cible passe par **`KeyInjector`** :

```python
press_key(vk, extended=False)          # touche simple
press_combo(modifiers, vk)             # Ctrl+C, Ctrl+V, …
type_text(text)                        # Unicode (accents, symboles), \n → VK_RETURN, \t → VK_TAB
press_backspace(n)
copy() / cut() / paste() / undo() / select_all()
```

- `input/win_backend.py::WinSendInputBackend` est le **seul** appelant de
  `user32.SendInput` (lot de `INPUT` clavier, `KEYEVENTF_UNICODE` pour le texte,
  repli `keybd_event` si `SendInput` échoue pour une touche virtuelle).
- `KeyInjector` sérialise les appels par verrou (`RLock`) : deux threads ne peuvent
  pas entrelacer deux séquences (ex. texte dicté + touche).
- Toute exception backend est convertie en `InjectionError`.
- `AppController` détient l'unique instance et l'expose à tous les modules
  (clavier, suggestions, presse-papiers, dictée). Aucun module ne crée d'injecteur.
- Aucun crochet clavier global (hook) n'est installé : le clavier physique n'est
  jamais intercepté, ce qui exclut toute double capture.

### Absence de double injection

- Une touche émet `pressed` une seule fois par clic ; la répétition automatique
  ré-émet `pressed` selon un timer unique (pas de double `clicked`).
- `KeyStateMachine.press()` retourne une liste fermée de résultats exécutés une
  fois par `AppController.press_key`.
- Le remplacement d'une suggestion est un couple unique
  `press_backspace(n)` + `type_text(mot)` ; le texte dicté est inséré une seule
  fois par le signal `text_ready`, dans le thread de l'interface.
- Le reçu du presse-papiers (clic sur une entrée) écrit le presse-papiers puis
  envoie un unique Ctrl+V ; le moniteur ignore ce texte (pas de nouvelle entrée).

## 2. Ne jamais voler le focus

| Niveau | Mécanisme |
|---|---|
| Qt | `Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus`, `WA_ShowWithoutActivating` |
| Widgets | tous les boutons : `setFocusPolicy(Qt.NoFocus)` ; aucun champ de saisie dans la fenêtre |
| Win32 | `ui/win.py::apply_no_activate` ajoute `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST` au `showEvent` |
| Structure | les panneaux (presse-papiers, réglages) sont des **pages internes** (`QStackedWidget`), pas des fenêtres séparées : ouvrir un panneau n'active rien |
| Clavier | pas de crochet clavier ; pas de `SetForegroundWindow` ; aucune capture souris globale |

Résultat : l'application cible garde le focus et le curseur ; les caractères sont
injectés via `SendInput` dans la fenêtre au premier plan.

## 3. Disposition AZERTY et machine à états (`ui/keymap.py`)

- 6 rangées déclaratives : `numbers`, `azerty`, `home`, `bottom`, `space`, `accents`
  (84 touches). Chaque touche est un `KeyDef` immuable : légende, caractère,
  caractère Maj/AltGr, accès mort, modificateur, VK, largeur, répétition.
- `KeyStateMachine` gère `shift` (ponctuel), `caps` (persistant), `altgr`
  (ponctuel), `ctrl`/`alt` (ponctuels), et la **touche morte en attente**.
- Résolution d'une touche :
  - AltGr → `altgr_dead` / `altgr_char` ;
  - touche alphabétique : `Maj XOR Verr. Maj` → majuscule/minuscule ;
  - sinon Maj → `shift_char`, Verr. Maj → majuscule si `caps_upper` (é→É, è→È, ç→Ç, à→À).
- Touches mortes : table `DEAD_COMPOSE` générée pour `^ ¨ ´ ` ~` (minuscules et
  majuscules ajoutées automatiquement) ; Espace émet le caractère mort, une
  combinaison inconnue émet le mort puis le caractère, une autre touche morte émet
  la première, Retour arrière annule, Entrée/Tab vident d'abord le mort.
- Chaque touche produit des `KeyResult` (`text` ou `action`) ; les actions
  (`backspace`, `enter`, `tab`, `left/right/up/down`, `win`, `menu`) sont traduites
  par le contrôleur en `press_key`/`press_backspace`.

## 4. Correcteur (`correction/`)

- **Lexique** : `lexique_fr.tsv` (90 000 formes, Lexique 3.83, CC BY-SA 4.0),
  chargé en ~0,4 s au démarrage. Index `forme repliée → mots` et `longueur →
  formes repliées`. `fold()` supprime les accents (NFD), développe `œ→oe`,
  `æ→ae`.
- **Suivi** : `SuggestionEngine.process_text()` consomme les caractères réellement
  émis par le clavier. Lettres/chiffres/`_` composent le mot ; tout le reste est
  séparateur. Mots d'une lettre, nombres et élisions (`j`, `qu`, `aujourd`, `hui`…)
  ne sont jamais signalés.
- **Validation** : mot inconnu du lexique principal et du lexique personnel →
  - restauration d'accents/ligatures : candidats de forme repliée identique
    (distance 0) ;
  - sinon distance de Damerau-Levenshtein bornée (1 si longueur ≤ 4, sinon 2)
    avec pré-filtre (même première lettre ou même longueur) ;
  - tri `(distance, -fréquence, écart de longueur)`, 5 suggestions maximum.
- **Remplacement** : `Replacement(backspaces = len(mot) + len(séparateur),
  texte = suggestion + séparateur)` avec adaptation de casse (`Ecole`, `ECOLE`).
- **Lexique personnel** : `lexique_personnel.json` dans `%APPDATA%` ; un mot
  personnel n'est jamais corrigé (et prime sur l'autocorrection).
- **Autocorrection** : table fermée `AUTOCORRECT_MAP` (bcp, qd, tjs, svp…) ;
  n'agit que sur les mots absents du lexique. Option `autocorrect_enabled`.
- **Désactivation** : `settings.corrector_enabled` → le contrôleur cesse
  d'alimenter le moteur et efface l'état en attente.

## 5. Presse-papiers (`clipboard/`)

- `ClipboardHistory` : liste (plus récente en tête), `max_entries` (10–200, 50 par
  défaut), doublons consécutifs ignorés, vides ignorés, texte tronqué à 50 000
  caractères, identifiants croissants, horodatage.
- **Persistance** : désactivée par défaut ; `save()` n'écrit que si `persist` est
  vrai (écriture atomique via fichier temporaire + `os.replace`). `configure(False)`
  **supprime** le fichier existant.
- `ClipboardMonitor` (pur) : mémorise la dernière valeur vue, `prime()` évite de
  capturer le presse-papiers présent au démarrage, `ignore()` supprime la capture
  des écritures faites par l'application.
- `ClipboardWatcher` (QObject) : `QTimer` 400 ms → `QtClipboardSource.text()`
  (`QGuiApplication.clipboard()`), émet `entry_added`.
- Coller une entrée : `set_text(entrée)` (avec `ignore`) puis `injector.paste()`
  (Ctrl+V) — une seule injection, pas de vol de focus.

## 6. Dictée (`dictation/`)

- **Audio** : `SoundDeviceRecorder` (PortAudio, 16 kHz mono int16, blocs de
  100 ms) ; `rms_level()` calcule le niveau RMS d'un bloc sans dépendance.
- **Backends** : `FasterWhisperBackend` (modèle `tiny|base|small|medium`, CPU
  int8, WAV temporaire écrit en stdlib `wave`, `vad_filter=True`, langue déduite
  du réglage `language`) ; `UnavailableBackend` (message clair) ; `StaticBackend`
  (tests). Le modèle est mis en cache (`%APPDATA%\ClavierVisuel\models`) et chargé
  paresseusement.
- **Contrôleur** (`DictationController`, QObject) :
  - états `idle → listening → transcribing → idle` (ou `error` transitoire puis
    `idle`), diffusés par `state_changed` ;
  - `start()` refuse si un thread est vivant ; `stop()` termine l'enregistrement
    (transcription ensuite) ; `cancel()` annule sans résultat ;
  - un seul thread `dictation-worker` : boucle de lecture des blocs, seuil de
    parole (`speech_threshold`), arrêt sur silence (`silence_seconds`, défaut
    1,5 s), plafond `max_seconds` (30 s), puis transcription dans le même thread ;
  - les erreurs (code stable + message français) sont émises par
    `error(code, message)` : `no_microphone`, `permission_denied`,
    `engine_unavailable`, `model_missing`, `no_speech`, `transcription_failed` ;
  - **arrêt propre** : `shutdown()` positionne les événements d'arrêt, joint le
    thread (timeout 5 s), ferme l'enregistreur ; appelé par `MainWindow.closeEvent`
    et `AppController.shutdown()`.
- Le texte transcrit (`text_ready`) est inséré par le thread de l'interface via
  `AppController.insert_dictation_text` → `injector.type_text` (une seule fois),
  puis le tampon du correcteur est oublié.

## 7. Réglages et cycle de vie

- `SettingsManager` : validation champ par champ (`validate_settings`), bornage
  (échelle 0,8–1,6 ; opacité 0,4–1,0 ; 10–200 entrées ; 0,6–5,0 s), géométrie
  plausible uniquement, fichier corrompu → valeurs par défaut, écriture atomique,
  écouteurs notifiés avec l'ensemble des champs modifiés.
- `MainWindow` s'abonne aux changements : opacité (`setWindowOpacity`), échelle
  (taille des touches), rangée d'accents, visibilité/bascule des modules
  (démarre/arrête le moniteur du presse-papiers), état du bouton Correcteur.
- Géométrie : sauvegarde différée (500 ms) sur déplacement/redimensionnement et à
  la fermeture ; restauration au démarrage avec vérification d'intersection avec
  les écrans disponibles (sinon recentrage).
- **Instance unique** : `QLockFile` dans `%APPDATA%\ClavierVisuel\instance.lock`.
- **Fermeture** : `closeEvent` → sauvegarde géométrie, arrêt du moniteur,
  `AppController.shutdown()` (dictée, historique, réglages).

## 8. Packaging

- `packaging/clavier_visuel.spec` : PyInstaller one-file, `console=False`,
  icône `assets/icon.ico`, ressource de version `version_info.txt`, données
  embarquées `correction/data/lexique_fr.tsv` et `assets/icon.{ico,png}`.
  Variable `CLAVIER_FULL=1` pour embarquer faster-whisper/sounddevice ; sinon ces
  modules sont exclus (build léger).
- **Binaires livrés** : `dist\ClavierVisuel.exe` = build complet (`CLAVIER_FULL=1`,
  dictée embarquée, ≈ 130 Mo) ; `dist\ClavierVisuel-leger.exe` = variante sans
  moteur de dictée (≈ 35 Mo).
- `packaging/build_windows.ps1` : venv de build, dépendances, PyInstaller,
  puis `dist\ClavierVisuel.exe --self-test --self-test-report …` comme contrôle
  post-build.
- `packaging/install.ps1` : copie dans `%LOCALAPPDATA%\Programs\ClavierVisuel`,
  raccourci menu Démarrer, `-StartWithWindows` (dossier Démarrage),
  `-DesktopShortcut`, entrée de désinstallation HKCU.
- `packaging/installer.iss` : assistant Inno Setup équivalent.
- `--self-test` : vérifie Qt, lexique, clavier (84 touches), une frappe accentuée,
  aller-retour des réglages, historique, saisie `ecole ` → suggestion `école` →
  remplacement (6 retours arrière), puis fermeture — sans afficher de fenêtre
  (`QT_QPA_PLATFORM=offscreen`). Une vérification supplémentaire **non bloquante**
  `dictee` indique si le moteur faster-whisper est embarqué et importable.

## 9. Stratégie de tests

| Fichier | Couverture |
|---|---|
| `tests/test_keymap.py` | structure des rangées, Maj/Verr. Maj/AltGr, touches mortes, actions, tables de composition |
| `tests/test_injector.py` | séquence down/up, ordre des combinaisons, Unicode, retours/tabulations, verrouillage, erreurs, thread unique |
| `tests/test_clipboard_history.py` | modèle, dédup, bornes, persistance on/off, fichier corrompu, moniteur, watcher Qt |
| `tests/test_correction.py` | fold, distance d'édition, suggestions (école, cœur, fenêtre…), élisions, lexique personnel, autocorrection, remplacement |
| `tests/test_settings.py` | défauts, validation/bornes, persistance, écouteurs, fichier corrompu |
| `tests/test_dictation.py` | RMS, WAV, backends, push-to-talk, arrêt auto sur silence, erreurs, annulation, arrêt propre |
| `tests/test_app_controller.py` | une injection par touche, suggestion/remplacement, autocorrection, Ctrl+lettre, presse-papiers, propagation des réglages |
| `tests/test_main_window.py` | drapeaux anti-vol de focus, clics sur touches (QTest), barre de suggestions, panneaux, réglages, dictée de bout en bout, géométrie, fermeture |
| `tests/test_assets.py` | icône ICO, spec PyInstaller, scripts de packaging, sections du README |

Ce qui ne peut pas être vérifié hors Windows (SendInput réel, `WS_EX_NOACTIVATE`,
smartScreen, écran tactile, multi-écrans, Word/Outlook) fait l'objet de la
checklist manuelle `docs/MANUAL_TEST_WINDOWS11.md`.

## 10. Limite de plateforme

- `WinSendInputBackend` n'existe que sous Windows ; hors Windows,
  `make_injector()` retourne un `RecordingBackend` (démonstration/tests).
- Les tests et le self-test tournent hors écran (`QT_QPA_PLATFORM=offscreen`) ;
  ils vérifient la logique, pas le rendu Windows réel.
- L'exécutable Windows est construit avec Python 3.11.18 (python-build-standalone),
  PyInstaller 6.22.3 et **PySide6-Essentials 6.8.3** (les wheels 6.12 importent
  `icuuc.dll`, absent du wheel : `requirements.txt` borne donc `<6.12`).
