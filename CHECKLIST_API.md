# ✅ CHECKLIST: Configuration API Binance Futures

## Étape 1: Accéder à la Gestion API

1. Allez sur **https://www.binance.com/en/my/settings/api-management**
2. Vous devriez voir votre clé API qui commence par: `YfqypE2Mxj...`
3. Cliquez sur **Edit** (icône crayon) à droite de votre clé

---

## Étape 2: Vérifier les Permissions API

Dans la section **API restrictions**, vous devez voir ceci:

### ✅ Permissions CORRECTES (ce qui doit être coché):

```
☑️ Enable Reading
   └─ Allows you to read account data

☑️ Enable Futures
   └─ Allows you to trade on Binance Futures

☐ Enable Spot & Margin Trading
   └─ ⚠️  NE PAS COCHER!

☐ Enable Margin
   └─ ⚠️  NE PAS COCHER!

☐ Withdrawals
   └─ ⚠️  NE JAMAIS COCHER!
```

### ❌ Si vous voyez ça, c'est INCORRECT:

```
☑️ Enable Reading
☑️ Enable Spot & Margin Trading  ← MAUVAIS!
☐ Enable Futures                  ← MANQUANT!
```

**PROBLÈME:** Vous avez coché "Spot" au lieu de "Futures"!

---

## Étape 3: Vérifier les Restrictions IP

Dans la même page, section **IP access restrictions**:

### Option 1: Sans Restriction (Recommandé pour débuter)
```
⦿ Unrestricted (less secure)
○ Restrict access to trusted IPs only
```

### Option 2: Avec Restriction IP
Si vous avez choisi "Restrict access to trusted IPs", assurez-vous que votre IP est dans la liste.

**Votre IP actuelle:**
```bash
python -c "import requests; print(requests.get('https://api.ipify.org').text)"
```

Si elle n'est PAS dans la liste → cliquez **Unrestricted** pour l'instant.

---

## Étape 4: Sauvegarder les Modifications

1. Après avoir fait les changements, cliquez **Save** en bas
2. Entrez votre code 2FA si demandé
3. ⏰ **ATTENDEZ 3-5 MINUTES** que Binance applique les changements

---

## Étape 5: Tester les Permissions

Après 5 minutes d'attente:

```bash
cd C:\Users\Aldo\Documents\botTrading
python test_futures_only.py
```

### Résultat Attendu si CORRECT:
```
[TEST 1] Lecture du compte Futures...
OK - Balance USDT:
  Total: XXX
  Disponible: XXX

[TEST 2] Lecture des positions Futures...
OK - Positions ouvertes: 0

[TEST 3] Test de modification du levier...
OK - Permission d'ecriture Futures confirmee

RESULTAT: TOUS LES TESTS ONT REUSSI!
```

### Si ça échoue ENCORE:
```
ERREUR d'authentification: binance {"code":-2015,...}
```

→ Passez à l'Option B ci-dessous

---

## Option B: Créer une NOUVELLE Clé API (Si Option A échoue)

Parfois il est plus simple de repartir de zéro:

### 1. Supprimer l'Ancienne Clé

1. **Binance** → **API Management**
2. Trouvez votre clé qui commence par `YfqypE2Mxj...`
3. Cliquez sur l'icône **poubelle** (Delete)
4. Confirmez avec votre code 2FA

### 2. Créer une Nouvelle Clé

1. Cliquez **Create API** (bouton jaune)
2. Sélectionnez **System generated** (recommandé)
3. Entrez un label: `TradingBot-Live`
4. Cliquez **Next**

### 3. Configurer les Permissions (CRITIQUE!)

**Cochez EXACTEMENT ces 2 options:**

```
[X] Enable Reading
[X] Enable Futures
[ ] Enable Spot & Margin Trading  ← Laissez VIDE
```

**⚠️  IMPORTANT:**
- "Enable Reading" = Lecture des données
- "Enable Futures" = Trading sur Futures (lecture + écriture)
- NE cochez PAS "Spot & Margin" (on n'en a pas besoin)

### 4. Restrictions IP

Sélectionnez **Unrestricted** pour l'instant (vous pourrez ajouter des IPs plus tard).

### 5. Sauvegarder la Nouvelle Clé

1. Cliquez **Submit**
2. **COPIEZ IMMÉDIATEMENT** les 2 valeurs:
   ```
   API Key: kf7RR3Pq...  ← Copier
   Secret Key: Lx9nW8Qm... ← Copier (NE SERA JAMAIS RÉAFFICHÉ!)
   ```
3. Collez-les dans un fichier temporaire (Notepad)

### 6. Mettre à Jour .env

Ouvrez `C:\Users\Aldo\Documents\botTrading\.env` et remplacez:

```env
BINANCE_API_KEY=VOTRE_NOUVELLE_CLE_ICI
BINANCE_API_SECRET=VOTRE_NOUVEAU_SECRET_ICI
BINANCE_TESTNET=false
MODE=live
```

**Vérifiez bien:**
- ✅ Pas d'espaces avant/après les clés
- ✅ Pas de guillemets autour des clés
- ✅ BINANCE_TESTNET=false (pas true!)

### 7. ATTENDRE 5 MINUTES ⏰

Les nouvelles clés Binance mettent **2-5 minutes** à s'activer.

☕ Prenez un café et NE TESTEZ PAS immédiatement!

### 8. Tester

Après 5 minutes:

```bash
python check_time_sync.py    # Vérifier l'horloge
python test_futures_only.py  # Tester les permissions
```

Si les 2 tests passent → Lancez le bot:

```bash
python main.py --terminal
```

---

## 🔍 Diagnostic des Erreurs

### Erreur -2015: "Invalid API-key, IP, or permissions"

**Causes possibles:**

1. ❌ **Mauvaises permissions cochées**
   - Vous avez coché "Spot" au lieu de "Futures"
   - Solution: Retournez sur Binance API → Edit → Cochez "Futures"

2. ❌ **IP bloquée**
   - Vous avez des restrictions IP et votre IP n'est pas dans la liste
   - Solution: Passez en mode "Unrestricted"

3. ❌ **Clé pas encore activée**
   - Vous venez de créer/modifier la clé il y a moins de 5 minutes
   - Solution: Attendez encore 2-3 minutes

4. ❌ **Clés mal copiées**
   - Il y a des espaces avant/après dans le fichier .env
   - Solution: Ouvrez .env et vérifiez qu'il n'y a pas d'espaces

5. ❌ **Mauvais type de compte**
   - Vous êtes sur Binance.US au lieu de Binance.com
   - Solution: Utilisez Binance.com

### Erreur -1021: "Timestamp ahead/behind of the server's time"

- Votre horloge système est désynchronisée
- Solution: Exécutez `fix_clock_sync.bat` en Administrateur
- Ou allez dans Paramètres Windows → Heure → Synchroniser

---

## 📞 Derniers Recours

Si RIEN ne fonctionne après avoir suivi ce guide:

1. **Vérifiez votre type de compte Binance**
   - Allez sur Binance → Futures → Vérifiez que vous pouvez trader manuellement
   - Si vous ne pouvez pas accéder aux Futures, votre compte n'est peut-être pas vérifié

2. **Contactez le Support Binance**
   - Live Chat sur Binance.com
   - Demandez: "Je ne peux pas créer une clé API pour USD-M Futures"

3. **Vérifiez les logs complets**
   ```bash
   python main.py --live 2>&1 | tee bot_debug.log
   ```
   Envoyez le fichier `bot_debug.log` pour analyse

---

## ✅ Checklist Finale

Avant de lancer le bot en live, vérifiez:

- [ ] Horloge synchronisée (`python check_time_sync.py` → OK)
- [ ] API permissions testées (`python test_futures_only.py` → OK)
- [ ] USDT transférés vers compte Futures (Wallet → Futures → Transfer)
- [ ] Symbole MATIC retiré des TRADING_PAIRS dans .env
- [ ] Paramètres de risque ajustés (actuellement très agressifs!)
- [ ] Test avec petit montant d'abord (50-100 USDT)

---

## 🎯 Résumé en 3 Étapes

1. **Binance API Management** → Edit clé → Cochez "Enable Futures" (PAS Spot!)
2. **Attendre 5 minutes** pour que les changements s'appliquent
3. **Tester**: `python test_futures_only.py`

Si ça ne marche pas → Créez une NOUVELLE clé avec les bonnes permissions.

Bonne chance! 🚀
