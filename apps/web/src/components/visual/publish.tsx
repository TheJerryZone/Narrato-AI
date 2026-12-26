import { useState } from "react";
import { architectFetch } from "../architect/architect-client";
import { cast, saveBlob, type Desk } from "./board";
import { targets, output, type Target, type Format } from "./export";
import { Choices, Select, Picture } from "./fields";
import { Sheet } from "./composer";
export function Publish({ d }: { d: Desk }) {
  const [target, choose] = useState<Target>("Full project"),
    [format, setFormat] = useState<Format>("PDF"),
    [profile, setProfile] = useState("Native · 1×"),
    [person, select] = useState(""),
    [slice, cut] = useState("1280"),
    [note, say] = useState("");
  const scale = profile.startsWith("Proof")
    ? 0.5
    : profile.startsWith("Large")
      ? 2
      : 1;
  function download() {
    void d.action(async () => {
      say("");
      const log = (status: string, size?: number) =>
        architectFetch(d.path + "/exports", {
          method: "POST",
          body: JSON.stringify({
            target,
            profile: `${profile} / ${format} / ${slice}`,
            version: d.studio.project.version,
            status,
            size,
          }),
        });
      let result;
      try {
        result = await output(d, target, format, scale, person, Number(slice));
      } catch (e) {
        await log("failed").catch(() => {});
        throw e;
      }
      saveBlob(`${d.board.title}-${result.filename}`, result.blob);
      say(
        `Prepared ${Math.ceil(result.blob.size / 1024)} KiB · ${result.filename}`,
      );
      await log("completed", result.blob.size);
    });
  }
  return (
    <div className="vp-split">
      <section>
        {d.page && (
          <>
            <Select
              label="Preview sheet"
              value={d.page.id}
              items={d.board.pages.map((p) => ({ id: p.id, name: p.title }))}
              set={d.choose}
            />
            <div
              className="vp-proof"
              style={{ aspectRatio: `${d.page.width}/${d.page.height}` }}
            >
              <Sheet d={d} page={d.page} />
            </div>
          </>
        )}
        {!d.page && d.panel && (
          <Picture world={d.world} id={d.panel.asset_id} alt={d.panel.title} />
        )}
      </section>
      <aside>
        <h3>Production output</h3>
        <Choices
          label="Export target"
          list={[...targets]}
          value={target}
          set={(v) => {
            choose(v as Target);
            if (["Current page", "Vertical episode"].includes(v))
              d.choose(
                d.board.pages.find(
                  (p) => p.vertical === (v === "Vertical episode"),
                )?.id || "",
              );
          }}
        />
        {target === "Individual panel" && (
          <Select
            label="Panel"
            value={d.panel?.id}
            items={d.board.panels.map((p) => ({ id: p.id, name: p.title }))}
            set={d.pick}
          />
        )}
        {target === "Character sheet" && (
          <Select
            label="Character"
            empty="Select a character"
            value={person}
            items={cast(d.world)}
            set={select}
          />
        )}
        {target !== "Asset collection" && (
          <>
            <Choices
              label="Format"
              list={["PNG", "JPEG", "PDF"]}
              value={format}
              set={(v) => setFormat(v as Format)}
            />
            <Choices
              label="Output profile"
              list={["Proof · 0.5×", "Native · 1×", "Large · 2×"]}
              value={profile}
              set={setProfile}
            />
            <Choices
              label="Vertical slice height · design px"
              list={["1280", "1600", "2048", "4096"]}
              value={slice}
              set={cut}
            />
          </>
        )}
        <p>
          Exports use visible layers from the saved cut, including draft
          artwork. Review lettering and page breaks before publishing. PDF pages
          are rasterized. Multiple files are bundled as ZIP.
        </p>
        {d.dirty && <p>Save your changes before exporting.</p>}
        <button className="vp-main" disabled={d.dirty} onClick={download}>
          Download production
        </button>
        <p role="status">{note}</p>
      </aside>
    </div>
  );
}
