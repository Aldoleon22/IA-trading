"""Test simplifie pour API Futures uniquement."""

import ccxt
from dotenv import load_dotenv
import os
import sys

# Fix encoding pour Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding='utf-8')

load_dotenv()

def test_futures_api():
    """Teste l'API Futures sans charger les marches Spot."""

    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    testnet = os.getenv("BINANCE_TESTNET", "false").lower() == "true"

    print("=" * 60)
    print("TEST API BINANCE FUTURES")
    print("=" * 60)
    print(f"\nAPI Key: {api_key[:10]}...{api_key[-10:]}")
    print(f"Mode: {'TESTNET' if testnet else 'PRODUCTION LIVE'}")
    print("\n" + "=" * 60)

    # Initialiser avec options Futures
    exchange = ccxt.binance({
        "apiKey": api_key,
        "secret": api_secret,
        "options": {
            "defaultType": "swap",  # USDⓈ-M Futures
            "fetchCurrencies": False,  # Skip loading Spot currencies
        },
        "sandbox": testnet,
        "enableRateLimit": True,
    })

    if testnet:
        exchange.set_sandbox_mode(True)

    # Test 1: Lecture du compte Futures
    print("\n[TEST 1] Lecture du compte Futures...")
    try:
        balance = exchange.fetch_balance({"type": "future"})
        usdt_total = balance.get("USDT", {}).get("total", 0)
        usdt_free = balance.get("USDT", {}).get("free", 0)
        print(f"OK - Balance USDT:")
        print(f"  Total: {usdt_total}")
        print(f"  Disponible: {usdt_free}")

        if usdt_total == 0:
            print("\n! ATTENTION: Solde USDT = 0")
            print("  Transferez des USDT vers votre compte Futures avant de trader")
    except ccxt.AuthenticationError as e:
        print(f"ERREUR d'authentification: {e}")
        print("\nSOLUTION:")
        print("1. Binance.com > API Management > Trouvez votre cle")
        print("2. Cliquez 'Edit restrictions'")
        print("3. Cochez ces 2 permissions:")
        print("   [X] Enable Reading")
        print("   [X] Enable Futures")
        print("4. Verifiez restrictions IP:")
        print("   Option A: Unrestricted (pas de restriction)")
        print("   Option B: Ajoutez votre IP")
        print("5. Sauvegardez et ATTENDEZ 2-3 minutes")
        return False
    except Exception as e:
        print(f"ERREUR: {e}")
        return False

    # Test 2: Lecture des positions
    print("\n[TEST 2] Lecture des positions Futures...")
    try:
        positions = exchange.fetch_positions()
        open_pos = [p for p in positions if float(p.get("contracts", 0)) > 0]
        print(f"OK - Positions ouvertes: {len(open_pos)}")
    except Exception as e:
        print(f"ERREUR: {e}")
        return False

    # Test 3: Modification du levier (necessite permission ecriture)
    print("\n[TEST 3] Test de modification du levier...")
    try:
        exchange.set_leverage(1, "BTC/USDT:USDT")
        print("OK - Permission d'ecriture Futures confirmee")
    except ccxt.AuthenticationError as e:
        print(f"ERREUR: {e}")
        print("\nVotre cle API peut lire mais pas ecrire.")
        print("SOLUTION:")
        print("1. Binance > API Management > Edit restrictions")
        print("2. Verifiez que 'Enable Futures' est coche")
        print("3. Cette permission doit permettre lecture ET ecriture")
        return False
    except ccxt.InsufficientFunds:
        print("OK - Permission confirmee (erreur de fonds = permissions OK)")
    except Exception as e:
        print(f"ATTENTION: {e}")

    # Test 4: Fetch ticker (donnees de marche)
    print("\n[TEST 4] Lecture des donnees de marche...")
    try:
        ticker = exchange.fetch_ticker("BTC/USDT:USDT")
        price = ticker.get("last", 0)
        print(f"OK - Prix BTC/USDT: ${price:,.2f}")
    except Exception as e:
        print(f"ERREUR: {e}")
        return False

    # Detecter IP publique
    print("\n[INFO] Verification IP...")
    try:
        import requests
        response = requests.get("https://api.ipify.org?format=json", timeout=5)
        public_ip = response.json().get("ip")
        print(f"Votre IP publique: {public_ip}")
        print("Si vous avez des restrictions IP, ajoutez cette IP sur Binance")
    except:
        pass

    print("\n" + "=" * 60)
    print("RESULTAT: TOUS LES TESTS ONT REUSSI!")
    print("=" * 60)
    print("\nVotre cle API est correctement configuree.")
    print("\nPROCHAINES ETAPES:")
    print("1. Assurez-vous d'avoir des USDT dans votre compte Futures")
    print("2. Lancez le bot avec: python main.py --terminal")
    print("3. ATTENTION aux parametres de risque actuels (tres agressifs):")
    print("   - 3% par trade")
    print("   - 8x leverage")
    print("   - Testez avec petits montants d'abord!")

    return True


if __name__ == "__main__":
    try:
        success = test_futures_api()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nTest interrompu")
        sys.exit(1)
    except Exception as e:
        print(f"\nERREUR CRITIQUE: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
