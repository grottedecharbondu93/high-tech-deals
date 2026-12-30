
import os
import re
import json
import time
import hashlib
import requests
import feedparser

from pathlib import Path

# =====================================
# HIGH-TECH DEALS
# =====================================

WEBHOOK = os.getenv("DISCORD_WEBHOOK_URL", "")
FEEDS_JSON = os.getenv("RSS_FEEDS_JSON", "[]")

SEEN_FILE = Path("seen.json")

# =====================================
# RECHERCHES
# =====================================

KEYWORDS = {
    "IPHONE": [
        "iphone 11", "iphone 12", "iphone 13",
        "iphone 14", "iphone 15", "iphone 16",
        "iphone 17", "iphone 18"
    ],

    "ANDROID": [
        "galaxy s21", "galaxy s22", "galaxy s23",
        "galaxy s24", "galaxy s25", "galaxy s26",
        "pixel 6", "pixel 7", "pixel 8",
        "pixel 9", "pixel 10",
        "xiaomi 12", "xiaomi 13", "xiaomi 14",
        "xiaomi 15", "xiaomi 16",
        "redmi note 11", "redmi note 12",
        "redmi note 13", "redmi note 14",
        "oneplus 10", "oneplus 11",
        "oneplus 12", "oneplus 13"
    ],

    "PC POUR PIECES": [
        "pc pour pièces",
        "ordinateur pour pièces",
        "portable pour pièces",
        "pc vendu pour pièces",
        "ordinateur vendu pour pièces",
        "lot pc pour pièces"
    ]
}


# =====================================
# MÉMOIRE DES ANNONCES
# =====================================

def charger_annonces():
    if not SEEN_FILE.exists():
        return set()

    try:
        return set(json.loads(SEEN_FILE.read_text()))
    except Exception:
        return set()


def sauvegarder_annonces(annonces):
    SEEN_FILE.write_text(
        json.dumps(sorted(annonces), indent=2)
    )


# =====================================
# RECONNAISSANCE
# =====================================

def identifier(texte):
    texte = texte.lower()

    for categorie, mots in KEYWORDS.items():
        for mot in mots:
            if mot in texte:
                return categorie

    return None


def extraire_prix(texte):
    match = re.search(
        r'(\d{1,6}(?:[ ,.]\d{1,2})?)\s*(?:€|eur)\b',
        texte.lower()
    )

    if not match:
        return None

    try:
        return float(
            match.group(1)
            .replace(" ", "")
            .replace(",", ".")
        )
    except ValueError:
        return None


# =====================================
# DISCORD
# =====================================

def envoyer_discord(annonce):

    if not WEBHOOK:
        raise RuntimeError("Webhook Discord manquant")

    embed = {
        "title": "🔥 BONNE AFFAIRE DÉTECTÉE",
        "description": annonce["titre"][:2000],
        "url": annonce["url"],
        "color": 3066993,
        "fields": [
            {
                "name": "Catégorie",
                "value": annonce["categorie"],
                "inline": True
            },
            {
                "name": "Prix",
                "value": f'{annonce["prix"]:.2f} €',
                "inline": True
            },
            {
                "name": "Site",
                "value": annonce["source"],
                "inline": True
            }
        ]
    }

    response = requests.post(
        WEBHOOK,
        json={"embeds": [embed]},
        timeout=20
    )

    response.raise_for_status()


# =====================================
# ANALYSE DES FLUX
# =====================================

def scanner():

    try:
        feeds = json.loads(FEEDS_JSON)
    except json.JSONDecodeError:
        raise RuntimeError("RSS_FEEDS_JSON invalide")

    deja_vues = charger_annonces()
    nouvelles = []

    for feed in feeds:

        try:
            response = requests.get(
                feed["url"],
                timeout=20,
                headers={
                    "User-Agent": "HighTechDeals/1.0"
                }
            )

            response.raise_for_status()

            flux = feedparser.parse(response.content)

            for item in flux.entries:

                titre = item.get("title", "")
                description = item.get("summary", "")
                url = item.get("link", "")

                if not url:
                    continue

                texte = titre + " " + description

                categorie = identifier(texte)

                if not categorie:
                    continue

                prix = extraire_prix(texte)

                if prix is None:
                    continue

                identifiant = hashlib.sha256(
                    url.encode("utf-8")
                ).hexdigest()

                if identifiant in deja_vues:
                    continue

                nouvelles.append({
                    "titre": titre,
                    "url": url,
                    "prix": prix,
                    "categorie": categorie,
                    "source": feed["source"],
                    "id": identifiant
                })

        except Exception as erreur:
            print("Erreur de source :", erreur)

    # Prix croissants
    nouvelles.sort(key=lambda x: x["prix"])

    print(f"{len(nouvelles)} annonce(s) trouvée(s)")

    for annonce in nouvelles:

        try:
            envoyer_discord(annonce)

            deja_vues.add(annonce["id"])

            print(
                "Envoyée :",
                annonce["titre"],
                annonce["prix"]
            )

            time.sleep(1)

        except Exception as erreur:
            print("Erreur Discord :", erreur)

    sauvegarder_annonces(deja_vues)


# =====================================
# DÉMARRAGE
# =====================================

if __name__ == "__main__":

    print("==========================")
    print(" HIGH-TECH DEALS")
    print("==========================")

    if not WEBHOOK:
        raise RuntimeError("Configure DISCORD_WEBHOOK_URL")

    scanner()
