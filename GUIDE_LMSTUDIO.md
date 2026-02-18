# Guide d'installation LM Studio pour AMD RX5700

Ce guide vous explique comment installer et configurer **LM Studio** pour utiliser votre **AMD RX5700** avec le bot de trading.

## Pourquoi LM Studio ?

- ✅ **Support AMD RX5700** via Vulkan/DirectML sur Windows
- ✅ **Interface graphique** simple et intuitive
- ✅ **Gratuit** et local (pas de frais API)
- ✅ **Rapide** avec accélération GPU

## Étape 1 : Télécharger et installer LM Studio

1. Visitez le site officiel : [https://lmstudio.ai/](https://lmstudio.ai/)
2. Cliquez sur **"Download for Windows"**
3. Installez l'application (installation standard Windows)
4. Lancez LM Studio

## Étape 2 : Télécharger un modèle

Une fois LM Studio ouvert :

1. Allez dans l'onglet **"Search"** (icône de loupe)
2. Recherchez un modèle adapté :

### Modèles recommandés (du plus rapide au plus précis) :

#### Pour AMD RX5700 (8 GB VRAM) :

| Modèle | Taille | Vitesse | Précision | VRAM |
|--------|--------|---------|-----------|------|
| **Llama-3.2-3B-Instruct** (GGUF Q4) | ~2 GB | ⚡⚡⚡ Très rapide | ⭐⭐⭐ Bon | ~3 GB |
| **Mistral-7B-Instruct** (GGUF Q4) | ~4 GB | ⚡⚡ Rapide | ⭐⭐⭐⭐ Très bon | ~5 GB |
| **Phi-3-Mini-4k-Instruct** (GGUF Q4) | ~2.5 GB | ⚡⚡⚡ Très rapide | ⭐⭐⭐ Bon | ~3.5 GB |

#### Instructions :
- Cherchez par exemple : **"llama-3.2-3b-instruct"**
- Sélectionnez une version **GGUF** avec quantization **Q4_K_M** ou **Q5_K_M**
- Cliquez sur **"Download"**
- Attendez la fin du téléchargement

**Recommandation** : Commencez avec **Llama-3.2-3B** pour tester, puis passez à Mistral-7B si vous voulez plus de précision.

## Étape 3 : Charger le modèle

1. Allez dans l'onglet **"Chat"** (icône de bulle)
2. Cliquez sur **"Select a model to load"** en haut
3. Choisissez le modèle que vous venez de télécharger
4. Dans les paramètres :
   - **GPU Offload** : Mettez au **maximum** (pour utiliser votre AMD RX5700)
   - **Context Length** : 4096 minimum
   - **Temperature** : Laissez par défaut (sera contrôlé par le bot)
5. Cliquez sur **"Load"**

**IMPORTANT** : Vérifiez que "GPU Offload" est activé au maximum pour utiliser votre carte AMD !

## Étape 4 : Démarrer le serveur local

1. Allez dans l'onglet **"Local Server"** (icône de serveur)
2. Cliquez sur **"Start Server"**
3. Vérifiez que le serveur tourne sur `http://localhost:1234`
4. Laissez LM Studio ouvert en arrière-plan

## Étape 5 : Configurer votre bot

Votre fichier `.env` a déjà été mis à jour. Vérifiez simplement :

```env
LLM_PROVIDER=lmstudio
LMSTUDIO_BASE_URL=http://localhost:1234
LMSTUDIO_MODEL=local-model
```

**Note** : `LMSTUDIO_MODEL=local-model` fonctionne pour n'importe quel modèle chargé dans LM Studio.

## Étape 6 : Tester le bot

Lancez votre bot :

```bash
python main.py
```

ou avec l'interface web :

```bash
python main.py --port 8080
```

### Vérification :

Dans les logs, vous devriez voir :
```
[info] llm_connected provider=lmstudio models_available=['local-model']
[info] llm_request_sending provider=lmstudio model=local-model
[info] llm_response_received provider=lmstudio elapsed_seconds=3.5
```

Si `elapsed_seconds` est maintenant entre **2-10 secondes** au lieu de 100+ secondes, félicitations ! 🎉

## Étape 7 : Vérifier l'utilisation du GPU

Pendant que le bot tourne :

1. Ouvrez le **Gestionnaire des tâches** Windows (Ctrl+Shift+Esc)
2. Allez dans l'onglet **"Performance"**
3. Regardez **"GPU 0"** ou **"AMD Radeon RX5700"**
4. Vous devriez voir l'utilisation du GPU monter pendant les analyses

## Dépannage

### Le bot dit "llm_not_available"

- Vérifiez que LM Studio est ouvert
- Vérifiez que le serveur local est démarré (onglet "Local Server")
- Vérifiez qu'un modèle est chargé

### Les réponses sont toujours lentes

- Vérifiez que **GPU Offload** est au maximum dans LM Studio
- Essayez un modèle plus petit (Llama-3.2-3B au lieu de Mistral-7B)
- Vérifiez dans le Gestionnaire des tâches que le GPU est utilisé

### Erreur "Connection refused"

- Vérifiez que l'URL dans `.env` est correcte : `http://localhost:1234`
- Redémarrez le serveur dans LM Studio

### Le bot renvoie des réponses invalides

- Assurez-vous que le modèle supporte le format JSON
- Essayez un autre modèle (Mistral-7B est excellent pour le JSON)

## Comparaison de performance

Avec AMD RX5700 :

| Configuration | Temps de réponse | Qualité |
|--------------|------------------|---------|
| Ollama (CPU) | 100-180 secondes | Bon |
| LM Studio + Llama-3.2-3B (GPU) | 2-5 secondes | Bon |
| LM Studio + Mistral-7B (GPU) | 5-10 secondes | Très bon |

## Passer d'un modèle à l'autre

Vous pouvez facilement changer de modèle dans LM Studio :

1. Arrêtez le serveur local
2. Chargez un autre modèle (onglet Chat)
3. Redémarrez le serveur local
4. Relancez votre bot

Aucune modification de code n'est nécessaire !

## Revenir à Ollama

Si vous voulez revenir à Ollama :

1. Modifiez `.env` :
   ```env
   LLM_PROVIDER=ollama
   ```
2. Relancez le bot

## Support et ressources

- Site officiel : [https://lmstudio.ai/](https://lmstudio.ai/)
- Documentation : [https://lmstudio.ai/docs](https://lmstudio.ai/docs)
- Discord LM Studio : [https://discord.gg/lmstudio](https://discord.gg/lmstudio)

---

**Astuce** : Pour le trading, Mistral-7B offre le meilleur équilibre entre vitesse et précision d'analyse. Llama-3.2-3B est parfait pour débuter et tester rapidement.

Bon trading ! 🚀
