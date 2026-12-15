import {
  BarChart3,
  BookOpen,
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

export type NavigationGroup = "Workspace" | "Create" | "Explore" | "Studio";
export type NavigationStatus = "available" | "in_development";

export interface NavigationItem {
  id: string;
  label: string;
  href: string;
  icon: LucideIcon;
  group: NavigationGroup | "Settings";
  status: NavigationStatus;
  summary: string;
  plannedCapabilities?: string[];
}

export const navigationItems: NavigationItem[] = [
  {
    id: "home",
    label: "Home",
    href: "/",
    icon: House,
    group: "Workspace",
    status: "available",
    summary: "Workspace overview",
  },
  {
    id: "universes",
    label: "My Universes",
    href: "/universes",
    icon: BookOpen,
    group: "Workspace",
    status: "available",
    summary: "Create and steward story universes",
  },
  {
    id: "characters",
    label: "Characters",
    href: "/characters",
    icon: UsersRound,
    group: "Create",
    status: "in_development",
    summary: "Build characters with clear motives and relationships.",
    plannedCapabilities: [
      "Character profiles and relationships",
      "Voice and motivation guides",
      "Cast continuity across stories",
    ],
  },
  {
    id: "story-studio",
    label: "Story Studio",
    href: "/story-studio",
    icon: PenLine,
    group: "Create",
    status: "in_development",
    summary: "Plan and draft stories within a universe.",
    plannedCapabilities: [
      "Scene and chapter drafting",
      "Narrative structure",
      "Revision workflows",
    ],
  },
  {
    id: "canon-intelligence",
    label: "Canon Intelligence",
    href: "/canon-intelligence",
    icon: ScanSearch,
    group: "Create",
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
    label: "Studio Workspace",
    href: "/studio-workspace",
    icon: Layers3,
    group: "Studio",
    status: "in_development",
    summary: "Coordinate creative work across a studio.",
    plannedCapabilities: [
      "Collaborative story planning",
      "Shared editorial review",
      "Project handoffs",
    ],
  },
  {
    id: "ip-expansion",
    label: "IP Expansion",
    href: "/ip-expansion",
    icon: Sparkles,
    group: "Studio",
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
    status: "available",
    summary: "Workspace and profile details",
  },
];

export const navigationGroups: NavigationGroup[] = [
  "Workspace",
  "Create",
  "Explore",
  "Studio",
];

export function isNavigationItemActive(pathname: string, href: string): boolean {
  return href === "/"
    ? pathname === "/"
    : pathname === href || pathname.startsWith(`${href}/`);
}

export function getCurrentNavigationItem(pathname: string): NavigationItem {
  return (
    navigationItems.find((item) => isNavigationItemActive(pathname, item.href)) ??
    navigationItems[0]
  );
}
