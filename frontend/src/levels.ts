import type { Tone } from "./sampleData";
import type { Level } from "./types";

// The colour of each level, from 1 (highest) to 4 (lowest).
export const levelTones: Record<number, Tone> = { 1: "green", 2: "blue", 3: "amber", 4: "red" };

// Shows the level while marks are typed. Django works it out the same way when saving.
export function levelOf(percent: number, levels: Level[]) {
  const rounded = Math.floor(percent + 0.5);
  return levels.find((l) => rounded >= l.min_percent);
}
