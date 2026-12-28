import { expect, it, vi } from "vitest";
import { createBrain, nearest, plain, type Engine, type Message } from "../chat/brain";

const kit = {
  character: "You are Levi.",
  examples: [{ caller: "Who's Blue?", levi: "My husky." }],
  notes: [
    { about: ["dog", "pet husky"], text: "Blue's my husky." },
    { about: ["mom"], text: "Mary's my mom." },
    { about: ["work"], text: "He writes songs." },
  ],
};

function vector(text: string) {
  if (/dog|husky|Blue/.test(text)) return [2, 0, 0, 0];
  if (/mom/.test(text)) return [0, 3, 0, 0];
  if (/work/.test(text)) return [0, 0, 1, 0];
  return [0, 0, 0, 1];
}

function fakeEngine() {
  const asked: Message[][] = [];
  const complete = vi.fn(async (messages: Message[], _detailed?: boolean): Promise<string> => {
    asked.push(messages);
    return messages.at(-1)!.content.endsWith("Hi!") ? "Hey." : "Draft.";
  });
  return { asked, complete, embed: async (texts: string[]) => texts.map(vector) } satisfies
    Engine & { asked: Message[][] };
}

const ask = (caller: string, more = {}) =>
  ({ caller, said: "", before: "", detailed: false, ...more });

it("finds close notes, keeps near ties and ignores weak matches", () => {
  const index = [
    { note: 0, vector: [1, 0] }, { note: 1, vector: [0.98, 0.199] },
    { note: 2, vector: [0, 1] }, { note: 0, vector: [0.6, 0.8] },
  ];
  expect(nearest([5, 0], index)).toEqual([0, 1]);
  expect(nearest([5, 0], index, 1)).toEqual([0]);
  expect(nearest([0, 1], index)).toEqual([2]);
  expect(nearest([-1, 0], index)).toEqual([]);
  expect(nearest([1, 0], [])).toEqual([]);
});

it("reads casual typing", () => {
  expect(plain("whats ur fav thing lol")).toBe("what's your favorite thing");
  expect(plain("What's up?")).toBe("What's up?");
  expect(plain("lol")).toBe("lol");
});

it("reads the character once up front and adds only the matching notes", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  expect(engine.asked).toHaveLength(1);
  const [base] = engine.asked;
  expect(base![1]!.content).toBe("Notes about you: Blue's my husky.\nCaller: Who's Blue?");

  expect(await draft(ask("I called my mom")))
    .toEqual({ draft: "Draft.", spare: "Mary's my mom." });
  const sent = engine.asked[1]!;
  expect(sent.slice(0, base!.length)).toEqual(base);
  expect(sent.at(-2)).toEqual({ role: "assistant", content: "Hey." });
  expect(sent.at(-1)!.content).toBe("Notes about you: Mary's my mom.\nCaller: I called my mom");
});

it("carries on for three turns, then starts fresh from the character", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  await draft(ask("I love pizza with extra cheese on top"));
  const first = engine.asked.at(-1)!;
  await draft(ask("I love trains", { said: "Draft." }));
  expect(engine.asked.at(-1)!.slice(0, first.length)).toEqual(first);
  expect(engine.asked).toHaveLength(3);
  await draft(ask("I love boats", { said: "Draft." }));
  expect(engine.asked.at(-1)).toEqual(engine.asked[0]);
  await draft(ask("I once drove a very long way north", { said: "Draft." }));
  expect(JSON.stringify(engine.asked.at(-1))).not.toContain("pizza");
});

it("starts fresh when Levi said something other than the draft", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  await draft(ask("I love pizza with extra cheese on top"));
  await draft(ask("whats up", { said: "I play guitar.", before: "hello" }));
  const contents = engine.asked.at(-1)!.map(m => m.content);
  expect(contents.join()).not.toContain("pizza");
  expect(contents.slice(-3)).toEqual(["Caller: hello", "I play guitar.", "Caller: what's up"]);
});

it("does not repeat an old exchange for a long message", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  await draft(ask("I once drove a very long way north", { said: "I play guitar.", before: "hi" }));
  expect(JSON.stringify(engine.asked.at(-1))).not.toContain("guitar");
});

it("asks for a longer answer to a detailed question", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  await draft(ask("Describe your dog", { detailed: true }));
  expect(engine.asked[1]!.at(-1)!.content).toContain("three or four sentences");
  expect(engine.complete.mock.calls[1]![1]).toBe(true);
});

it("recovers after one failed reply", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  engine.complete.mockRejectedValueOnce(new Error("lost"));
  await expect(draft(ask("Hello there"))).rejects.toThrow("lost");
  expect(await draft(ask("Hello again"))).toEqual({ draft: "Draft.", spare: "" });
});

it("says the note itself when a question gets an unrelated or wrong answer", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  const said = async (caller: string) => (await draft(ask(caller))).draft;
  expect(await said("u got a dog")).toBe("Blue's my husky.");
  expect(await said("do u have a dog")).toBe("Blue's my husky.");
  expect(await said("I walked my dog")).toBe("Draft.");
  expect(await said("How's work?")).toBe("Draft.");
  engine.complete.mockResolvedValueOnce("<think>\n\n</think>\n\nNo, I don't have a husky.");
  expect(await said("Got a dog?")).toBe("Blue's my husky.");
  engine.complete.mockResolvedValueOnce("I have a husky!");
  expect(await said("Got a dog?")).toBe("I have a husky!");
});
