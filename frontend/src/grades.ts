// The same list as in school/models.py.
export const grades = [
  { value: -1, label: "PP1" },
  { value: 0, label: "PP2" },
  ...Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: `Grade ${i + 1}` })),
];
