# Guide de Configuration API Binance pour Trading Live

## Problème Actuel

Erreur: `{"code":-2015,"msg":"Invalid API-key, IP, or permissions for action"}`

Cela signifie que vos clés API n'ont **PAS** les permissions correctes pour trader sur Binance Futures.

---

## Solution Étape par Étape

### Étape 1: Supprimer l'Ancienne Clé API

1. Allez sur [Binance.com](https://www.binance.com)
2. Connectez-vous
3. En haut à droite: **Icône utilisateur** → **API Management**
4. Trouvez votre clé API actuelle (celle qui commence par `YfqypE2Mxj...`)
5. Cliquez sur **Delete** pour la supprimer
6. Confirmez la suppression (code 2FA si activé)

**Pourquoi ?** Il est plus simple de recréer une nouvelle clé avec les bonnes permissions que de modifier l'ancienne.

---

### Étape 2: Créer une Nouvelle Clé API

1. Sur la page **API Management**, cliquez sur **Create API**
2. Choisissez **System generated** (recommandé)
3. Donnez un nom: `TradingBot` (ou autre nom descriptif)
4. Entrez votre code 2FA si demandé
5. Cliquez sur **Next**

---

### Étape 3: Configurer les Permissions (IMPORTANT!)

**ATTENTION:** Cochez **SEULEMENT** ces 2 permissions:

```
[X] Enable Reading         ← Lecture du compte et des positions
[X] Enable Futures         ← Trading sur Binance Futures (lecture + écriture)
[ ] Enable Spot & Margin Trading     ← NE PAS COCHER!
[ ] Enable Margin          ← NE PAS COCHER!
[ ] Enable Withdrawals     ← NE PAS COCHER!
```

**Explication:**
- ✅ **Enable Reading**: Permet de lire votre solde, vos positions, les prix
- ✅ **Enable Futures**: Permet de trader sur Binance USD-M Futures (ce dont nous avons besoin)
- ❌ **Enable Spot & Margin**: PAS nécessaire pour le bot (et ajoute des risques)
- ❌ **Enable Withdrawals**: JAMAIS nécessaire pour un bot de trading!

---

### Étape 4: Restrictions IP (Recommandé pour la Sécurité)

**Option A: Sans Restriction (Plus Simple)**
```
( ) Restrict access to trusted IPs only
(•) Unrestricted
```

**Option B: Avec Restriction IP (Plus Sécurisé)**

1. Cochez **Restrict access to trusted IPs only**
2. Ajoutez votre IP publique actuelle

Pour connaître votre IP, exécutez:
```bash
python -c "import requests; print(requests.get('https://api.ipify.org').text)"
```

Ou visitez: https://www.whatismyip.com/

**Note:** Si votre IP change (connexion mobile, redémarrage router), vous devrez la mettre à jour sur Binance.

---

### Étape 5: Sauvegarder les Clés

1. Cliquez sur **Submit**
2. **COPIEZ IMMÉDIATEMENT** la clé API et le Secret
3. ⚠️ **Le Secret ne sera affiché qu'UNE SEULE FOIS!**

```
API Key: kf7RR3...  (visible dans API Management)
Secret:  Lx9nW...   (NOTEZ-LE MAINTENANT!)
```

---

### Étape 6: Mettre à Jour le Fichier .env

1. Ouvrez `botTrading/.env` dans un éditeur de texte
2. Remplacez les anciennes clés par les nouvelles:

```env
BINANCE_API_KEY=VOTRE_NOUVELLE_CLE_API_ICI
BINANCE_API_SECRET=VOTRE_NOUVEAU_SECRET_ICI
BINANCE_TESTNET=false
MODE=live
```

3. **Sauvegardez le fichier**
4. ⚠️ **Ne partagez JAMAIS ces clés avec personne!**

---

### Étape 7: Attendre l'Activation (Important!)

**Binance peut prendre 2-5 minutes pour activer une nouvelle clé API.**

1. Après avoir créé la clé, **ATTENDEZ 3 MINUTES**
2. Ne lancez pas le bot immédiatement

☕ Prenez un café pendant ce temps.

---

### Étape 8: Tester les Permissions

Exécutez le script de test:

```bash
cd botTrading
python test_futures_only.py
```

**Résultat attendu:**
```
[TEST 1] Lecture du compte Futures...
OK - Balance USDT:
  Total: 100.5
  Disponible: 100.5

[TEST 2] Lecture des positions Futures...
OK - Positions ouvertes: 0

[TEST 3] Test de modification du levier...
OK - Permission d'ecriture Futures confirmee

[TEST 4] Lecture des donnees de marche...
OK - Prix BTC/USDT: $96,234.50

RESULTAT: TOUS LES TESTS ONT REUSSI!
```

**Si ça échoue encore:**
- Vérifiez que vous avez attendu 3 minutes
- Vérifiez que les clés dans `.env` sont exactes (pas d'espaces avant/après)
- Vérifiez votre IP si vous avez activé les restrictions IP
- Essayez de supprimer et recréer la clé

---

### Étape 9: Transférer des USDT vers Futures

Avant de pouvoir trader, vous devez avoir des USDT dans votre **compte Futures**.

1. Sur Binance, allez dans **Wallet** → **Futures**
2. Cliquez sur **Transfer** (Transfert)
3. Sélectionnez:
   - From: **Spot Wallet** (ou Funding)
   - To: **USD-M Futures**
   - Coin: **USDT**
   - Amount: Le montant que vous voulez utiliser pour le trading

**Recommandation:** Commencez avec un petit montant (50-100 USDT) pour tester le bot.

---

### Étape 10: Lancer le Bot

Une fois que `test_futures_only.py` réussit:

```bash
python main.py --terminal
```

Le bot devrait maintenant pouvoir:
- ✅ Se connecter à Binance Futures
- ✅ Lire votre solde
- ✅ Analyser les marchés
- ✅ Placer des ordres

---

## Vérifications de Sécurité

### ✅ Bonnes Pratiques

- ✅ Seulement 2 permissions: Reading + Futures
- ✅ Restrictions IP activées (si IP fixe)
- ✅ 2FA activé sur votre compte Binance
- ✅ Clés API stockées uniquement dans `.env` (jamais dans le code)
- ✅ `.env` dans `.gitignore` (ne jamais commit sur Git)

### ❌ À NE JAMAIS FAIRE

- ❌ Activer "Enable Withdrawals" sur l'API
- ❌ Partager vos clés API
- ❌ Commit `.env` sur GitHub/GitLab
- ❌ Utiliser les mêmes clés sur plusieurs machines (créez des clés séparées)
- ❌ Laisser des clés API actives que vous n'utilisez plus

---

## Paramètres de Risque Actuels ⚠️

Vos paramètres `.env` actuels sont **TRÈS AGRESSIFS**:

```env
RISK_PER_TRADE_PCT=3.0        # 3% du capital par trade
DEFAULT_LEVERAGE=8            # Levier 8x
MAX_POSITION_EXPOSURE_PCT=40  # 40% du capital total exposé
MAX_DRAWDOWN_PCT=100          # 100% de perte acceptée (!)
```

**Recommandations pour débuter:**

```env
RISK_PER_TRADE_PCT=0.5        # 0.5% du capital par trade
DEFAULT_LEVERAGE=2            # Levier 2x seulement
MAX_POSITION_EXPOSURE_PCT=10  # 10% du capital max
MAX_DRAWDOWN_PCT=20           # Stop le bot à -20%
```

Pour modifier, éditez votre fichier `.env` et relancez le bot.

---

## Dépannage

### Erreur: "Invalid API-key, IP, or permissions"

**Causes possibles:**

1. **Permissions incorrectes**
   - Solution: Vérifiez que "Enable Reading" ET "Enable Futures" sont cochés
   - Vérifiez que "Enable Spot" N'EST PAS coché

2. **IP bloquée**
   - Solution: Vérifiez vos restrictions IP sur Binance
   - Ajoutez votre IP ou passez en "Unrestricted"

3. **Clé pas encore activée**
   - Solution: Attendez 5 minutes après création de la clé

4. **Clé copiée incorrectement**
   - Solution: Vérifiez qu'il n'y a pas d'espaces avant/après dans `.env`

5. **Mauvais type de compte**
   - Solution: Assurez-vous d'utiliser Binance.com (pas Binance.US)

### Erreur: "Insufficient balance"

- Vous n'avez pas d'USDT dans votre compte Futures
- Solution: Transférez des USDT de Spot vers Futures (voir Étape 9)

### Le bot ne trouve pas les symboles

Symbole invalide: `MATIC/USDT:USDT` n'existe pas sur Binance.

Solution: Éditez `.env` et retirez MATIC de `TRADING_PAIRS`:

```env
TRADING_PAIRS=BTC/USDT:USDT,ETH/USDT:USDT,SOL/USDT:USDT,BNB/USDT:USDT
```

---

## Résumé des Étapes

1. ✅ Supprimer l'ancienne clé API
2. ✅ Créer nouvelle clé avec permissions: Reading + Futures SEULEMENT
3. ✅ Configurer restrictions IP (optionnel mais recommandé)
4. ✅ Copier API Key + Secret
5. ✅ Mettre à jour `.env`
6. ✅ **Attendre 3 minutes**
7. ✅ Tester avec `python test_futures_only.py`
8. ✅ Transférer USDT vers compte Futures
9. ✅ Lancer le bot: `python main.py --terminal`

---

## Support

Si après avoir suivi ce guide vous avez toujours des problèmes:

1. Vérifiez les logs du bot
2. Vérifiez que vous êtes sur Binance.com (pas .us ou autre)
3. Vérifiez que votre compte Binance permet le trading Futures
4. Contactez le support Binance si problème de compte

**Bon trading! 🚀**

⚠️ **RAPPEL:** Le trading de crypto-monnaies comporte des risques. Ne tradez qu'avec de l'argent que vous pouvez vous permettre de perdre. Testez d'abord avec de petits montants.
