import type { UniverseGenre } from "@narrato/contracts";

const PALETTES: Record<string, [string, string, string]> = {
  fantasy: ["#f5b454", "#7c63f2", "#0d1430"],
  dark_fantasy: ["#c96d54", "#48266d", "#09060e"],
  science_fiction: ["#8fb4ff", "#3b6cf6", "#060b1d"],
  cyberpunk: ["#ff5ec4", "#2ce0ff", "#090516"],
  post_apocalyptic: ["#e09b58", "#6d503a", "#100b08"],
  action: ["#ff8a5b", "#d4402a", "#14080a"],
  adventure: ["#ffd58a", "#3fa7a0", "#071718"],
  drama: ["#d5dae6", "#6b7699", "#0b0d16"],
  romance: ["#ff9fb8", "#a85bd6", "#170a19"],
  mystery: ["#7fd1c7", "#2a4d73", "#050c14"],
  thriller: ["#ff6b7d", "#3a2a6b", "#0a0612"],
  horror: ["#c9443f", "#3b0f1a", "#060304"],
  comedy: ["#ffe27a", "#ff8f5e", "#1a1008"],
  slice_of_life: ["#ffd3a8", "#7fb7d9", "#0c121a"],
  historical: ["#e7c38f", "#8a5a33", "#120c07"],
  supernatural: ["#a08bff", "#36d6c4", "#070a18"],
  anime_manga: ["#ff7ba9", "#5c7cfa", "#0c081a"],
  superhero: ["#ffd452", "#3b82f6", "#070d1e"],
  hybrid: ["#b392ff", "#52d1b8", "#070c18"],
  sports: ["#7dffb0", "#2a8cff", "#06121a"],
  other: ["#9aa3ba", "#5b8cff", "#090d1a"],
};

function seeded(seed: string) {
  let h = 1779033703 ^ seed.length;
  for (let i = 0; i < seed.length; i++) {
    h = Math.imul(h ^ seed.charCodeAt(i), 3432918353);
    h = (h << 13) | (h >>> 19);
  }
  return () => {
    h = Math.imul(h ^ (h >>> 16), 2246822507);
    h = Math.imul(h ^ (h >>> 13), 3266489909);
    h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  };
}

export function UniverseArt({
  seed,
  genre,
  className,
}: {
  seed: string;
  genre: UniverseGenre;
  className?: string;
}) {
  const random = seeded(seed);
  const [light, mid, deep] = PALETTES[genre] ?? PALETTES.other;
  const id = `ua-${seed.replace(/[^a-z0-9]/gi, "").slice(0, 12)}`;
  const planetX = 110 + random() * 180;
  const planetR = 55 + random() * 55;
  const planetY = 120 + random() * 60;
  const ringTilt = -18 + random() * 36;
  const hasRing = random() > 0.4;
  const moons = Array.from({ length: 1 + Math.floor(random() * 3) }, () => ({
    x: 30 + random() * 340,
    y: 20 + random() * 90,
    r: 2 + random() * 7,
  }));
  const stars = Array.from({ length: 46 }, () => ({
    x: random() * 400,
    y: random() * 200,
    r: random() * 1.1 + 0.2,
    o: random() * 0.7 + 0.15,
  }));
  const ridges = Array.from({ length: 3 }, (_, layer) => {
    const base = 250 + layer * 18;
    const points = Array.from({ length: 9 }, (_, index) => {
      const x = index * 50;
      const y = base - random() * (34 - layer * 8);
      return `${x},${y.toFixed(1)}`;
    });
    return `0,300 ${points.join(" ")} 400,300`;
  });

  return (
    <svg
      viewBox="0 0 400 300"
      preserveAspectRatio="xMidYMid slice"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={`${id}-sky`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={deep} />
          <stop offset="0.75" stopColor={mid} stopOpacity="0.35" />
          <stop offset="1" stopColor={deep} />
        </linearGradient>
        <radialGradient id={`${id}-planet`} cx="0.35" cy="0.3" r="0.8">
          <stop offset="0" stopColor={light} stopOpacity="0.95" />
          <stop offset="0.45" stopColor={mid} stopOpacity="0.8" />
          <stop offset="1" stopColor={deep} />
        </radialGradient>
        <radialGradient id={`${id}-glow`} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor={light} stopOpacity="0.35" />
          <stop offset="1" stopColor={light} stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect width="400" height="300" fill={`url(#${id}-sky)`} />
      {stars.map((star, index) => (
        <circle key={index} cx={star.x} cy={star.y} r={star.r} fill="#fff" opacity={star.o} />
      ))}
      <circle cx={planetX} cy={planetY} r={planetR * 1.7} fill={`url(#${id}-glow)`} />
      <circle cx={planetX} cy={planetY} r={planetR} fill={`url(#${id}-planet)`} />
      {hasRing && (
        <ellipse
          cx={planetX}
          cy={planetY}
          rx={planetR * 1.65}
          ry={planetR * 0.28}
          fill="none"
          stroke={light}
          strokeOpacity="0.45"
          strokeWidth="1.2"
          transform={`rotate(${ringTilt} ${planetX} ${planetY})`}
        />
      )}
      {moons.map((moon, index) => (
        <circle key={index} cx={moon.x} cy={moon.y} r={moon.r} fill={light} opacity="0.55" />
      ))}
      {ridges.map((points, index) => (
        <polygon key={index} points={points} fill={deep} opacity={0.75 + index * 0.1} />
      ))}
      <rect width="400" height="300" fill={`url(#${id}-sky)`} opacity="0.25" />
    </svg>
  );
}
