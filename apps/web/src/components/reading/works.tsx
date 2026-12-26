import Image from "next/image";
import Link from "next/link";
import { KINDS, type Schema, type Work } from "./client";

export function Cover({ work, size = 300 }: { work: Work; size?: number }) {
  return work.has_cover ? (
    <Image
      className="rd-cover"
      src={`/api/reading/works/${work.slug}/cover`}
      alt=""
      width={size}
      height={size * 1.5}
      unoptimized
    />
  ) : (
    <span className="rd-cover rd-blank" aria-hidden="true">
      {work.title}
    </span>
  );
}

export function Shelf({ title, works }: { title: string; works: Work[] }) {
  if (!works.length) return null;
  return (
    <section className="rd-shelf">
      <h2>{title}</h2>
      <ul>
        {works.map((w) => (
          <li key={w.slug}>
            <Link href={`/read/${w.slug}`}>
              <Cover work={w} />
              <strong>{w.title}</strong>
            </Link>
            <small>
              {KINDS[w.kind]}
              {w.genre && ` · ${w.genre}`}
            </small>
            {w.creator && (
              <Link className="rd-by" href={`/creators/${w.creator.handle}`}>
                {w.creator.name}
              </Link>
            )}
            {w.recent_readers > 0 && (
              <small>
                {w.recent_readers} {w.recent_readers === 1 ? "reader" : "readers"} this week
              </small>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export function CreatorLink({ creator }: { creator: Schema["Creator"] }) {
  return (
    <Link className="rd-creator" href={`/creators/${creator.handle}`}>
      {creator.has_picture ? (
        <Image
          src={`/api/reading/creators/${creator.handle}/picture`}
          alt=""
          width={44}
          height={44}
          unoptimized
        />
      ) : (
        <span aria-hidden="true">{creator.name[0]}</span>
      )}
      {creator.name}
    </Link>
  );
}
