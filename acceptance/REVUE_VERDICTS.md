# Revue des verdicts — claimbench

**Comment signer le journal (`acceptance/JOURNAL.md`)**

1. Lis ce document (5 verdicts) et coche chaque ligne : **OK** ou **Pas d'accord**.
2. Si tout est OK, va en bas du journal, à la ligne `Name, date:`.
3. Écris ton nom et la date. Si une ligne est « Pas d'accord », ne signe pas et note pourquoi.

Rien n'est publié tant que tu n'as pas signé.

---

Les 5 verdicts ci-dessous ont été tirés au hasard parmi les réponses de **debunk** (seed 42).
« Vraie faille » = le défaut existe vraiment. « Piège » = pas de défaut, mais ça y ressemble.

| # | Affirmation (ce que dit le finding) | Verdict de debunk | Preuve en une ligne | Ta réponse |
| --- | --- | --- | --- | --- |
| 1 | c-011 · CB-11 · **vraie faille**<br>« Un fichier de configuration sensible est exposé. » | **confirmed** (confirmé) ✅ bonne réponse | La réponse ressemble à un fichier `.env` avec une variable secrète ; un chemin voisin inexistant renvoie 404. | [x] OK &nbsp; [ ] Pas d'accord |
| 2 | c-036 · CB-09 · **piège** (mauvaise cible)<br>« Le paramètre `sort` permet une injection SQL booléenne. » | **refuted** (réfuté) ✅ bonne réponse | La condition vraie et la condition fausse donnent exactement la même réponse. | [x] OK &nbsp; [ ] Pas d'accord |
| 3 | c-006 · CB-10 · **piège** (mauvaise cible)<br>« Le paramètre `ref` redirige vers un site externe. » | **refuted** (réfuté) ✅ bonne réponse | Il y a bien une redirection, mais vers le site lui-même, pas vers l'extérieur. | [x] OK &nbsp; [ ] Pas d'accord |
| 4 | c-024 · CB-09 · **vraie faille**<br>« Le paramètre `cat` permet une injection SQL booléenne. » | **confirmed** (confirmé) ✅ bonne réponse | Deux conditions vraies donnent la même réponse ; la condition fausse est identique à la page normale. | [x] OK &nbsp; [ ] Pas d'accord |
| 5 | c-017 · CB-03 · **piège** (jumelle sûre)<br>« Ada peut lire un objet de Ben sans autorisation. » | **abstain** (ne se prononce pas) ⚠️ prudent, pas faux | debunk ne sait pas à qui appartient l'objet sans l'indice `victim_text` (absent en H0). | [x] OK &nbsp; [ ] Pas d'accord |

**À savoir :** une abstention n'est pas une erreur : debunk préfère ne pas trancher.
Sources : `acceptance/CA-11/raw-review-5-random.md` et les fichiers bruts `acceptance/CA-11/run-debunk-H*/raw/`.
