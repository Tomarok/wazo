const fr = {
  very_common: "Très commun", common: "Commun", uncommon: "Peu commun", rare: "Rare", very_rare: "Très rare", unseen: "Jamais signalé ici",
  rarityHelp: "Choisissez votre région pour voir la rareté des oiseaux",
  details: "Voir les passages", home: "Accueil", hello: "Bonjour", back: "Retour", watch: "Voir le direct", birdOfDay: "Oiseau du jour", dayMany: "passages à la mangeoire aujourd'hui", dayOne: "passage à la mangeoire aujourd'hui",
  dayVisits: "Passages du jour", latest: "Derniers passages", allVisits: "Tous les passages", fixSpecies: "Corriger l'espèce", cancel: "Annuler",
  live: "Direct", visits: "Passages", species: "Espèces", settings: "Réglages",
  onAir: "En direct", offline: "Caméra hors ligne", connecting: "Connexion à la caméra",
  offlineHelp: "Wazo réessaie tout seul. Vérifiez que la caméra est alimentée et connectée au Wi-Fi.",
  noCamera: "Aucune caméra", noCameraHelp: "Ajoutez votre caméra pour voir la mangeoire.",
  askAdmin: "Demandez à l'administrateur d'ajouter la caméra.", addCamera: "Ajouter une caméra",
  sound: "Activer le son", mute: "Couper le son", fullscreen: "Plein écran",
  today: "aujourd'hui", visitOne: "passage", visitMany: "passages",
  waiting: "La mangeoire attend ses visiteurs",
  noVisits: "Aucun passage", noVisitsHelp: "Les oiseaux filmés apparaîtront ici.",
  unknown: "Oiseau non reconnu", all: "Tous", favorites: "Favoris", toIdentify: "À identifier",
  more: "Afficher plus", speciesOne: "espèce", speciesMany: "espèces",
  noSpecies: "L'album est vide", noSpeciesHelp: "Chaque nouvelle espèce y gagnera sa page.",
  last: "Dernière visite", newOne: "Nouvelle",
  close: "Fermer", favorite: "Ajouter aux favoris", unfavorite: "Retirer des favoris",
  whichBird: "Quel oiseau est-ce ?", searchBird: "Chercher une espèce", remove: "Supprimer ce passage",
  removeSure: "Supprimer ce passage et sa vidéo ?", corrected: "corrigé à la main", sure: "sûr à",
  camera: "Caméra", cameraUrl: "Adresse RTSP", cameraHelp: "Exemple : rtsp://utilisateur:motdepasse@adresse/stream1",
  test: "Tester", save: "Enregistrer", saved: "Enregistré", testing: "Test en cours",
  cameraOk: "La caméra répond", withSound: "avec le son", noSound: "sans son", cameraKo: "La caméra ne répond pas",
  region: "Région", regionHelp: "Limite la reconnaissance aux oiseaux présents chez vous. La liste vient d'iNaturalist.",
  regionSearch: "Pays ou région", search: "Chercher", regionDone: "espèces chargées", regionPoor: "Trop peu d'oiseaux recensés ici. Choisissez une zone plus large.", loading: "Chargement",
  minScore: "Certitude minimale", minScoreHelp: "En dessous, l'oiseau est affiché comme non reconnu.",
  groq: "Aide en ligne", groqHelp: "Quand Wazo hésite, il peut demander l'avis de Groq. La photo de l'oiseau et le nom de votre région lui sont envoyés.",
  groqKey: "Clé Groq", groqKeyHelp: "Gratuite sur console.groq.com, environ 100 photos par jour.", groqOn: "Activée", groqOff: "Désactiver", groqRefused: "Groq refuse cette clé.",
  storage: "Conservation", keepDays: "Garder les passages", days: "jours", forever: "Sans limite de durée",
  maxDisk: "Espace maximal (Go)", noLimit: "Sans limite", favoritesKept: "Les favoris ne sont jamais supprimés.",
  used: "utilisés", willDelete: "passages seront supprimés maintenant. Continuer ?",
  notifications: "Notifications", never: "Jamais", new_species: "Nouvelle espèce", selected: "Espèces choisies",
  every: "Chaque passage", enable: "Activer sur cet appareil", enabled: "Activées sur cet appareil",
  pushHelp: "Sur iPhone, ajoutez d'abord Wazo à l'écran d'accueil. Une adresse HTTPS est nécessaire.",
  pushDenied: "Notifications refusées dans les réglages de l'appareil.", quiet: "Silence de", to: "à",
  gap: "Minutes minimales entre deux", sendTest: "Envoyer un essai", testSent: "Essai envoyé", testFailed: "Aucun appareil n'a reçu l'essai",
  accounts: "Comptes", name: "Nom", password: "Mot de passe", passwordHelp: "10 caractères minimum",
  viewer: "Spectateur", admin: "Administrateur", add: "Ajouter", deleteUser: "Supprimer", deleteUserSure: "Supprimer le compte",
  signIn: "Se connecter", signOut: "Se déconnecter", welcome: "Bienvenue sur Wazo",
  setupHelp: "Créez le compte administrateur de cette installation.", create: "Créer le compte",
  wrong: "Nom ou mot de passe incorrect", throttled: "Trop d'essais. Réessayez dans 5 minutes.",
  nameTaken: "Ce nom est déjà pris", retry: "Réessayer", failed: "Échec. Vérifiez la connexion et réessayez.", language: "Langue", seconds: "s",
};
type Key = keyof typeof fr;
const en: Record<Key, string> = {
  very_common: "Very common", common: "Common", uncommon: "Uncommon", rare: "Rare", very_rare: "Very rare", unseen: "Never recorded here",
  rarityHelp: "Choose your region to see how rare the birds are",
  details: "See the visits", home: "Home", hello: "Hello", back: "Back", watch: "Watch live", birdOfDay: "Bird of the day", dayMany: "visits to the feeder today", dayOne: "visit to the feeder today",
  dayVisits: "Today's visits", latest: "Latest visits", allVisits: "All visits", fixSpecies: "Fix the species", cancel: "Cancel",
  live: "Live", visits: "Visits", species: "Species", settings: "Settings",
  onAir: "Live", offline: "Camera offline", connecting: "Connecting to the camera",
  offlineHelp: "Wazo keeps trying. Check that the camera has power and Wi-Fi.",
  noCamera: "No camera", noCameraHelp: "Add your camera to see the feeder.",
  askAdmin: "Ask the administrator to add the camera.", addCamera: "Add a camera",
  sound: "Turn sound on", mute: "Mute", fullscreen: "Full screen",
  today: "today", visitOne: "visit", visitMany: "visits",
  waiting: "The feeder awaits its visitors",
  noVisits: "No visits", noVisitsHelp: "Filmed birds will appear here.",
  unknown: "Unidentified bird", all: "All", favorites: "Favorites", toIdentify: "To identify",
  more: "Show more", speciesOne: "species", speciesMany: "species",
  noSpecies: "The album is empty", noSpeciesHelp: "Each new species gets its own page here.",
  last: "Last visit", newOne: "New",
  close: "Close", favorite: "Add to favorites", unfavorite: "Remove from favorites",
  whichBird: "Which bird is it?", searchBird: "Search for a species", remove: "Delete this visit",
  removeSure: "Delete this visit and its video?", corrected: "corrected by hand", sure: "sure at",
  camera: "Camera", cameraUrl: "RTSP address", cameraHelp: "Example: rtsp://user:password@address/stream1",
  test: "Test", save: "Save", saved: "Saved", testing: "Testing",
  cameraOk: "The camera answers", withSound: "with sound", noSound: "no sound", cameraKo: "The camera does not answer",
  region: "Region", regionHelp: "Limits recognition to birds living near you. The list comes from iNaturalist.",
  regionSearch: "Country or region", search: "Search", regionDone: "species loaded", regionPoor: "Too few birds recorded here. Choose a larger area.", loading: "Loading",
  minScore: "Minimum certainty", minScoreHelp: "Below it, the bird is shown as unidentified.",
  groq: "Online help", groqHelp: "When Wazo hesitates, it can ask Groq. The photo of the bird and the name of your region are sent.",
  groqKey: "Groq key", groqKeyHelp: "Free on console.groq.com, about 100 photos a day.", groqOn: "On", groqOff: "Turn off", groqRefused: "Groq refuses this key.",
  storage: "Storage", keepDays: "Keep visits for", days: "days", forever: "No time limit",
  maxDisk: "Maximum space (GB)", noLimit: "No limit", favoritesKept: "Favorites are never deleted.",
  used: "used", willDelete: "visits will be deleted now. Continue?",
  notifications: "Notifications", never: "Never", new_species: "New species", selected: "Chosen species",
  every: "Every visit", enable: "Enable on this device", enabled: "Enabled on this device",
  pushHelp: "On iPhone, add Wazo to the home screen first. An HTTPS address is required.",
  pushDenied: "Notifications are blocked in the device settings.", quiet: "Quiet from", to: "to",
  gap: "Minimum minutes between two", sendTest: "Send a test", testSent: "Test sent", testFailed: "No device received the test",
  accounts: "Accounts", name: "Name", password: "Password", passwordHelp: "10 characters minimum",
  viewer: "Viewer", admin: "Administrator", add: "Add", deleteUser: "Delete", deleteUserSure: "Delete the account",
  signIn: "Sign in", signOut: "Sign out", welcome: "Welcome to Wazo",
  setupHelp: "Create the administrator account for this installation.", create: "Create account",
  wrong: "Wrong name or password", throttled: "Too many attempts. Try again in 5 minutes.",
  nameTaken: "This name is already used", retry: "Try again", failed: "Failed. Check the connection and try again.", language: "Language", seconds: "s",
};

export type Language = "fr" | "en";
const saved = localStorage.getItem("wazo.language");
export const language: Language =
  saved === "fr" || saved === "en" ? saved : navigator.language.startsWith("fr") ? "fr" : "en";
document.documentElement.lang = language;

export const t = (key: Key) => (language === "fr" ? fr : en)[key];
export const count = (n: number, one: Key, many: Key) => `${n} ${t(n > 1 ? many : one)}`;
export function setLanguage(value: Language) {
  localStorage.setItem("wazo.language", value);
  location.reload();
}

const isToday = (date: Date) => date.toDateString() === new Date().toDateString();
export const clock = (at: number) =>
  new Date(at * 1000).toLocaleTimeString(language, { hour: "2-digit", minute: "2-digit" });
export const day = (at: number) => {
  const date = new Date(at * 1000);
  if (isToday(date)) return t("today").replace(/^./, (c) => c.toUpperCase());
  return date
    .toLocaleDateString(language, { weekday: "long", day: "numeric", month: "long" })
    .replace(/^./, (c) => c.toUpperCase());
};
export const moment = (at: number) =>
  isToday(new Date(at * 1000))
    ? clock(at)
    : new Date(at * 1000).toLocaleDateString(language, { day: "numeric", month: "short" });
export const startOfDay = () => new Date().setHours(0, 0, 0, 0) / 1000;
