# Wazo: plan

## Architecture

Un seul conteneur, sans Frigate ni broker MQTT.

    caméra RTSP -> ffmpeg -> segments HLS (direct + tampon) -> clip MP4
                          -> image 320x180 gris, 5 i/s -> détection -> espèce

- Serveur : Python 3.12, FastAPI, SQLite.
- Client : PWA React et TypeScript, servie par le serveur.
- Le direct lit les segments du tampon : une seule connexion à la caméra.

## Pourquoi pas Frigate

Une mangeoire est un cadre fixe et proche : la détection de mouvement suffit
pour isoler l'oiseau. Un conteneur unique est plus simple à installer.
À réévaluer si le vent provoque trop de faux passages.

## Reconnaissance

Mesure sur 120 photos iNaturalist prises en France, 15 espèces, dont plusieurs
avec un oiseau très petit. À refaire sur de vraies images de mangeoire.

| Modèle | Réglage | Top 1 | Top 5 | CPU, 4 threads |
|---|---|---|---|---|
| MobileNet V2 iNat (Apache 2.0) | image entière | 48 % | 62 % | 15 ms |
| MobileNet V2 iNat | espèces du pays, recadrage | 75 % | 83 % | 15 ms |
| Birder RoPE ViT-B14 iNat21 (Apache 2.0) | espèces du pays, recadrage | 82 % | 88 % | 725 ms |

MobileNet V2 par défaut, RoPE en mode précis optionnel. Sous le seuil de
confiance, le passage est affiché comme « inconnu ».

## Lots

1. Moteur : capture, détection, clips, espèce.
2. API : comptes, réglages, passages, favoris, conservation, notifications.
3. PWA : direct, passages, journal, réglages.
4. Livraison : image Docker, CI, README, essai avec une vraie caméra.
