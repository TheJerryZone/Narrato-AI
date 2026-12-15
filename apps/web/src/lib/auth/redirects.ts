export function safeInternalPath(value: string | null | undefined): string | undefined {
  if (!value || !value.startsWith("/") || value.includes("\\")) {
    return undefined;
  }

  const normalizedValue = value.replace(/[\u0000-\u001f\u007f]/g, (character) =>
    `%${character.charCodeAt(0).toString(16).padStart(2, "0").toUpperCase()}`,
  );

  try {
    const url = new URL(normalizedValue, "http://narrato.internal");
    if (url.origin !== "http://narrato.internal" || url.pathname.startsWith("//")) {
      return undefined;
    }
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return undefined;
  }
}
