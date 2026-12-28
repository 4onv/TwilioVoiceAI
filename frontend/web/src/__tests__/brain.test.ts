import { expect, it, vi } from "vitest";
import { createBrain, nearest, type Engine, type Message } from "../chat/brain";

const kit = {
  character: "You are Levi.",
  examples: [{ caller: "Who's Blue?", levi: "My husky." }],
  notes: [
    { about: "dog", text: "Blue's my husky." },
    { about: "mom", text: "Mary's my mom." },
    { about: "work", text: "He writes songs." },
  ],
};

function vector(text: string) {
  if (/dog|Blue/.test(text)) return [2, 0, 0, 0];
  if (/mom/.test(text)) return [0, 3, 0, 0];
  if (/work/.test(text)) return [0, 0, 1, 0];
  return [0, 0, 0, 1];
}

function fakeEngine() {
  const asked: Message[][] = [];
  const complete = vi.fn(async (messages: Message[]): Promise<string> => {
    asked.push(messages);
    return messages.at(-1)!.content.endsWith("Hi!") ? "Hey." : "Draft.";
  });
  return { asked, complete, embed: async (texts: string[]) => texts.map(vector) } satisfies
    Engine & { asked: Message[][] };
}

it("finds close notes, keeps near ties and ignores weak matches", () => {
  const index = [[1, 0], [0.98, 0.199], [0, 1]];
  expect(nearest([5, 0], index)).toEqual([0, 1]);
  expect(nearest([0, 1], index)).toEqual([2]);
  expect(nearest([-1, 0], index)).toEqual([]);
  expect(nearest([1, 0], [])).toEqual([]);
});

it("reads the character once up front and adds only the matching notes", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  expect(engine.asked).toHaveLength(1);
  const [base] = engine.asked;
  expect(base![1]!.content).toBe("Notes about you: Blue's my husky.\nCaller: Who's Blue?");

  expect(await draft({ caller: "Tell me about your mom", said: "" })).toBe("Draft.");
  const sent = engine.asked[1]!;
  expect(sent.slice(0, base!.length)).toEqual(base);
  expect(sent.at(-2)).toEqual({ role: "assistant", content: "Hey." });
  expect(sent.at(-1)!.content).toBe("Notes about you: Mary's my mom.\nCaller: Tell me about your mom");
});

it("prefills again after each reply without keeping the old chat", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  await draft({ caller: "I love pizza", said: "" });
  await draft({ caller: "I love trains", said: "" });
  expect(engine.asked[2]).toEqual(engine.asked[0]);
  expect(JSON.stringify(engine.asked[3])).not.toContain("pizza");
});

it("passes on Levi's last question only for a short answer", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  const last = () => engine.asked.filter(m => !m.at(-1)!.content.endsWith("Hi!")).at(-1)!.at(-1)!.content;
  await draft({ caller: "the last song", said: "What keeps looping?" });
  expect(last()).toBe("You just asked: What keeps looping?\nCaller: the last song");
  await draft({ caller: "What time?", said: "What keeps looping?" });
  expect(last()).toBe("Caller: What time?");
  await draft({ caller: "the last song", said: "Good night." });
  expect(last()).toBe("Caller: the last song");
});

it("recovers after one failed reply", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  engine.complete.mockRejectedValueOnce(new Error("lost"));
  await expect(draft({ caller: "Hello there", said: "" })).rejects.toThrow("lost");
  expect(await draft({ caller: "Hello again", said: "" })).toBe("Draft.");
});

it("says the note itself when a question gets an unrelated answer", async () => {
  const engine = fakeEngine();
  const draft = await createBrain(engine, kit);
  expect(await draft({ caller: "Got a dog?", said: "" })).toBe("Blue's my husky.");
  expect(await draft({ caller: "I walked my dog", said: "" })).toBe("Draft.");
  expect(await draft({ caller: "How's work?", said: "" })).toBe("Draft.");
  engine.complete.mockResolvedValueOnce("<think>\n\n</think>\n\nNo, I don't have a husky.");
  expect(await draft({ caller: "Got a dog?", said: "" })).toBe("Blue's my husky.");
  engine.complete.mockResolvedValueOnce("I have a husky!");
  expect(await draft({ caller: "Got a dog?", said: "" })).toBe("I have a husky!");
});
