import {
  AudioLines,
  BarChart3,
  BookOpen,
  BookUp,
  Film,
  FlaskConical,
  Globe2,
  House,
  Layers3,
  PenLine,
  ScanSearch,
  Settings2,
  Sparkles,
  UsersRound,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type NavigationGroup = "Command" | "Create" | "Explore" | "Studio";
export type Environment =
  | "command"
  | "archive"
  | "studio"
  | "canon"
  | "multiverse"
  | "simulation"
  | "production"
  | "expansion"
  | "analytics"
  | "settings";
export type NavigationStatus = "available" | "in_development";

export interface NavigationItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  group: NavigationGroup | "Settings";
  environment: Environment;
  status: NavigationStatus;
  summary: string;
  plannedCapabilities?: string[];
}

export const navigationItems: NavigationItem[] = [
  {
    id: "command-center",
    label: "Command Center",
    href: "/deck",
    icon: House,
    group: "Command",
    environment: "command",
    status: "available",
    summary: "Your studio's bridge: universes, activity and team.",
  },
  {
    id: "universes",
    label: "My Universes",
    href: "/universes",
    icon: BookOpen,
    group: "Command",
    environment: "archive",
    status: "available",
    summary: "Create and steward story universes",
  },
  {
    id: "characters",
    label: "Character Intelligence",
    href: "/characters",
    icon: UsersRound,
    group: "Create",
    environment: "archive",
    status: "available",
    summary: "Build characters with clear motives and relationships.",
  },
  {
    id: "story-studio",
    label: "Narrative Studio",
    href: "/story-studio",
    icon: PenLine,
    group: "Create",
    environment: "studio",
    status: "available",
    summary: "Plan and draft stories within a universe.",
  },
  {
    id: "canon-intelligence",
    label: "Canon Intelligence",
    href: "/canon-intelligence",
    icon: ScanSearch,
    group: "Create",
    environment: "canon",
    status: "in_development",
    summary:
      "Validate new story material against established canon and surface contradictions.",
    plannedCapabilities: [
      "Canon validation",
      "Contradiction detection",
      "Reference tracking",
    ],
  },
  {
    id: "multiverse-lab",
    label: "Multiverse Lab",
    href: "/multiverse-lab",
    icon: Globe2,
    group: "Explore",
    environment: "multiverse",
    status: "in_development",
    summary: "Explore connections between worlds and timelines.",
    plannedCapabilities: [
      "Shared timelines",
      "Cross-universe connections",
      "Continuity rules",
    ],
  },
  {
    id: "simulation-lab",
    label: "Simulation Lab",
    href: "/simulation-lab",
    icon: FlaskConical,
    group: "Explore",
    environment: "simulation",
    status: "in_development",
    summary: "Reason through possible story and world outcomes.",
    plannedCapabilities: [
      "What-if scenarios",
      "World consequence mapping",
      "Character decision analysis",
    ],
  },
  {
    id: "studio-workspace",
    label: "Visual Production Studio",
    href: "/studio-workspace",
    icon: Layers3,
    group: "Studio",
    environment: "production",
    status: "available",
    summary: "Direct storyboards, compose illustrated pages and publish vertical episodes.",
  },
  {
    id: "motion-studio",
    label: "Motion Studio",
    href: "/motion-studio",
    icon: Film,
    group: "Studio",
    environment: "production",
    status: "available",
    summary: "Animate panels, direct cameras and render finished sequences.",
  },
  {
    id: "sound-studio",
    label: "Sound Studio",
    href: "/sound-studio",
    icon: AudioLines,
    group: "Studio",
    environment: "production",
    status: "available",
    summary: "Voice characters, add effects and music, and score animation scenes.",
  },
  {
    id: "publishing",
    label: "Publishing",
    href: "/publishing",
    icon: BookUp,
    group: "Studio",
    environment: "production",
    status: "available",
    summary: "Package finished work, release it to readers and see how it is read.",
  },
  {
    id: "ip-expansion",
    label: "IP Expansion",
    href: "/ip-expansion",
    icon: Sparkles,
    group: "Studio",
    environment: "expansion",
    status: "in_development",
    summary: "Plan how a universe could grow across formats.",
    plannedCapabilities: [
      "Adaptation planning",
      "Rights-aware asset tracking",
      "Pitch materials",
    ],
  },
  {
    id: "analytics",
    label: "Analytics",
    href: "/analytics",
    icon: BarChart3,
    group: "Studio",
    environment: "analytics",
    status: "in_development",
    summary: "Review production activity when analytics launch.",
    plannedCapabilities: [
      "Production activity",
      "Universe engagement",
      "Editorial reporting",
    ],
  },
  {
    id: "settings",
    label: "Settings",
    href: "/settings",
    icon: Settings2,
    group: "Settings",
    environment: "settings",
    status: "available",
    summary: "Account, security and sessions.",
  },
];

export const navigationGroups: NavigationGroup[] = [
  "Command",
  "Create",
  "Explore",
  "Studio",
];

export const GROUP_DESCRIPTIONS: Record<NavigationGroup, string> = {
  Command: "Your studio's bridge and its universes.",
  Create: "Where characters, stories and canon are authored.",
  Explore: "Experimental dimensions and simulations.",
  Studio: "Production, expansion and insight.",
};

export const ENVIRONMENT_LABELS: Record<Environment, string> = {
  command: "Command Deck",
  archive: "The Archive",
  studio: "Writing Studio",
  canon: "Knowledge System",
  multiverse: "Dimensional Lab",
  simulation: "Simulation Chamber",
  production: "Production Floor",
  expansion: "Expansion Office",
  analytics: "Observatory",
  settings: "Control Room",
};

export function isNavigationItemActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function getCurrentNavigationItem(pathname: string): NavigationItem {
  return (
    navigationItems.find((item) => isNavigationItemActive(pathname, item.href)) ??
    navigationItems[0]
  );
}

export function isOrganizationPath(pathname: string): boolean {
  return pathname === "/organization" || pathname.startsWith("/organization/");
}

export function getCurrentNavigationLabel(pathname: string): string {
  return isOrganizationPath(pathname)
    ? "Organization"
    : getCurrentNavigationItem(pathname).label;
}

export function getCurrentEnvironment(pathname: string): Environment {
  return isOrganizationPath(pathname)
    ? "settings"
    : getCurrentNavigationItem(pathname).environment;
}
