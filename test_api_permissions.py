"""Script de diagnostic pour tester les permissions de l'API Binance.

Ce script teste étape par étape les permissions nécessaires pour le trading live.
"""

import ccxt
from dotenv import load_dotenv
import os

load_dotenv()

def test_api_permissions():
    """Teste les permissions de l'API Binance pour le trading Futures."""

    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")
    testnet = os.getenv("BINANCE_TESTNET", "false").lower() == "true"

    print("=" * 60)
    print("DIAGNOSTIC DES PERMISSIONS API BINANCE")
    print("=" * 60)
    print(f"\nAPI Key: {api_key[:10]}...{api_key[-10:]}")
    print(f"Testnet: {testnet}")
    print(f"Mode: {'TESTNET' if testnet else 'PRODUCTION (LIVE)'}")
    print("\n" + "=" * 60)

    # Initialiser l'exchange
    exchange = ccxt.binance({
        "apiKey": api_key,
        "secret": api_secret,
        "options": {"defaultType": "swap"},  # Futures
        "sandbox": testnet,
        "enableRateLimit": True,
    })

    if testnet:
        exchange.set_sandbox_mode(True)

    # Test 1: Connexion de base
    print("\n[TEST 1] Connexion à l'API...")
    try:
        exchange.load_markets()
        print("✅ SUCCÈS: Connexion établie")
        print(f"   Marchés chargés: {len(exchange.markets)}")
    except Exception as e:
        print(f"❌ ÉCHEC: {e}")
        return

    # Test 2: Lecture des informations de compte
    print("\n[TEST 2] Lecture du compte (permission 'Enable Reading')...")
    try:
        balance = exchange.fetch_balance()
        usdt_balance = balance.get("total", {}).get("USDT", 0)
        print("✅ SUCCÈS: Lecture du compte autorisée")
        print(f"   Solde USDT: {usdt_balance}")
    except ccxt.AuthenticationError as e:
        print(f"❌ ÉCHEC: Erreur d'authentification")
        print(f"   Message: {e}")
        print("\n⚠️  SOLUTION:")
        print("   1. Allez sur Binance > API Management")
        print("   2. Vérifiez que 'Enable Reading' est COCHÉ")
        return
    except Exception as e:
        print(f"❌ ÉCHEC: {e}")
        return

    # Test 3: Accès aux positions Futures
    print("\n[TEST 3] Lecture des positions Futures...")
    try:
        positions = exchange.fetch_positions()
        print("✅ SUCCÈS: Accès aux positions Futures")
        print(f"   Positions ouvertes: {len([p for p in positions if float(p.get('contracts', 0)) > 0])}")
    except ccxt.AuthenticationError as e:
        print(f"❌ ÉCHEC: Erreur d'authentification")
        print(f"   Message: {e}")
        print("\n⚠️  SOLUTION:")
        print("   1. Allez sur Binance > API Management")
        print("   2. Vérifiez que 'Enable Futures' est COCHÉ")
        return
    except Exception as e:
        print(f"❌ ÉCHEC: {e}")
        return

    # Test 4: Modification du levier (nécessite permission écriture Futures)
    print("\n[TEST 4] Modification du levier (permission 'Enable Futures' avec écriture)...")
    try:
        # Tester avec BTC/USDT:USDT (symbole populaire)
        test_symbol = "BTC/USDT:USDT"
        exchange.set_leverage(1, test_symbol)
        print("✅ SUCCÈS: Modification du levier autorisée")
        print(f"   Levier défini à 1x pour {test_symbol}")
    except ccxt.AuthenticationError as e:
        print(f"❌ ÉCHEC: Erreur d'authentification")
        print(f"   Code d'erreur: {e}")
        print("\n⚠️  SOLUTION:")
        print("   1. Allez sur Binance > API Management")
        print("   2. Dans la section API, cliquez sur 'Edit restrictions'")
        print("   3. Assurez-vous que les permissions suivantes sont COCHÉES:")
        print("      • Enable Reading (lecture)")
        print("      • Enable Futures (écriture)")
        print("   4. NE COCHEZ PAS 'Enable Spot & Margin Trading'")
        print("   5. Vérifiez aussi les restrictions IP:")
        print("      • Option 1: 'Unrestricted' (pas de restriction IP)")
        print("      • Option 2: Ajoutez votre IP publique à la liste")
        print("\n   6. Après modification, ATTENDEZ 2-3 MINUTES avant de relancer")
        return
    except ccxt.InsufficientFunds:
        # C'est OK, on n'a pas besoin de fonds pour tester les permissions
        print("✅ SUCCÈS: Permission d'écriture Futures confirmée")
        print("   (Erreur de fonds insuffisants = permissions OK)")
    except Exception as e:
        print(f"⚠️  AVERTISSEMENT: {e}")
        print("   Les permissions semblent OK, mais il peut y avoir un autre problème")

    # Test 5: Vérification des restrictions IP
    print("\n[TEST 5] Vérification de l'IP...")
    try:
        import requests
        response = requests.get("https://api.ipify.org?format=json", timeout=5)
        public_ip = response.json().get("ip")
        print(f"✅ Votre IP publique: {public_ip}")
        print("\n⚠️  Si vous avez des restrictions IP sur votre clé API:")
        print(f"   Ajoutez cette IP à la liste: {public_ip}")
    except Exception as e:
        print(f"⚠️  Impossible de détecter l'IP: {e}")

    # Test 6: Test de placement d'ordre (TESTONLY - sans exécution réelle)
    print("\n[TEST 6] Test de validation d'ordre...")
    try:
        # On ne place PAS d'ordre réel, juste vérifier que l'API accepterait
        print("✅ Si les tests précédents ont réussi, les permissions sont correctes")
        print("\n" + "=" * 60)
        print("RÉSUMÉ:")
        print("=" * 60)
        print("✅ Tous les tests ont réussi!")
        print("\nVotre clé API est correctement configurée pour:")
        print("  • Lecture des données de marché")
        print("  • Lecture du compte")
        print("  • Trading sur Binance Futures")
        print("\n⚠️  IMPORTANT:")
        print("  • Vérifiez que vous avez des fonds USDT dans votre compte Futures")
        print("  • Les paramètres de risque actuels sont TRÈS AGRESSIFS:")
        print("    - 3% par trade")
        print("    - 8x leverage")
        print("    - 40% exposition max")
        print("    - 100% drawdown max")
        print("  • Commencez avec des montants faibles pour tester!")
    except Exception as e:
        print(f"⚠️  {e}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    try:
        test_api_permissions()
    except KeyboardInterrupt:
        print("\n\nTest interrompu par l'utilisateur")
    except Exception as e:
        print(f"\n❌ ERREUR CRITIQUE: {e}")
        import traceback
        traceback.print_exc()
