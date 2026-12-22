# The rules of the External AI questions

**Draft, waiting for the person's approval. No agent uses it yet.**

Both agents read this file. The drafter writes questions by these rules, and the evaluator checks questions against
them. A person decides the rules. A script checks the parts marked *(script)*, so do not judge those.

**External AI** is unknown AI outside the organisation that comes in after its information: directly (scrapers, other
people's agents and MCP clients) or through its people (AI-made phishing, deepfakes). Every organisation is asked every
question, whether it uses AI or not. Usually one question becomes one point the client ticks, so a question that asks two
things, or the wrong thing, ends up as a point nobody can tick correctly.

- **One item** is one CSF 2.0 subcategory with all its questions.
- Its **threat** says what AI outside changes for the outcome, and its **impact** what that hits. Both are a person's
  decision: write from them, never change them or argue with them.

## The rules

**E1. Ask how a practice is done.** A question asks how something is done, how often, or what happens when. It is never
answered by "yes" or "we have a policy".

**E2. Never ask who does it, or where it is recorded.** The client answers those in the "Who does it (team)" and Evidence
columns. *(script: a sentence that starts with "Who ..." or asks "Where is ... recorded"; other likely wording is a hint)*
- Not allowed: who owns, decides, approves, reviews or updates something; where it is kept, written down or published.
- "How often" may stay. "Recorded" is fine when recording is the practice.
- **When a "who" hides a practice, keep the practice,** if the threat asks for it: "who has the authority to block?"
  becomes how that authority is given in advance.

**E3. One question, one ask.** If a client could honestly do one part and not the other, it is two questions.
- The steps of one job are one ask: "spotted, blocked and followed up".
- Examples after "for example" are one ask, however many there are. "How often" after the practice is not a second ask,
  when it is about that same practice.
- Do not split by habit: keep the main ask, and make the lesser one an example or leave it out (E6).

**E4. Ask what the threat changes in the outcome.**
- The question asks the **main practice** the threat calls for: the one an assessor would ask first. Its smaller points
  become examples, or are left out.
- It asks the outcome's own kind of practice. If the outcome is that something is set, ask how it is set; if it is
  that something is recorded, ask how it is recorded.
- It asks nothing that neither the threat nor the outcome supports: no invented risk, number or practice.
- **Ask about the practice as it is now, not what was changed.** An organisation that already did it well has changed
  nothing, and must still be able to answer.

**E5. About AI outside, and not asked elsewhere.**
- A question that reads the same with the threat taken out is general security. The CSF sheet asks that.
- Not External AI: a supplier's AI, and the organisation's own AI (both are in the AI RMF sheet); an agent acting with a real
  customer's own access (the CSF sheet).
- No practice is asked twice, here or in the CSF or AI RMF sheets, also not in other words. The same words twice: *(script)*.
- The same topic at another step is not a repeat: the risk accepted (GV.RM-02), the threat identified (ID.RA-03) and the
  risk rated (ID.RA-04).

**E6. Few questions.** Every organisation gets all of them, so each one costs every client.
- **One question per subcategory.** A second one only when the threat holds another practice that matters just as much,
  and leaving it out would hide a serious gap. Never three *(script)*.
- Never write a question for a smaller point, to cover every word of a threat, or to fill a number.
- A stored question that a person wrote or decided stays, unless it breaks another rule: fix its wording, do not drop
  it to be short.

**E7. Any organisation can answer.** Each question makes sense for one that uses no AI and has no AI policy.
- Never "your AI", "your agents" or "your models" *(script)*, and nothing about building or training AI. Outside AI
  training on the organisation's content is fine.
- When a practice needs something not every organisation has (a public API, customer onboarding), it is an example.

**E8. Plain words.** No CSF or AI RMF ids *(script)* and no vendor names. Every "it" or "their" points to something in the
question. The readers are IT, security, legal and business staff: established terms are fine (API, MCP server, deepfake,
crawler). A phrase that needs the threat to be understood ("the content that steered it") is explained where it is used.
Start with the ask, not with background on the threat.

## Must fix, or minor (for the evaluator)

A **must-fix** finding fails the item. It names the question, quotes the words, and says what a client would misread, or
what would be asked wrongly or not at all:
1. **Who or where:** it asks who does it or where it is recorded, alone or added to another ask (E2).
2. **Two asks** in one question (E3).
3. **Checkbox:** "yes" or "we have a policy" answers it (E1).
4. **Wrong practice:** it misses the main practice of the threat or the outcome, asks something neither supports, or asks
   what was changed instead of what is done (E4).
5. **The wrong number of questions:** a main practice is not asked, a question asks only a smaller point, or a second
   question is not the exception (E6). A smaller point that nobody asks is never a finding.
6. **Asked twice,** here or in another sheet (E5).
7. **Wrong reader:** an organisation with no AI cannot answer it, or it is about the organisation's own or a supplier's AI
   (E5, E7).
8. **Not about AI outside:** it reads the same with the threat taken out (E5).
9. **Not understandable:** a word points to nothing, or a term is made up or unexplained (E8).

A **minor** finding is everything else that could read better while the client still answers correctly: awkward wording,
background before the ask, a better example. It is a note and never fails the item.

## Worked examples

To be added from the person's decisions on the stored questions.
