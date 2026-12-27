# Rapport de tests — Clavier Visuel FR 1.0.0

## 1. Résumé

| Vérification | Résultat |
|---|---|
| Suite `pytest` (tests unitaires + intégration, Qt hors écran) | **209 tests — tous réussis** (0 échec) |
| Auto-test de l'exécutable Linux construit par PyInstaller (`--self-test`) | **ok: true** (10/10 vérifications) |
| Auto-test de l'exécutable Windows **complet** (`dist\ClavierVisuel.exe --self-test`, sous Wine 10.0) | **ok: true** (10/10 vérifications + `dictee` = « faster-whisper importé », plateforme Qt « windows ») |
| Auto-test de l'exécutable Windows **léger** (`dist\ClavierVisuel-leger.exe --self-test`, sous Wine 10.0) | **ok: true** (10/10, `dictee` informationnel `false`) |
| Test de fumée des sources (`python -m app --self-test`) | **ok: true** (10/10) |
| Recette manuelle Windows 11 (focus réel, Word/Outlook, tactile, multi-écrans, redémarrage) | **à dérouler** — checklist `docs/MANUAL_TEST_WINDOWS11.md` (non exécutable dans cet environnement Linux) |

## 2. Environnement d'exécution

| Élément | Version |
|---|---|
| Tests Python | CPython 3.12.15 (venv de développement, Linux) |
| PySide6 (tests) | PySide6-Essentials 6.12.1, plateforme `offscreen` |
| pytest | 9.2.0 (+ pytest-timeout 2.4.0) |
| Construction de l'exécutable Windows | Wine 10.0 ; CPython 3.11.18 (python-build-standalone) ; PyInstaller 6.22.3 ; PySide6-Essentials 6.8.3 ; (build complet) faster-whisper 1.2.1, CTranslate2 4.9.5, av 18.1.1, onnxruntime 1.32.0, sounddevice 0.5.6, numpy 1.26.4 |
| Machine de test | conteneur Linux x86-64 (pas de Windows 11 disponible) |

## 3. Suite de tests

Commande : `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q`

| Fichier | Nb | Objet |
|---|---:|---|
| `tests/test_keymap.py` | 31 | disposition AZERTY déclarative (84 touches), Maj / Verr. Maj / AltGr, touches mortes (^ ¨ ´ ` ~), actions, composition, table de composition |
| `tests/test_injector.py` | 16 | point d'injection unique : ordre down/up, combinaisons, Unicode, `\n`/`\t`, Retour arrière, raccourcis, verrouillage thread, erreurs, repli hors Windows |
| `tests/test_clipboard_history.py` | 20 | historique (dédup, bornes, aperçu, horodatage), persistance activée/désactivée/supprimée, fichier corrompu, moniteur, watcher Qt |
| `tests/test_correction.py` | 32 | `fold`, Damerau-Levenshtein, suggestions (`ecole`→`école`, `coeur`→`cœur`, `fenetre`→`fenêtre`, `vraimment`→`vraiment`), élisions, lexique personnel, autocorrection, remplacement (casse, séparateur) |
| `tests/test_settings.py` | 12 | défauts, bornage, validation, persistance atomique, écouteurs, fichier corrompu, reset |
| `tests/test_dictation.py` | 16 | RMS, WAV, backends, push-to-talk, arrêt automatique sur silence, langue, erreurs (micro absent, modèle, vide, backend), annulation, arrêt propre du thread |
| `tests/test_app_controller.py` | 30 | une injection par touche (aucun doublon), suggestion + remplacement (6 retours arrière), autocorrection, Ctrl+lettre, flèches étendues, presse-papiers (coller = 1 Ctrl+V), dictée insérée une fois, propagation des réglages |
| `tests/test_main_window.py` | 37 | drapeaux anti-vol de focus (`WindowDoesNotAcceptFocus`, `WA_ShowWithoutActivating`, `NoFocus` partout), clics réels QTest, barre de suggestions, panneaux, réglages (échelle, opacité, modules), dictée de bout en bout, géométrie mémorisée/restaurée, fermeture propre |
| `tests/test_assets.py` | 15 | icône ICO multi-tailles, spec PyInstaller, ressource de version, scripts `build_windows.ps1`/`install.ps1`/`uninstall.ps1`/`installer.iss`, README, checklist, architecture, licences |

Sortie : `209 passed`.

Stabilité : 6 exécutions complètes consécutives sans échec après correction d'une
course dans `DictationController._fail` (l'état repasse à `idle` *avant*
l'émission du signal `error`, sinon le test `test_backend_error_reported`
observait parfois l'état transitoire `error`).

### Points clés couverts par les tests

- **Un seul point d'injection** : `test_typing_injects_once_per_key`,
  `test_click_key_injects_text_once`, `test_apply_suggestion_replaces_exactly`,
  `test_single_injection_point`.
- **Pas de vol de focus** : `test_window_flags_prevent_focus_stealing`,
  `test_all_key_buttons_have_no_focus`, `test_clicking_key_does_not_grab_focus`.
- **Pas de double injection** : comptage exact des événements backend
  (`backend.count("text")`, `key_downs(VK_BACK)`), répétition
  (`test_repeated_press_emits_once_per_press`), dictée
  (`test_dictation_button_full_flow` : `backend.count("text") == 1`).
- **Arrêt propre des threads** : `test_cancel_discards_result`,
  `test_shutdown_stops_thread`, `test_close_stops_dictation_and_saves`
  (fermeture < 3 s, thread mort, enregistreur fermé).
- **Persistance / confidentialité** : `test_no_disk_write_when_persistence_disabled`,
  `test_disable_persistence_deletes_file`,
  `test_corrupted_file_falls_back_to_defaults`.

## 4. Auto-test de l'exécutable (`--self-test`)

L'auto-test construit l'application réelle (Qt, contrôleur, fenêtre) avec un
backend d'injection enregistreur, sans afficher de fenêtre, et vérifie :

| Vérification | Attendu | Windows exe (Wine) | Linux exe |
|---|---|---|---|
| `qt` | QApplication créée | ok (plateforme `windows`) | ok (`offscreen`) |
| `lexique` | > 50 000 formes | ok (90 000) | ok (90 000) |
| `clavier` | ≥ 80 touches | ok (84) | ok (84) |
| `touche_acute` | « é » | ok | ok |
| `reglages` | aller-retour JSON | ok | ok |
| `presse_papiers` | dédup + ordre | ok (`["deux","un"]`) | ok |
| `saisie` | `ecole ` | ok | ok |
| `suggestion` | `école` en tête | ok | ok |
| `remplacement` | `ecole école `, 6 retours arrière | ok | ok |
| `fermeture` | fenêtre fermée, threads arrêtés | ok | ok |
| `dictee` *(informationnelle, non bloquante)* | moteur embarqué : `import faster_whisper` | build complet : ok « faster-whisper importé » ; build léger : non (attendu) | non (non installé dans le venv de test) |

> Les 10 vérifications `ok` de la colonne « Windows exe (Wine) » conditionnent le
> code de sortie ; `dictee` est un simple renseignement (le build léger doit rester
> valide sans moteur de dictée).

## 5. Exécutables Windows

Deux variantes sont livrées, construites depuis les mêmes sources sous Wine 10.0
(CPython 3.11.18, PyInstaller 6.22.3, PySide6-Essentials 6.8.3).

| Propriété | `dist/ClavierVisuel.exe` (livré) | `dist/ClavierVisuel-leger.exe` |
|---|---|---|
| Variante | **build complet** (`CLAVIER_FULL=1`) : dictée embarquée | build léger (`CLAVIER_FULL=0`) |
| Taille | 132 938 131 octets (≈ 126,8 Mio) | 35 844 424 octets (≈ 34,2 Mio) |
| SHA-256 | `4b16347b5b0c1e44b25e3b089fb9bd93ce106805b552c9e7e146241c05ed35d0` | `190c9ed48c0c063ce30a720f14277e6936fc6e9ef2cb49fbcaf2770cd6aa26e0` |
| Contenu | Python 3.11.18, PySide6-Essentials 6.8.3 (QtCore/QtGui/QtWidgets + plugins `platforms`), lexique `lexique_fr.tsv`, icônes, icône et version Windows, **faster-whisper 1.2.1 / CTranslate2 4.9.5 / av / onnxruntime / sounddevice / numpy 1.26.4** | idem sans les modules de dictée |
| Vérification | `--self-test` → code 0, `"ok": true`, `dictee` = « faster-whisper importé » (voir §4) | `--self-test` → code 0, `"ok": true`, `dictee` informationnel à `false` |

Format des deux binaires : PE32+ exécutable Windows 6.00 (GUI), x86-64, 7 sections.
Rapports d'auto-test : `docs/selftest-windows.json` (complet),
`docs/selftest-windows-leger.json` (léger).

> **Non vérifié dans cet environnement** : exécution sur un Windows 11 physique
> (SendInput réel, `WS_EX_NOACTIVATE`, SmartScreen, Word/Outlook, écran tactile,
> multi-écrans, redémarrage) et téléchargement/chargement réel du modèle de dictée
> (aucun micro ni réseau Hugging Face testé ici ; seul l'import du moteur dans
> l'exécutable gelé est vérifié). Ces points relèvent de la checklist manuelle
> `docs/MANUAL_TEST_WINDOWS11.md`.

## 6. Limites connues relevées pendant les tests

1. **PySide6 6.12** (wheels `win_amd64`) importe `icuuc.dll`, absent du wheel :
   l'exécutable ne démarre pas. Les tests Linux passent avec 6.12.1, mais le
   packaging Windows est épinglé à `PySide6-Essentials>=6.8,<6.12` (6.8.3 retenu).
2. **numpy 2.x sous Wine** : l'import de numpy 2.4.6 échoue dans Wine 10.0
   (`unimplemented function ucrtbase.dll.crealf`). L'environnement de build Wine
   épingle donc **numpy 1.26.4** pour produire le build complet ; sur un Windows 11
   réel, numpy ≥ 2 devrait fonctionner mais n'a pas été vérifié ici.
3. **`SendInput` bloqué vers les applications élevées** (UIPI) : comportement
   Windows documenté (README, § Dépannage).
4. **Dictée** : arrêt automatique après 30 s, seuil de silence 0,6–5,0 s, modèle
   (~470 Mo pour `small`) téléchargé au premier usage (connexion requise une fois),
   précision variable selon micro/modèle — documenté au README.
5. **Correcteur** : ne voit que les frappes du clavier virtuel (par conception) ;
   une édition au clavier physique ou un collage n'alimente pas le suivi du mot.
6. **`DictationController._fail`** : l'état repasse à `idle` avant l'émission de
   `error` (corrigé pendant cette phase, voir §3) — un abonné au signal `error`
   observe donc toujours un contrôleur prêt à redémarrer.

## 7. Reproduire

```bash
# tests (Linux/macOS, hors écran)
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt -r requirements-dev.txt pytest pytest-timeout pillow
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
QT_QPA_PLATFORM=offscreen .venv/bin/python -m app --self-test
```

```powershell
# Windows : tests, build, auto-test, installation
.venv\Scripts\python -m pytest
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1 -Clean
powershell -ExecutionPolicy Bypass -File packaging\install.ps1 -StartWithWindows
```
