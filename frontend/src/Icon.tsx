// Simple line icons, drawn on a 24 x 24 grid.
const paths = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10",
  user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0",
  users: "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M16 3.5a4 4 0 0 1 0 7M18 14.5a7 7 0 0 1 4 6.5",
  book: "M12 6c-2-2-5-2-9-2v14c4 0 7 0 9 2 2-2 5-2 9-2V4c-4 0-7 0-9 2zM12 6v14",
  chart: "M4 20V11M10 20V4M16 20v-7M21 20H3",
  check: "M5 5h14a1 1 0 0 1 1 1v14H4V6a1 1 0 0 1 1-1zM8 3v4M16 3v4M8 13l3 3 5-5",
  clipboard: "M9 4H5v17h14V4h-4M9 3h6v4H9zM8 12h8M8 16h5",
  calendar: "M4 5h16v16H4zM4 10h16M8 3v4M16 3v4",
  megaphone: "M3 10v4h4l10 5V5L7 10zM7 14l2 6h3l-2-5M20 9v6",
  wallet: "M3 6h16v14H3zM3 6l12-3v3M19 11h2v5h-6a2.500 2.500 0 0 1 0-5z",
  receipt: "M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6",
  flame: "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 2-6 2 1 2 2 3 3 1-2 1-5 1-8z",
  snowflake: "M12 3v18M4 7.5l16 9M20 7.5l-16 9M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5",
  alert: "M12 4l9 16H3zM12 10v4M12 17v.5",
  message: "M4 5h16v12H10l-5 4v-4H4zM8 10h8M8 13h5",
  spark: "M12 3l2 6 6 2-6 2-2 7-2-7-6-2 6-2z",
  cap: "M2 9l10-5 10 5-10 5zM6 11v5c3 3 9 3 12 0v-5M22 9v6",
  bell: "M6 17V11a6 6 0 0 1 12 0v6l2 1H4zM10 21h4",
  search: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l5 5",
  menu: "M4 6h16M4 12h16M4 18h16",
  logout: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
  down: "M6 9l6 6 6-6",
  left: "M15 6l-6 6 6 6",
  right: "M9 6l6 6-6 6",
  shield: "M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6zM9 12l2 2 4-4",
  lock: "M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zM8 11V8a4 4 0 0 1 8 0v3M12 15v2",
};

export type IconName = keyof typeof paths;

export default function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
