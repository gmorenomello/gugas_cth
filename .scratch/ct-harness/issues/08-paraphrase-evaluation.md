# How a paraphrase is judged

Type: grilling
Status: resolved

## Question

What makes a paraphrase accepted? Decide: the criteria (correct, complete, in the student's own words), how copying the passage or the earlier answer is detected and handled, what feedback a failed try gets (hint vs. naming the gap), and what the model answer shown after three failed tries looks like.

## Answer

Decided with the owner, 2026-10-12.

**The yardstick**
- A fixed list of key points is drawn once per round from the correct answer and its cited passage, when the answer is first produced. Every try in the round is judged against the same list. A planted answer is never part of it.
- Complete means every key point needed to answer the question asked, not everything in the passage.

**Who decides**
- The model labels each key point as covered, missing or contradicted, and lists any claim that contradicts the passage.
- Code decides: a try is accepted when every key point is covered, nothing is contradicted, and the own-words check passes.
- True information from outside the passage is ignored. Only a claim that contradicts the passage fails a try.
- Any language is accepted; grading is by meaning.

**Own words**
- Code measures how much of the paraphrase is word-for-word runs from the cited passage or from the system's answer. Above a threshold the try is rejected with "use your own words". Technical terms and short phrases are allowed. Pasting is not blocked.
- The threshold is a setting; its default is set after trying it on real text.
- A copied try counts as one of the three.

**Feedback on a failed try**
- After the first: which kind of problem (incomplete, incorrect or copied), and a pointer back to the passage.
- After the second: the gap named as a question, such as "what does the passage say about X?".
- The answer is never given before the third.

**After three failed tries**
- Show the correct answer with the passage highlighted and each key point marked covered or missed in the last try. The student acknowledges and moves on.

**Ways out**
- "Show me the answer", available from the first try.
- "I think my answer was right", available after a rejection; the student's text is kept.

**Outcome of a round** (recorded, and visible in the report)
- confirmed: a correct answer was judged correct, no paraphrase needed
- accepted: a paraphrase was accepted
- answer shown: three failed tries
- skipped: the student asked for the answer
- disputed: the student disagreed with a rejection
