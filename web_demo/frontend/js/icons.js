// Original line icons, drawn on a common 24-unit grid.
const paths = {
 overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 monitoring:"M3 5h12v14H3z M15 10l6-4v12l-6-4z",
 inspections:"M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M2 12h20M7 8h10M7 16h10",
 verification:"M8 5H4v16h16V5h-4M8 3h8v4H8z M8 14l3 3 5-6",
 categories:"M12 2 2 7l10 5 10-5z M2 12l10 5 10-5M2 17l10 5 10-5",
 batches:"M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5M12 12v10M7 5l9 5",
 weights:"M4 3h16q2 0 2 2v14q0 2-2 2H4q-2 0-2-2V5q0-2 2-2M6 9q6-6 12 0l-3 4H9z M12 13l2-4",
 traceability:"M3 3h6v6H3z M15 3h6v6h-6z M3 15h6v6H3z M14 14h3v3h4m0-4v1m-7 3v4h3m4 0h-1",
 history:"M3 10a9 9 0 1 1 1 7M3 4v6h6 M12 7v6l4 2",
 analytics:"M3 3v18h18 M8 16v-5m5 5V5m5 11V8",
 dispatch:"M2 6h12v11H8m-4 0H2V6 M14 9h4l4 5v3h-2m-4 0h-2M8 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
 audit:"M12 2l9 4v5q0 7-9 11-9-4-9-11V6z M8 12l3 3 5-6",
 notifications:"M4 17h16l-2-3V9a6 6 0 1 0-12 0v5z M10 20q2 3 4 0 M12 3V2",
 settings:"M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10 M7 4h4v4H7z M13 10h4v4h-4z M7 16h4v4H7z",
 search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
 menu:"M3 5h18M3 12h18M3 19h18", sidebar:"M3 4h18v16H3z M9 4v16",
 down:"M6 9l6 6 6-6",arrow:"M6 18 18 6M6 6h12v12",right:"M4 12h16m-6-6 6 6-6 6",
 close:"M5 5l14 14M5 19 19 5", calendar:"M3 5h18v16H3zM3 10h18M8 3v5m8-5v5",
 user:"M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 8 0 1 1 16 0",
 refresh:"M21 10a9 9 0 0 0-16-4L3 9m0-6v6h6M3 14a9 9 0 0 0 16 4l2-3m0 6v-6h-6",
 upload:"M12 16V3M6 9l6-6 6 6M3 14v7h18v-7",
 download:"M12 3v13M6 10l6 6 6-6M3 16v5h18v-5",
 check:"M4 12l5 5L20 6",plus:"M4 12h16M12 4v16",
 activity:"M2 12h5l4-9 4 18 3-9h4", list:"M3 6h1m4 0h13M3 12h1m4 0h13M3 18h1m4 0h13",
 print:"M6 8V3h12v5M6 18H3V9h18v9h-3M6 14h12v7H6z",
 warning:"M12 3 2 21h20zM12 9v5m0 3v.3",clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v6l4 2"
};
export function icon(name,size=19) {
 return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]||paths.activity}"/></svg>`;
}
export const logo = `<svg viewBox="0 0 40 40" width="37" height="37" aria-hidden="true"><path fill="#F25623" d="M13 2h15L18 18H3zM21 21h16L27 38H11z"/><path fill="#171717" d="M3 21h14L9 34H3zM31 6h6v12H23z"/></svg>`;
