// Each species card takes the colour of the bird. [background, text]
type Tone = [string, string];
const DARK = "#1d1a12";
const LIGHT = "#ffffff";

const KNOWN: Record<string, Tone> = {
  "Erithacus rubecula": ["#f0803c", DARK],
  "Parus major": ["#ffd84a", DARK],
  "Cyanistes caeruleus": ["#2a66ad", LIGHT],
  "Sitta europaea": ["#4f6879", LIGHT],
  "Fringilla coelebs": ["#d98d7c", DARK],
  "Fringilla montifringilla": ["#e58a3a", DARK],
  "Turdus merula": ["#26282c", LIGHT],
  "Turdus philomelos": ["#c9a878", DARK],
  "Passer domesticus": ["#8a5a3c", LIGHT],
  "Passer montanus": ["#96502f", LIGHT],
  "Carduelis carduelis": ["#c22f2f", LIGHT],
  "Chloris chloris": ["#a3b545", DARK],
  "Spinus spinus": ["#d6d24a", DARK],
  "Streptopelia decaocto": ["#cdbfb2", DARK],
  "Columba palumbus": ["#8d9bb0", DARK],
  "Dendrocopos major": ["#b3262e", LIGHT],
  "Garrulus glandarius": ["#d3a58f", DARK],
  "Pica pica": ["#1c3558", LIGHT],
  "Periparus ater": ["#5c6670", LIGHT],
  "Poecile palustris": ["#a8937a", DARK],
  "Lophophanes cristatus": ["#b59b80", DARK],
  "Aegithalos caudatus": ["#e6b3b0", DARK],
  "Prunella modularis": ["#6d5f58", LIGHT],
  "Sturnus vulgaris": ["#35405e", LIGHT],
  "Pyrrhula pyrrhula": ["#e0665a", DARK],
  "Coccothraustes coccothraustes": ["#c98a52", DARK],
  "Troglodytes troglodytes": ["#855733", LIGHT],
  "Motacilla alba": ["#c4ccd2", DARK],
};
const OTHERS: Tone[] = [
  ["#7a5c43", LIGHT], ["#b7a07c", DARK], ["#5f7358", LIGHT], ["#93a5b3", DARK], ["#a9714b", LIGHT],
];

export function plumage(species: string): Tone {
  if (KNOWN[species]) return KNOWN[species];
  let hash = 0;
  for (const char of species) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return OTHERS[hash % OTHERS.length];
}
