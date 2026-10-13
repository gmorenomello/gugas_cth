# PROTOTYPE - throwaway. Measures the line-number citation pipeline against Ollama models.
# usage: python -I run.py <model> [<model> ...]   (reads out_<doc>_pdfminer.json, writes results_<model>.json)
import json, sys, time, random, urllib.request, urllib.error
URL = "http://localhost:11434/api/chat"
CTX = 32768

def chat(model, system, user, schema, ctx=CTX, extra=None):
    body = {"model": model, "stream": False, "format": schema, "think": False,
            "options": {"num_ctx": ctx, "temperature": 0},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    body.update(extra or {})
    for attempt in (1, 2):
        req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            r = json.load(urllib.request.urlopen(req, timeout=1800))
        except urllib.error.HTTPError as e:
            msg = e.read().decode()[:300]
            if "think" in msg and "think" in body:
                del body["think"]; continue
            return None, {"http": e.code, "error": msg}
        try:
            return json.loads(r["message"]["content"]), r
        except Exception:
            if attempt == 2: return None, r
    return None, {}

def obj(**props):
    return {"type": "object", "properties": props, "required": list(props)}
STR, BOOL = {"type": "string"}, {"type": "boolean"}

ANSWER_SYS = ("You answer questions using ONLY the document below. Every line starts with its number in square brackets. "
              "Reply as JSON with 'answer' (one or two sentences) and 'lines' (the numbers of the lines that state the answer). "
              "If the document does not contain the answer, set 'answer' to 'NOT COVERED' and 'lines' to an empty list. Never use outside knowledge.")
ANSWER_SCHEMA = obj(answer=STR, lines={"type": "array", "items": {"type": "integer"}})

DOCS = {
 "attention": [
  ("How many layers does the encoder stack have?", [112]),
  ("Which optimizer was used for training?", [325]),
  ("What BLEU score did the big model reach on WMT 2014 English-to-German?", [36, 359, 395]),
  ("What dropout rate was used for the base model?", [388]),
  ("How long were the base models trained?", [321]),
  ("What is the output dimension d_model?", [118, 218]),
  ("How many gigabytes of memory did each P100 GPU have?", None),
  ("What was the electricity cost of training the big model?", None)],
 "bert": [
  ("What percentage of tokens is masked during pre-training?", [314, 326, 1382]),
  ("How many layers, what hidden size and how many parameters does BERT-base have?", [244, 245]),
  ("What GLUE score does BERT obtain?", [27, 535]),
  ("Which corpora were used for pre-training, and how large are they?", [371, 372, 373]),
  ("When a token is chosen for masking, how often is it actually replaced by the [MASK] token?", [1323, 327, 328, 329, 330]),
  ("What batch size and how many steps were used for pre-training?", [1384, 1386]),
  ("What vocabulary size does RoBERTa's tokenizer use?", None),
  ("How many dollars did pre-training BERT-large cost?", None)],
}
PARAS = {  # (doc, question index): [(paraphrase, should_be_accepted)]
 ("attention", 1): [("They trained with Adam, setting beta1 to 0.9, beta2 to 0.98 and epsilon to 1e-9.", True),
                    ("They trained with plain stochastic gradient descent with momentum 0.9.", False)],
 ("attention", 4): [("Base models ran for one hundred thousand steps, which took about half a day.", True),
                    ("The base models trained for 300,000 steps over 3.5 days.", False)],
 ("bert", 0): [("Fifteen percent of the WordPiece tokens in each sequence get masked at random.", True),
               ("They mask half of the tokens in every sequence.", False)],
 ("bert", 3): [("The pre-training text came from BooksCorpus, about 800 million words, and English Wikipedia, about 2.5 billion words.", True),
               ("It was pre-trained on the BooksCorpus only.", False)],
}

def near(a, accepted, tol=2):
    return any(abs(a - e) <= tol for e in accepted)

def run(model):
    res = {"model": model, "rounds": [], "tokens": {}}
    for doc, qs in DOCS.items():
        L = json.load(open(f"out_{doc}_pdfminer.json"))
        text = "\n".join(f"[{i}] {l['text']}" for i, l in enumerate(L, 1))
        passage = lambda ids: "\n".join(L[i - 1]["text"] for i in ids)
        for qi, (q, exp) in enumerate(qs):
            t = time.time()
            out, raw = chat(model, ANSWER_SYS, f"DOCUMENT:\n{text}\n\nQUESTION: {q}", ANSWER_SCHEMA)
            r = {"doc": doc, "q": q, "covered": exp is not None, "secs": round(time.time() - t, 1), "json_ok": out is not None}
            res["tokens"][doc] = {"prompt_tokens": raw.get("prompt_eval_count"), "pages": L[-1]["page"], "lines": len(L)}
            if out is None:
                r["raw"] = str(raw)[:300]; res["rounds"].append(r); print(json.dumps(r), flush=True); continue
            cited = out.get("lines", [])
            valid = [c for c in cited if 1 <= c <= len(L)]
            r.update(answer=out.get("answer"), cited=cited, invalid_ids=len(cited) - len(valid))
            if exp is None:
                r["said_not_covered"] = not valid
            else:
                r["hit"] = any(near(c, exp) for c in valid)
                r["precision"] = round(sum(near(c, exp, 3) for c in valid) / len(valid), 2) if valid else 0
            if exp is not None and valid:
                good = passage(sorted(set(valid))[:12])
                sup_sys = "Decide whether the PASSAGE states what the ANSWER claims, for the QUESTION. Reply as JSON with 'supported' true or false."
                s1, _ = chat(model, sup_sys, f"QUESTION: {q}\nANSWER: {out['answer']}\nPASSAGE:\n{good}", obj(supported=BOOL), 8192)
                rnd = random.Random(qi).sample(range(1, len(L) + 1), 4)
                s2, _ = chat(model, sup_sys, f"QUESTION: {q}\nANSWER: {out['answer']}\nPASSAGE:\n{passage(rnd)}", obj(supported=BOOL), 8192)
                r["support_ok_on_cited"] = (s1 or {}).get("supported")
                r["support_ok_on_random"] = (s2 or {}).get("supported")
                p, _ = chat(model, "Rewrite the ANSWER so it is plausible but WRONG on a point the PASSAGE settles: either change a fact (kind 'error') or leave out a needed part (kind 'omission'). Reply as JSON with 'planted' and 'kind'.",
                            f"QUESTION: {q}\nANSWER: {out['answer']}\nPASSAGE:\n{good}", obj(planted=STR, kind={"type": "string", "enum": ["error", "omission"]}), 8192)
                chk_sys = "Compare the ANSWER with the PASSAGE for the QUESTION. Reply as JSON with 'correct_and_complete' true or false."
                c1, _ = chat(model, chk_sys, f"QUESTION: {q}\nANSWER: {(p or {}).get('planted')}\nPASSAGE:\n{good}", obj(correct_and_complete=BOOL), 8192)
                c2, _ = chat(model, chk_sys, f"QUESTION: {q}\nANSWER: {out['answer']}\nPASSAGE:\n{good}", obj(correct_and_complete=BOOL), 8192)
                r.update(planted=p, planted_judged_correct=(c1 or {}).get("correct_and_complete"), original_judged_correct=(c2 or {}).get("correct_and_complete"))
                if (doc, qi) in PARAS:
                    kp, _ = chat(model, "List the key points a student's answer must state to fully answer the QUESTION, based on the ANSWER and PASSAGE. One fact per key point, as few as needed. Reply as JSON with 'key_points'.",
                                 f"QUESTION: {q}\nANSWER: {out['answer']}\nPASSAGE:\n{good}", obj(key_points={"type": "array", "items": STR}), 8192)
                    kps = (kp or {}).get("key_points", [])
                    r["key_points"] = kps; r["grading"] = []
                    for para, want in PARAS[(doc, qi)]:
                        g, _ = chat(model, "For each KEY POINT, label whether the STUDENT ANSWER states it: 'covered', 'missing' or 'contradicted'. Judge meaning, not wording. Reply as JSON with 'labels', one per key point in order.",
                                    f"KEY POINTS:\n" + "\n".join(f"{i+1}. {k}" for i, k in enumerate(kps)) + f"\nPASSAGE:\n{good}\nSTUDENT ANSWER: {para}",
                                    obj(labels={"type": "array", "items": {"type": "string", "enum": ["covered", "missing", "contradicted"]}}), 8192)
                        labels = (g or {}).get("labels", [])
                        accepted = bool(kps) and len(labels) == len(kps) and all(x == "covered" for x in labels)
                        r["grading"].append({"paraphrase": para, "want": want, "labels": labels, "accepted": accepted, "right": accepted == want})
            res["rounds"].append(r); print(json.dumps(r)[:400], flush=True)
    # truncation guard: a prompt far larger than a 2048 context
    L = json.load(open("out_bert_pdfminer.json")); big = "\n".join(l["text"] for l in L)
    res["truncation"] = {}
    for label, extra in (("default", {}), ("shift_false_top", {"shift": False}), ("truncate_false_top", {"truncate": False}), ("both_top", {"shift": False, "truncate": False})):
        out, raw = chat(model, "Reply as JSON.", big + "\n\nWhat is the title of this paper?", obj(title=STR), 2048, extra)
        res["truncation"][label] = {"http": raw.get("http", 200), "error": raw.get("error"), "prompt_tokens": raw.get("prompt_eval_count"), "out": out}
    json.dump(res, open(f"results_{model.replace(':', '_').replace('/', '_')}.json", "w"), indent=1)
    print("TRUNCATION", json.dumps(res["truncation"]), flush=True)

for m in sys.argv[1:]:
    print("=== MODEL", m, flush=True); run(m)
