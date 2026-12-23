import { language } from "./i18n";

// First words of the feminine French names. All the others are masculine.
const FEMININE = new Set(
  `aigrette alouette amazone ariane avocette barge bartramie bécarde bécasse bécassine bergeronnette
  bernache buse chevêche chevêchette chouette cigogne colombe conure corneille crécerelle échasse effraie
  érismature fauvette foulque frégate gallinule gélinotte géopélie gérygone gorgebleue grande grive grue
  guifette harelde hirondelle huppe linotte macreuse marouette mésange mouette nette ninoxe oie ombrette
  orite ortalide ouette outarde paruline pénélope perdrix perruche petite pie pie-grièche pintade poule
  sarcelle sittelle spatule sterne sturnelle talève tourterelle`.split(/\s+/),
);

/** "Il y a une Mésange Bleue à la mangeoire" */
export function atFeeder(name: string) {
  if (language === "en") return `There is ${/^[aeiou]/i.test(name) ? "an" : "a"} ${name} at the feeder`;
  return `Il y a ${FEMININE.has(name.split(" ")[0].toLowerCase()) ? "une" : "un"} ${name} à la mangeoire`;
}
