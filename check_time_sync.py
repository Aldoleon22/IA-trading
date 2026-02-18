"""Verifie la synchronisation de l'horloge avec Binance."""

import requests
import time
from datetime import datetime, timezone

def check_time_sync():
    """Compare l'heure locale avec l'heure du serveur Binance."""

    print("=" * 60)
    print("VERIFICATION SYNCHRONISATION HORLOGE")
    print("=" * 60)

    # Heure locale
    local_time_ms = int(time.time() * 1000)
    local_dt = datetime.fromtimestamp(local_time_ms / 1000, tz=timezone.utc)

    print(f"\nHeure locale (UTC): {local_dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
    print(f"Timestamp local: {local_time_ms}")

    # Heure serveur Binance
    try:
        response = requests.get("https://api.binance.com/api/v3/time", timeout=5)
        server_time_ms = response.json()["serverTime"]
        server_dt = datetime.fromtimestamp(server_time_ms / 1000, tz=timezone.utc)

        print(f"\nHeure Binance (UTC): {server_dt.strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]}")
        print(f"Timestamp Binance: {server_time_ms}")

        # Difference
        diff_ms = local_time_ms - server_time_ms
        diff_sec = diff_ms / 1000.0

        print(f"\n{'='*60}")
        print(f"DIFFERENCE: {diff_ms:+d} ms ({diff_sec:+.3f} secondes)")
        print(f"{'='*60}")

        if abs(diff_ms) <= 1000:
            print("\n✓ OK - Horloge synchronisee (difference < 1 seconde)")
            print("  Vous pouvez utiliser le bot sans probleme.")
            return True
        else:
            print(f"\n✗ PROBLEME - Difference trop grande: {abs(diff_ms)} ms")
            print("\nSOLUTION:")
            print("1. Executez fix_clock_sync.bat en Administrateur")
            print("2. OU allez dans Parametres Windows > Heure et langue")
            print("3. Activez 'Definir l'heure automatiquement'")
            print("4. Cliquez 'Synchroniser maintenant'")
            return False

    except Exception as e:
        print(f"\n✗ ERREUR lors de la verification: {e}")
        print("Verifiez votre connexion Internet")
        return False

if __name__ == "__main__":
    try:
        success = check_time_sync()
        print("\n" + "=" * 60)
        if success:
            print("NEXT STEP: Testez maintenant les permissions API:")
            print("  python test_futures_only.py")
        print("=" * 60)
    except Exception as e:
        print(f"\nErreur: {e}")
