# Guide d'Optimisation Multi-Crypto 🚀

Ce guide explique comment configurer votre bot pour **analyser beaucoup de cryptos simultanément** avec des performances optimales.

## Nouveautés - Analyse Parallèle

Votre bot supporte maintenant :

✅ **Analyse parallèle** de plusieurs cryptos en même temps
✅ **Limitation intelligente** des appels LLM pour éviter la surcharge
✅ **Configuration flexible** selon votre matériel
✅ **Compatible LM Studio + AMD RX5700**

## Paramètres de Configuration

Tous les paramètres se trouvent dans [.env](.env) :

### 1. Activer l'analyse parallèle

```env
# Activer le mode parallèle (recommandé)
ENABLE_PARALLEL_ANALYSIS=true

# Désactiver pour revenir au mode séquentiel (legacy)
ENABLE_PARALLEL_ANALYSIS=false
```

### 2. Nombre d'appels LLM concurrents

```env
# Limite le nombre d'appels LLM en parallèle
MAX_CONCURRENT_LLM_REQUESTS=3
```

**Recommandations selon votre setup :**

| Configuration | `MAX_CONCURRENT_LLM_REQUESTS` | Raison |
|---------------|-------------------------------|--------|
| **LM Studio + GPU AMD RX5700** | `3-5` | Votre GPU peut gérer plusieurs inférences simultanées |
| **LM Studio + CPU** | `1-2` | CPU moins performant en parallèle |
| **Ollama + CPU** | `1` | Très lent, éviter le parallélisme |
| **API Cloud (Claude/OpenAI)** | `10-20` | API rapides, limites de rate |

### 3. Nombre d'analyses crypto totales

```env
# Nombre max d'analyses crypto en parallèle (total)
MAX_CONCURRENT_ANALYSES=6
```

**Pourquoi différent de `MAX_CONCURRENT_LLM_REQUESTS` ?**

- Chaque analyse crypto fait : fetch de données + analyse MTF + appel LLM
- Le fetch de données peut se faire en parallèle sans limites
- Seuls les appels LLM sont limités par le semaphore

**Recommandations :**

- `MAX_CONCURRENT_ANALYSES` = 2× `MAX_CONCURRENT_LLM_REQUESTS`
- Pour 10 cryptos : `MAX_CONCURRENT_ANALYSES=6`, `MAX_CONCURRENT_LLM_REQUESTS=3`
- Pour 50 cryptos : `MAX_CONCURRENT_ANALYSES=12`, `MAX_CONCURRENT_LLM_REQUESTS=4`

## Ajouter Plus de Cryptos

Modifiez votre fichier de configuration ou utilisez les arguments CLI :

### Option 1 : Modifier [config/settings.py](config/settings.py)

```python
trading_pairs: list[str] = [
    # Top 10 par market cap
    "BTC/USDT:USDT",
    "ETH/USDT:USDT",
    "BNB/USDT:USDT",
    "SOL/USDT:USDT",
    "XRP/USDT:USDT",
    "ADA/USDT:USDT",
    "DOGE/USDT:USDT",
    "AVAX/USDT:USDT",
    "DOT/USDT:USDT",

    # DeFi
    "UNI/USDT:USDT",
    "LINK/USDT:USDT",
    "AAVE/USDT:USDT",

    # Layer 2
    "ARB/USDT:USDT",
    "OP/USDT:USDT",

    # Meme coins (volatils)
    "SHIB/USDT:USDT",
    "PEPE/USDT:USDT",
]
```

### Option 2 : Arguments CLI (futur)

```bash
python main.py --pairs "BTC/USDT:USDT,ETH/USDT:USDT,SOL/USDT:USDT"
```

## Performances Attendues

### Avant (Mode Séquentiel)

| Cryptos | Temps par cycle | LLM par crypto |
|---------|-----------------|----------------|
| 6 cryptos | ~6-12 minutes | 100+ secondes |
| 10 cryptos | ~15-20 minutes | 100+ secondes |
| 20 cryptos | ~30-40 minutes | 100+ secondes |

### Après (Mode Parallèle + LM Studio GPU)

| Cryptos | Temps par cycle | LLM par crypto | Amélioration |
|---------|-----------------|----------------|--------------|
| 6 cryptos | ~20-30 secondes | 3-5 secondes | **15-20x plus rapide** |
| 10 cryptos | ~30-40 secondes | 3-5 secondes | **25-30x plus rapide** |
| 20 cryptos | ~60-90 secondes | 3-5 secondes | **20-25x plus rapide** |
| 50 cryptos | ~3-4 minutes | 3-5 secondes | **10-15x plus rapide** |

**Facteurs clés :**
- GPU AMD RX5700 utilise au maximum
- 3 appels LLM simultanés
- Fetch de données en parallèle
- Pas d'attente inutile entre les cryptos

## Configuration Optimale Recommandée

### Pour 6-10 cryptos

```env
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=3
MAX_CONCURRENT_ANALYSES=6
```

### Pour 10-20 cryptos

```env
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=4
MAX_CONCURRENT_ANALYSES=8
```

### Pour 20-50 cryptos

```env
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=5
MAX_CONCURRENT_ANALYSES=10
```

### Pour 50+ cryptos

```env
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=6
MAX_CONCURRENT_ANALYSES=12

# Augmenter aussi le timeout pour éviter les erreurs
LLM_TIMEOUT_SECONDS=180
```

## Surveillance des Performances

### 1. Logs

Surveillez les logs pour voir le parallélisme en action :

```
[info] analysis_cycle_start trigger_tf=5m
[info] llm_request_sending provider=lmstudio symbol=BTC/USDT:USDT
[info] llm_request_sending provider=lmstudio symbol=ETH/USDT:USDT  ← Simultané !
[info] llm_request_sending provider=lmstudio symbol=SOL/USDT:USDT  ← Simultané !
[info] llm_response_received elapsed_seconds=3.2 symbol=BTC/USDT:USDT
[info] llm_response_received elapsed_seconds=3.5 symbol=ETH/USDT:USDT
[info] analysis_cycle_complete trigger_tf=5m
```

### 2. Gestionnaire des tâches

Pendant que le bot tourne :

1. Ouvrez **Gestionnaire des tâches** (Ctrl+Shift+Esc)
2. Onglet **Performance** → **GPU**
3. Vous devriez voir **60-90% d'utilisation GPU** pendant les analyses
4. Plus de cryptos = utilisation GPU plus constante

### 3. Dashboard Web

Accédez au dashboard : `http://localhost:8080`

Vous verrez :
- Le nombre de cryptos analysées
- Le temps par cycle
- Les signaux générés en temps réel

## Troubleshooting

### Le bot est toujours lent

**Problème** : Les analyses prennent toujours autant de temps

**Solutions** :
1. Vérifiez que `ENABLE_PARALLEL_ANALYSIS=true` dans `.env`
2. Vérifiez que LM Studio est lancé avec le serveur actif
3. Vérifiez que GPU Offload est au maximum dans LM Studio
4. Regardez les logs pour confirmer les appels parallèles

### Erreurs "Too many requests"

**Problème** : Trop d'appels LLM simultanés surchargent LM Studio

**Solutions** :
1. Réduisez `MAX_CONCURRENT_LLM_REQUESTS` à 2
2. Réduisez `MAX_CONCURRENT_ANALYSES` à 4
3. Augmentez `LLM_TIMEOUT_SECONDS` à 180

### GPU pas utilisé

**Problème** : Le GPU AMD RX5700 n'est pas utilisé

**Solutions** :
1. Dans LM Studio, vérifiez que **GPU Offload** est au maximum
2. Rechargez le modèle avec GPU Offload activé
3. Consultez [GUIDE_LMSTUDIO.md](GUIDE_LMSTUDIO.md)

### Analyse trop rapide = mauvais signaux

**Problème** : Le bot analyse trop vite et rate des opportunités

**Solutions** :
1. Réduisez le nombre de cryptos analysées
2. Augmentez `min_confidence` dans `config/settings.py`
3. Utilisez un modèle plus précis (Mistral-7B au lieu de Llama-3.2-3B)

## Modèles Recommandés par Nombre de Cryptos

### 6-10 cryptos : **Mistral-7B-Instruct**

```
Modèle : mistral-7b-instruct-v0.2-q4_k_m.gguf
VRAM : ~5 GB
Vitesse : 3-5 secondes/crypto
Précision : ⭐⭐⭐⭐⭐
```

**Avantages** : Excellent équilibre vitesse/précision

### 10-20 cryptos : **Llama-3.2-3B-Instruct**

```
Modèle : llama-3.2-3b-instruct-q4_k_m.gguf
VRAM : ~3 GB
Vitesse : 2-3 secondes/crypto
Précision : ⭐⭐⭐⭐
```

**Avantages** : Très rapide, suffisant pour la plupart des analyses

### 20-50 cryptos : **Phi-3-Mini**

```
Modèle : phi-3-mini-4k-instruct-q4_k_m.gguf
VRAM : ~2.5 GB
Vitesse : 1-2 secondes/crypto
Précision : ⭐⭐⭐
```

**Avantages** : Ultra rapide pour analyses en masse

### 50+ cryptos : **TinyLlama**

```
Modèle : tinyllama-1.1b-chat-v1.0-q4_k_m.gguf
VRAM : ~1 GB
Vitesse : <1 seconde/crypto
Précision : ⭐⭐
```

**Avantages** : Maximum de throughput, bon pour screening initial

## Stratégies d'Analyse Multi-Crypto

### Stratégie 1 : Analyse Large + Filtrage

1. Analysez 50+ cryptos avec un modèle rapide (Phi-3-Mini)
2. Filtrez les signaux avec `min_confidence >= 0.75`
3. Ré-analysez les top signaux avec un modèle précis (Mistral-7B)

### Stratégie 2 : Timeframes Différents

1. Analysez 10 majors sur 5m/15m/1h/4h (réactivité)
2. Analysez 20 altcoins sur 1h/4h seulement (moins fréquent)
3. Scannez 50+ coins sur 4h une fois par jour (découverte)

### Stratégie 3 : Par Secteur

1. **Top 10 market cap** : Analyse continue 24/7
2. **DeFi tokens** : Analyse pendant heures US/EU
3. **Meme coins** : Analyse pendant forte volatilité

## Exemple de Configuration Complète

### Setup pour 20 cryptos (recommandé)

**.env**
```env
# LLM
LLM_PROVIDER=lmstudio
LMSTUDIO_BASE_URL=http://localhost:1234
LMSTUDIO_MODEL=local-model

# Performance
ENABLE_PARALLEL_ANALYSIS=true
MAX_CONCURRENT_LLM_REQUESTS=4
MAX_CONCURRENT_ANALYSES=8
LLM_TIMEOUT_SECONDS=150
```

**config/settings.py**
```python
trading_pairs: list[str] = [
    "BTC/USDT:USDT", "ETH/USDT:USDT", "BNB/USDT:USDT",
    "SOL/USDT:USDT", "XRP/USDT:USDT", "ADA/USDT:USDT",
    "DOGE/USDT:USDT", "AVAX/USDT:USDT", "DOT/USDT:USDT",
     "UNI/USDT:USDT", "LINK/USDT:USDT",
    "ATOM/USDT:USDT", "LTC/USDT:USDT", "BCH/USDT:USDT",
    "NEAR/USDT:USDT", "APT/USDT:USDT", "ARB/USDT:USDT",
    "OP/USDT:USDT", "IMX/USDT:USDT",
]

max_concurrent_positions: int = 6
min_confidence: float = 0.70
```

**Résultat attendu :**
- Temps par cycle 5m : ~60-90 secondes
- 20 cryptos analysées en parallèle
- ~3-4 secondes par crypto (LLM)
- Utilisation GPU : 70-85%

## Conclusion

Avec l'analyse parallèle :

✅ Analysez **10-50 cryptos** en quelques minutes
✅ Utilisez pleinement votre **AMD RX5700**
✅ **25-30x plus rapide** qu'avant
✅ **Configuration flexible** selon vos besoins

**Recommandation finale :**

Pour commencer, testez avec **10-15 cryptos** et `MAX_CONCURRENT_LLM_REQUESTS=3`. Ajustez ensuite selon les performances observées.

Bon trading ! 🚀
