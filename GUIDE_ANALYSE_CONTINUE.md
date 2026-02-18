# Guide - Analyse Continue 24/7 🔄

Ce guide explique comment configurer le bot pour **analyser et trader en permanence** sans arrêt.

## Problème Résolu

**Avant** : Le bot s'arrêtait de trader après avoir perdu 10% (max_drawdown_reached)

**Après** : Le bot analyse et trade **en continu 24/7** sans interruption

## Modifications Effectuées

### 1. Max Drawdown Désactivé (Paper Trading)

**Fichier** : [config/settings.py](config/settings.py:46-60)

```python
# Avant
max_drawdown_pct: float = 10.0  # Bot s'arrête après 10% de pertes

# Après
max_drawdown_pct: float = 100.0  # Bot ne s'arrête jamais en paper trading
```

**Pourquoi ?**

En mode **paper trading**, vous testez le bot sans risque réel. Bloquer le bot après 10% de pertes virtuelles n'a pas de sens car :
- Vous voulez voir comment le bot performe sur la durée
- Les pertes ne sont pas réelles
- Vous voulez tester différentes stratégies

**⚠️ Important pour Live Trading** : Quand vous passerez en mode `live`, remettez `max_drawdown_pct: float = 10.0` pour protéger votre capital réel !

### 2. Cooldown Après Perte Désactivé

```python
# Avant
cooldown_after_loss_minutes: int = 15  # Attendre 15 min après une perte

# Après
cooldown_after_loss_minutes: int = 0  # Pas d'attente, trade immédiatement
```

**Pourquoi ?**

Le cooldown force le bot à attendre 15 minutes après une perte avant de re-trader la même crypto. En désactivant cela (valeur 0), le bot peut immédiatement reprendre le trading si une opportunité se présente.

**⚠️ Note** : En live trading, le cooldown peut être utile pour éviter de "chasser" les pertes. À réactiver selon votre stratégie.

## Comment Fonctionne l'Analyse Continue

### Scheduler APScheduler

Le bot utilise **APScheduler** qui tourne en arrière-plan et déclenche les analyses à intervalles réguliers :

```python
# Analyses par timeframe (en parallèle)
- 5m : Toutes les 5 minutes
- 15m : Toutes les 15 minutes
- 1h : Toutes les 60 minutes
- 4h : Toutes les 240 minutes

# Monitoring des positions
- Positions (SL/TP) : Toutes les 30 secondes
```

**Le bot tourne indéfiniment** jusqu'à ce que vous l'arrêtiez avec **Ctrl+C**.

### Cycle d'Analyse Typique (5m)

```
16:00:00 - [info] analysis_cycle_start trigger_tf=5m
16:00:01 - [info] llm_request_sending symbol=BTC/USDT:USDT  ← Parallèle
16:00:01 - [info] llm_request_sending symbol=ETH/USDT:USDT  ← Parallèle
16:00:01 - [info] llm_request_sending symbol=SOL/USDT:USDT  ← Parallèle
16:00:05 - [info] llm_response_received elapsed_seconds=3.2
16:00:05 - [info] llm_response_received elapsed_seconds=3.5
16:00:05 - [info] llm_response_received elapsed_seconds=3.8
...
16:00:45 - [info] analysis_cycle_complete trigger_tf=5m

16:05:00 - [info] analysis_cycle_start trigger_tf=5m  ← Recommence !
...
```

Le bot **ne s'arrête jamais** ! Il boucle indéfiniment.

## Vérifier que le Bot Tourne en Continu

### 1. Logs en Temps Réel

```bash
# Voir les logs en temps réel
tail -f logs/bot.log
```

Vous devriez voir régulièrement :
```
[info] analysis_cycle_start
[info] llm_request_sending
[info] llm_response_received
[info] analysis_cycle_complete
```

### 2. Dashboard Web

Accédez à : `http://localhost:8080`

Le dashboard se met à jour toutes les 2 secondes et affiche :
- Nombre de positions ouvertes
- Balance actuelle
- Derniers signaux
- **Temps depuis la dernière analyse**

Si le bot tourne, vous verrez les signaux se rafraîchir toutes les 5-15 minutes.

### 3. Gestionnaire des Tâches (GPU)

Ouvrez le **Gestionnaire des tâches** (Ctrl+Shift+Esc) → Performance → GPU

L'utilisation du GPU AMD RX5700 devrait **monter régulièrement** (toutes les 5 minutes) quand le LLM analyse.

## Que Faire si le Bot S'Arrête Quand Même ?

### Erreur "bot_halted" dans les logs

Si vous voyez encore :
```
[warning] bot_halted reason=max_drawdown_reached
```

**Solution** : Le fichier [config/settings.py](config/settings.py) n'a pas été rechargé. Relancez le bot :

```bash
python main.py
```

Les nouveaux paramètres (`max_drawdown_pct=100.0`) seront chargés.

### Le Scheduler ne Démarre Pas

**Symptômes** :
- Une seule `analysis_cycle_start` puis plus rien
- Pas de logs après la première analyse

**Solutions** :

1. Vérifiez les logs pour des erreurs :
```bash
tail -50 logs/bot.log
```

2. Vérifiez que le bot n'a pas crashé :
```bash
# Le bot doit toujours tourner
ps aux | grep "python main.py"
```

3. Relancez le bot :
```bash
python main.py
```

### Exception dans _analyze_all_pairs

Si une exception survient pendant l'analyse, le job scheduler peut crasher silencieusement.

**Solution** : Le code a été modifié avec `_analyze_pair_safe()` qui catch toutes les exceptions. Mettez à jour et relancez.

## Réinitialiser le Drawdown Manuellement

Si le bot était déjà en mode "halted" et que vous voulez le réactiver **sans relancer** :

### Option 1 : Via Python Console

```python
from core.engine import TradingEngine
from config.settings import BotSettings

settings = BotSettings()
# Accéder à l'engine running
# engine.risk_manager.reset_drawdown(10000.0)
# engine.risk_manager.halted = False
```

### Option 2 : Relancer le Bot (Plus Simple)

```bash
# Arrêter le bot (Ctrl+C)
# Puis relancer
python main.py
```

Avec `max_drawdown_pct=100.0`, le bot ne sera plus jamais bloqué.

## Configuration Recommandée pour Trading 24/7

### Paper Trading (Mode Test)

```python
# config/settings.py
mode: Literal["paper", "live"] = "paper"
max_drawdown_pct: float = 100.0  # Jamais d'arrêt
cooldown_after_loss_minutes: int = 0  # Pas de cooldown
max_concurrent_positions: int = 6  # Plus de positions
```

### Live Trading (Mode Réel)

```python
# config/settings.py
mode: Literal["paper", "live"] = "live"
max_drawdown_pct: float = 10.0  # Protection stricte !
cooldown_after_loss_minutes: int = 15  # Éviter les pertes en cascade
max_concurrent_positions: int = 3  # Prudence
```

## Monitoring du Bot 24/7

### 1. Logs Rotatifs

Pour éviter que les logs deviennent trop gros :

```bash
# Voir les 100 dernières lignes
tail -100 logs/bot.log

# Nettoyer les vieux logs (optionnel)
# Attention : vous perdrez l'historique !
> logs/bot.log
```

### 2. Dashboard Web

Le dashboard est disponible 24/7 sur `http://localhost:8080`

Consultez-le régulièrement pour voir :
- Performance globale
- Positions ouvertes
- Signaux récents

### 3. Notifications (Futur)

Pour être alerté des trades importants, vous pourrez ajouter :
- Notifications Discord/Telegram
- Emails sur gros gains/pertes
- Alertes SMS

## FAQ

### Le bot analyse-t-il vraiment toutes les cryptos à chaque cycle ?

**Oui !** Avec l'analyse parallèle activée :

```env
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=3
```

Le bot analyse les **15 cryptos en ~60 secondes** toutes les 5 minutes.

### Combien de temps le bot peut-il tourner sans interruption ?

**Indéfiniment** ! Le bot est conçu pour tourner 24/7.

Limitations possibles :
- **Mémoire** : APScheduler peut consommer plus de RAM avec le temps (rare)
- **Connexion API** : Si Binance API timeout (très rare)
- **LM Studio** : Si le serveur LM Studio crash (redémarrez-le)

En pratique, le bot peut tourner **plusieurs jours/semaines** sans problème.

### Que se passe-t-il si mon PC redémarre ?

Le bot **s'arrête** ! Vous devez le relancer manuellement :

```bash
python main.py
```

**Solution** : Configurer un service Windows/Linux pour auto-démarrer le bot (guide avancé).

### Le bot trade-t-il la nuit (heures creuses) ?

**Oui !** Les cryptos tradent 24/7, le bot aussi.

Vous pouvez configurer des plages horaires si vous voulez (fonctionnalité future).

### Comment arrêter proprement le bot ?

**Ctrl+C** dans le terminal où le bot tourne.

Le bot s'arrêtera proprement :
```
[info] keyboard_interrupt
[info] engine_stopped
[info] bot_stopped
```

## Résumé

✅ **Max drawdown = 100%** → Bot ne s'arrête jamais en paper trading
✅ **Cooldown = 0 min** → Trade immédiatement après une perte
✅ **Scheduler APScheduler** → Analyses automatiques à intervalles réguliers
✅ **Analyse parallèle** → 15 cryptos en ~60 secondes
✅ **Mode 24/7** → Tourne indéfiniment jusqu'à Ctrl+C

**Le bot analyse maintenant en permanence !** 🚀

---

**Prochaines étapes** :

1. Lancez le bot : `python main.py`
2. Vérifiez les logs : `tail -f logs/bot.log`
3. Consultez le dashboard : `http://localhost:8080`
4. Laissez tourner et observez les performances !

Bon trading continu ! 📈
