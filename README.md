<p align="center"><img src="web/public/icon.svg" width="150px" height="150px" alt="Wazo"></p>

<h1 align="center">Wazo</h1>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/react-19-087EA4?style=for-the-badge&logo=react&logoColor=white" alt="React 19">
  <img src="https://img.shields.io/badge/docker-ready-blue?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/license-MIT-green?style=for-the-badge" alt="MIT">
  <img src="https://img.shields.io/badge/status-alpha-orange?style=for-the-badge" alt="Alpha">
</p>

<p align="center">
  PWA auto-hébergée pour les mangeoires équipées d'une caméra.<br>
  Direct, clips et reconnaissance des oiseaux, sans abonnement.
</p>

---

## Fonctionnalités

- **Direct** — La mangeoire en plein écran, avec le son si la caméra en envoie.
- **Passages** — Un clip et une photo par visite, avec les secondes qui précèdent l'arrivée.
- **Reconnaissance locale** — L'espèce est proposée sur votre machine, sans envoyer d'image.
- **Correction** — L'espèce se corrige à la main depuis le passage.
- **Album** — Une carte par espèce, à la couleur de son plumage.
- **Notifications** — Jamais, nouvelle espèce, espèces choisies ou chaque passage, au choix de chacun.
- **Conservation** — Durée et espace disque réglables, les favoris ne sont jamais supprimés.
- **Fiches d'espèces** — Une grande photo, l'aspect, l'alimentation, l'habitat, le nid et le chant.
- **Comptes** — Un administrateur et des spectateurs, avec un code à usage unique en cas de mot de passe oublié.

## Installation

Il faut Docker et une caméra qui expose un flux RTSP en H.264.

```bash
# Télécharger le fichier compose
curl -O https://raw.githubusercontent.com/Tomarok/wazo/main/compose.yaml
# Démarrer Wazo sur le port 8080
docker compose up -d
```

1. Ouvrir `http://adresse-du-serveur:8080` et créer le compte administrateur, avant d'exposer Wazo ailleurs que sur le réseau local. Les deux étapes suivantes s'enchaînent et peuvent être remises à plus tard.
2. Relier la caméra : adresse et compte pour une Tapo, adresse RTSP complète pour une autre marque. Wazo la teste avant de l'enregistrer.
3. Chercher la ville de la mangeoire, pour limiter la reconnaissance aux oiseaux présents autour.

### Caméras

Wazo n'impose aucune marque. Pour une caméra Tapo sur secteur, créer un compte caméra dans l'application Tapo, puis utiliser `rtsp://utilisateur:motdepasse@adresse/stream1`. Les caméras sur batterie n'exposent en général pas de flux RTSP.

### Mot de passe oublié

L'administrateur crée un code dans Réglages, Comptes. S'il a perdu le sien, il l'obtient sur le serveur :

```bash
docker exec wazo wazo reset-password
```

Le code est valable une heure et ne sert qu'une fois.

### HTTPS et notifications

Les notifications demandent une adresse HTTPS, et sur iPhone l'ajout de Wazo à l'écran d'accueil. Derrière un proxy inverse, renseigner son adresse dans `WAZO_TRUSTED_PROXIES`.

### Accès depuis Internet

Créer d'abord le compte administrateur, puis publier Wazo uniquement derrière un proxy inverse en HTTPS. `WAZO_TRUSTED_PROXIES` est alors indispensable : sans lui, tous les visiteurs partagent la même limite de huit essais de mot de passe en cinq minutes. Rien n'est visible sans connexion, hormis l'écran d'accueil.

### Caméra sur un autre site

Relier les deux réseaux par un VPN et utiliser l'adresse locale de la caméra. Ne jamais ouvrir le port de la caméra sur Internet. Rien n'est enregistré pendant une coupure du VPN.

## Reconnaissance

Trois modèles travaillent ensemble, tous sous licence Apache 2.0. En Europe, [Birder](https://github.com/birder-project/birder) ConvNeXt nomme l'oiseau et, sous 80 % de certitude, un modèle Birder plus lourd (RoPE ViT) est chargé le temps de donner son avis. Ailleurs, MobileNet V2 entraîné sur iNaturalist prend le relais. Sur 331 photos iNaturalist prises en France, 24 espèces, avec une région réglée et un recadrage, Wazo donne le bon nom 87 fois sur 100, un faux nom 2 fois, et laisse le reste en « non reconnu ». Un oiseau absent de la région n'est en général pas nommé, mais son nom est proposé en correction. Si la région est en Europe, compter environ 600 Mo de mémoire, et 500 Mo de plus pendant l'avis du modèle lourd. La précision sur une vraie mangeoire n'est pas encore mesurée.

Un quatrième, [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) tiny (Apache 2.0), repère où est l'oiseau dans chaque photo, une seule fois : l'affichage se cadre dessus et ne le coupe pas.

Aucune photo ne quitte le serveur pour la reconnaissance.

La recherche de ville interroge Open-Meteo (données GeoNames) avec le texte saisi, puis la liste des espèces autour de la ville choisie est téléchargée depuis iNaturalist. La fiche d'une espèce (photo et texte) vient de Wikipédia, ou d'iNaturalist à défaut de photo : elle est cherchée par le serveur à la première ouverture, puis gardée sur place, avec ses crédits. Les notifications passent par le service de push du navigateur.

## Développement

### Prérequis

- Python 3.12 et uv
- Node.js 22 et pnpm 12
- FFmpeg

### Commandes

```bash
# Installer les dépendances
uv sync && pnpm --dir web install
# Construire l'interface
pnpm --dir web build
# Démarrer le serveur
uv run wazo
# Interface en rechargement à chaud
pnpm --dir web dev
# Vérifier le code et lancer les tests
uv run ruff check wazo tests && uv run pytest
```

## Architecture

```
wazo/
  capture.py      — flux RTSP, direct HLS, tampon et clips
  motion.py       — détection de mouvement et regroupement en passages
  classifier.py   — reconnaissance de l'espèce
  processor.py    — clip, photo et espèce d'un passage
  store.py        — base SQLite et conservation
  app.py          — API HTTP
  push.py         — notifications
web/src/          — PWA
specs/wazo/       — spécification et plan
```

## Stack

| Couche | Technologies |
|---|---|
| Serveur | Python 3.12, FastAPI, SQLite |
| Vidéo | FFmpeg, HLS |
| Reconnaissance | ONNX Runtime, ConvNeXt Birder (Europe) ; LiteRT, MobileNet V2 iNaturalist ; YOLOX tiny pour le cadrage |
| Interface | React 19, TypeScript, Vite, hls.js |
| Infra | Docker, GitHub Actions, GHCR |

## Crédits

Interface adaptée de [Merlin - Bird identification app](https://www.figma.com/community/file/1418265549982708659), une proposition de Valentin publiée sur Figma Community sous licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Wazo n'est pas affilié à l'application Merlin Bird ID.

Les photos d'oiseaux des écrans d'installation et de connexion viennent d'[iNaturalist](https://www.inaturalist.org), où leurs auteurs les ont publiées sous licence CC0. L'adresse de chacune est dans `web/src/birds.ts`.

## CI/CD

1. Lint, tests et construction de l'interface.
2. Construction de l'image et démarrage avec `compose.yaml`.
3. Publication sur GHCR pour `amd64` et `arm64`, depuis `main`.

## Configuration

| Variable | Description | Défaut |
|---|---|---|
| `TZ` | Fuseau horaire des plages silencieuses | `UTC` |
| `WAZO_DATA` | Base, clips et clés de notification | `/data` |
| `WAZO_PORT` | Port d'écoute | `8080` |
| `WAZO_TRUSTED_PROXIES` | Adresses des proxys inverses autorisés | `127.0.0.1` |

---

<p align="center">
  <a href="https://github.com/Tomarok/wazo">github.com/Tomarok/wazo</a>
</p>
