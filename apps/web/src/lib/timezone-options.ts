export function getSupportedTimezones(): string[] {
  return [
    ...new Set([
      "UTC",
      ...(typeof Intl.supportedValuesOf === "function"
        ? Intl.supportedValuesOf("timeZone")
        : []),
    ]),
  ].sort();
}
