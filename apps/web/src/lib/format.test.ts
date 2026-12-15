import { describe, expect, it } from "vitest";
import type { components } from "@narrato/contracts";
import { activitySentence } from "@/lib/format";

type ActivityItem = components["schemas"]["ActivityItem"];

const sentences: Array<{
  action: ActivityItem["action"];
  metadata: ActivityItem["metadata"];
  sentence: string;
}> = [
  {
    action: "universe.created",
    metadata: { name: "Moon Harbor" },
    sentence: "created universe Moon Harbor",
  },
  {
    action: "organization.created",
    metadata: { name: "Northstar Studio" },
    sentence: "founded the studio Northstar Studio",
  },
  {
    action: "organization.updated",
    metadata: {},
    sentence: "updated the studio profile",
  },
  {
    action: "member.invited",
    metadata: { email: "artist@example.test", role: "writer", role_name: "Writer" },
    sentence: "invited artist@example.test as Writer",
  },
  {
    action: "invitation.accepted",
    metadata: { role: "editor", role_name: "Editor" },
    sentence: "joined the studio as Editor",
  },
  {
    action: "invitation.declined",
    metadata: {},
    sentence: "declined an invitation",
  },
  {
    action: "invitation.revoked",
    metadata: { email: "artist@example.test" },
    sentence: "revoked the invitation for artist@example.test",
  },
  {
    action: "invitation.resent",
    metadata: { email: "artist@example.test" },
    sentence: "resent the invitation for artist@example.test",
  },
  {
    action: "member.role_changed",
    metadata: {
      member_name: "Morgan Lee",
      from: "writer",
      from_name: "Writer",
      to: "editor",
      to_name: "Editor",
    },
    sentence: "changed Morgan Lee's role from Writer to Editor",
  },
  {
    action: "member.removed",
    metadata: { member_name: "Morgan Lee" },
    sentence: "removed Morgan Lee from the studio",
  },
];

describe("activitySentence", () => {
  it.each(sentences)("formats $action with display metadata", ({ action, metadata, sentence }) => {
    expect(
      activitySentence({
        action,
        metadata,
      } as ActivityItem),
    ).toBe(sentence);
  });
});
