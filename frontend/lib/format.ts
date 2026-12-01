const t = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const d = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const parse = (iso: string) => new Date(iso + (/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? "" : "Z")); // API timestamps are naive UTC
export const utcTime = (iso: string | null) => (iso ? `${t.format(parse(iso))} UTC` : null);
export const utcDateTime = (iso: string) => `${d.format(parse(iso))} UTC`;
