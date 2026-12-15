import type { components } from "@narrato/contracts";

export type OrganizationType = components["schemas"]["OrganizationType"];
export type OrganizationSize = components["schemas"]["OrganizationSize"];

export const ORGANIZATION_TYPE_LABELS: Record<OrganizationType, string> = {
  manga_publisher: "Manga publisher",
  comic_publisher: "Comic publisher",
  animation_studio: "Animation studio",
  game_studio: "Game development studio",
  entertainment_company: "Entertainment company",
  independent_studio: "Independent creative studio",
  creative_agency: "Creative agency",
  other: "Other",
};

export const ORGANIZATION_TYPES = Object.keys(
  ORGANIZATION_TYPE_LABELS,
) as OrganizationType[];

export const ORGANIZATION_SIZE_LABELS = {
  "1_10": "1–10 people",
  "11_50": "11–50 people",
  "51_200": "51–200 people",
  "201_1000": "201–1,000 people",
  "1001_plus": "1,001+ people",
} satisfies Record<OrganizationSize, string>;

export const ORGANIZATION_SIZES = Object.keys(
  ORGANIZATION_SIZE_LABELS,
) as OrganizationSize[];

const ISO_ALPHA_2_CODES = `
AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ
CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR
GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO
JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR
MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO
RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV
TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW
`
  .trim()
  .split(/\s+/);

const countryNames = new Intl.DisplayNames(["en"], { type: "region" });

export const COUNTRY_OPTIONS = ISO_ALPHA_2_CODES.map((code) => ({
  code,
  label: countryNames.of(code) ?? code,
})).sort((left, right) => left.label.localeCompare(right.label, "en"));
