// The words a child reads about their streak. Change them here.
// They are ready-made sentences, filled in with the child's name and homework.
import type { Homework, Streak } from "../types";

type Message = { title: string; text: string };

// Chooses one wording. The same homework always gives the same one, so the
// words don't change while the child is reading.
function pick<T>(choices: T[], seed: number): T {
  return choices[seed % choices.length];
}

// Right after handing in. Null means there is nothing special to say.
export function cheer(before: Streak, now: Streak, name: string, work: Homework): Message | null {
  const n = now.current;
  const say = (...choices: Message[]) => pick(choices, work.id);

  if (work.submission?.is_late) {
    return say(
      { title: `Thank you, ${name}.`, text: "It was late, but finishing it still helps you learn." },
      { title: `You finished it, ${name}!`, text: "Next time, try to hand it in before the due date." },
    );
  }
  if (n <= before.current) return null; // changed work that was already handed in

  const badge = now.badges.filter((b) => !before.badges.includes(b)).pop();
  if (badge && before.badges.length === 0) {
    return say(
      { title: `Your very first badge, ${name}!`, text: `${badge} in a row. This badge is yours to keep.` },
      { title: `${name}, you earned your first badge!`, text: `That is ${badge} on time in a row. Show it to your family!` },
    );
  }
  if (badge) {
    return say(
      { title: `New badge, ${name}: ${badge} in a row!`, text: `Your ${work.subject} homework earned it. It is yours to keep.` },
      { title: `${badge} in a row, ${name}!`, text: `You now have ${now.badges.length} badges. Fantastic work!` },
      { title: `Look at you, ${name}!`, text: `${badge} on time in a row, and a new badge to keep.` },
    );
  }
  if (n === 1 && before.best === 0) {
    return say(
      { title: `Great start, ${name}!`, text: "Your homework streak has begun." },
      { title: `Well done, ${name}!`, text: `Your ${work.subject} homework is the first in your streak.` },
    );
  }
  if (n === 1) {
    return say(
      { title: `Welcome back, ${name}!`, text: "A new streak starts today." },
      { title: `Good to see you try again, ${name}!`, text: `Your best is ${now.best} in a row. You can beat it!` },
    );
  }
  if (now.next_badge && now.next_badge - n === 1) {
    return say(
      { title: `So close, ${name}!`, text: `One more on time for your ${now.next_badge} badge.` },
      { title: `${n} in a row, ${name}!`, text: `Your ${now.next_badge} badge is just one homework away.` },
    );
  }
  // Only a real record: they lost a streak before and have now passed it.
  const lostOneBefore = before.history.some((h) => h.result === "missed");
  if (lostOneBefore && now.best > before.best) {
    return say(
      { title: `Your best ever, ${name}!`, text: `${n} in a row. Your old best was ${before.best}.` },
      { title: `A new record, ${name}!`, text: `You beat your best of ${before.best}. Now it is ${n}.` },
    );
  }
  return say(
    { title: `Well done, ${name}!`, text: `Your ${work.subject} homework makes it ${n} in a row.` },
    { title: `${n} in a row, ${name}!`, text: `"${work.title}" is handed in on time. Keep going!` },
    { title: `Nice work, ${name}!`, text: `That is ${n} on time in a row.` },
    { title: `You did it, ${name}!`, text: `${work.subject} is done, and your streak is now ${n}.` },
  );
}

// The line under the flame on the child's first page.
export function homeNote(s: Streak, name: string): string {
  const last = s.history[0];
  const seed = s.history.length + s.current;
  if (last?.result === "freeze") {
    return `A freeze saved your streak, ${name}, when "${last.title}" was not in on time.`;
  }
  if (last?.result === "missed") {
    return pick([
      `"${last.title}" was not in on time, ${name}, but that's okay. Your next one starts a new streak!`,
      `Everyone misses one sometimes, ${name}. Hand in your next homework on time and start again!`,
    ], seed);
  }
  if (s.current === 0) return `Hand in your next homework on time to start your streak, ${name}!`;
  if (s.next_badge && s.next_badge - s.current === 1) {
    return `Just one more for your ${s.next_badge} badge, ${name}!`;
  }
  return pick([`Keep it burning, ${name}!`, `You're doing great, ${name}!`, `Great habit, ${name}!`], seed);
}
