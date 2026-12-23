# Wazo: spec

Statut : brouillon.

## Vision & Problème

Wazo est une PWA open source et auto-hébergée pour les mangeoires équipées
d'une caméra. Elle montre les oiseaux en direct, garde leurs passages et
propose un nom d'espèce, sans abonnement ni cloud obligatoire.

Périmètre : l'observation des oiseaux. Wazo n'est pas un logiciel de
vidéosurveillance généraliste.

## Principes

- Toute caméra exposant un flux RTSP. Aucune marque imposée.
- Installation type : caméra et serveur sur le même réseau local.
- Caméra distante (VPN, autre site) : cas avancé documenté, jamais requis.
- Chaque utilisateur choisit ses notifications, chaque instance sa conservation.
- Aucune donnée envoyée à un tiers par défaut.
- Aucun secret, adresse ou donnée personnelle dans le dépôt.

## Parcours Utilisateur Clés

1. Installer Wazo avec Docker Compose, puis créer le compte administrateur.
2. Ajouter une caméra par son URL RTSP et tester l'image et le son.
3. Voir la mangeoire en direct depuis la PWA.
4. Parcourir les passages : clip, photo, heure, espèce proposée.
5. Corriger l'espèce et mettre un passage en favori.
6. Consulter le journal des espèces : première visite, dernière, fréquence.
7. Régler ses notifications et la conservation des clips.

## Réglages

### Notifications, par utilisateur

- Jamais, nouvelle espèce seulement, espèces choisies, ou chaque passage.
- Plages silencieuses et délai minimal entre deux notifications.
- Défaut : nouvelle espèce seulement.

### Conservation, par instance

- Durée en jours, ou illimitée, avec une limite d'espace disque en option.
- Les favoris sont exclus de la suppression automatique.
- Défaut : 30 jours, favoris conservés.
- L'espace utilisé est affiché avant et après un changement de réglage.

## Décisions

- Nom : Wazo. Projet sans lien avec la plateforme de téléphonie wazo-platform.
- Dépôt public, application livrée en PWA.
- Interface adaptée de la proposition « Merlin » de Valentin (Figma Community,
  CC BY 4.0) : accueil avec le direct en grand et l'oiseau du jour, écran direct
  avec la frise des passages, liste des passages, album des espèces.

## Plus tard

- Vue « La journée » : les passages placés du lever au coucher du soleil.

## Questions Bloquantes (`[?]`)

Aucune.

## Hypothèses par défaut (`[H]`)

- [H] Licence MIT pour le code de Wazo.
- [H] Plusieurs utilisateurs dès la V1 : administrateur et spectateur.
- [H] Interface en français et en anglais.
- [H] Frigate (MIT) pour la détection et les clips.
- [H] YetAnother-WhosAtMyFeeder (MIT) évalué pour les espèces avant d'écrire
  un module maison.
- [H] Reconnaissance par l'image en V1.
- [H] Reconnaissance par le chant ensuite, en module optionnel : BirdNET-Go est
  sous licence CC BY-NC-SA 4.0, donc non commerciale. Il reste un service
  séparé, jamais intégré au code de Wazo.

## Risques

- Netteté à courte distance : dépend de la caméra, souvent réglée pour voir loin.
- Précision par espèce et par région : à mesurer avant toute promesse.
- Licence des poids de chaque modèle : à vérifier avant de le distribuer.
- Réglages propres à chaque marque : hors V1, faute de standard commun fiable.
- Notifications push iOS : PWA ajoutée à l'écran d'accueil et HTTPS requis.

## Critères d'Acceptation Vérifiables

- Une installation neuve démarre avec Docker Compose et la seule documentation.
- Le direct s'affiche dans la PWA sur iPhone, avec le son si le flux en a un.
- Un passage produit un clip qui inclut les secondes avant l'arrivée.
- Chaque passage a une espèce proposée ou la mention « inconnu ».
- Une correction est conservée après rechargement.
- Deux utilisateurs peuvent avoir des notifications différentes.
- Un clip expiré est supprimé, un favori du même âge est conservé.
- Un spectateur ne peut modifier ni la caméra ni la conservation.
- Les identifiants de la caméra ne sont jamais renvoyés au navigateur.
- Après une coupure du flux, l'enregistrement reprend sans intervention.
