// Browsers have no Uzbek names of months ("2026 M12 23"), so every language gets 23.12.2026.
const day = { day: "2-digit", month: "2-digit", year: "numeric" } as const;
const short = new Intl.DateTimeFormat("ru", day);
const long = new Intl.DateTimeFormat("ru", { ...day, hour: "2-digit", minute: "2-digit" });

export const showDate = (value: string) => short.format(new Date(value));
export const showTime = (value: string) => long.format(new Date(value));
