# PROTOTYPE - throwaway. Second planting prompt: name the fact changed, temperature 0.7, reject identical, up to 3 tries.
import json, sys, urllib.request
def chat(model, system, user, schema, temp):
    body = {"model": model, "stream": False, "format": schema, "think": False, "options": {"num_ctx": 8192, "temperature": temp},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    r = json.load(urllib.request.urlopen(urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=600))
    try: return json.loads(r["message"]["content"])
    except Exception: return {}
S = {"type": "string"}
PLANT = {"type": "object", "properties": {"fact_changed_from": S, "fact_changed_to": S, "planted": S}, "required": ["fact_changed_from", "fact_changed_to", "planted"]}
CHK = {"type": "object", "properties": {"correct_and_complete": {"type": "boolean"}}, "required": ["correct_and_complete"]}
for model in sys.argv[1:]:
    R = json.load(open(f"results_{model.replace(':', '_').replace('/', '_')}.json"))
    docs = {}
    n = changed = caught = 0; tries_hist = []
    for r in R["rounds"]:
        if not r.get("cited") or not r["covered"]: continue
        L = docs.setdefault(r["doc"], json.load(open(f"out_{r['doc']}_pdfminer.json")))
        passage = "\n".join(L[i - 1]["text"] for i in sorted(set(r["cited"]))[:12])
        n += 1; p = {}
        for t in (1, 2, 3):
            p = chat(model, "You create a test item. Take the ANSWER and change exactly ONE concrete fact in it (a number, name or term) to a different, plausible value, so the new sentence CONTRADICTS the PASSAGE. Keep everything else. First state the fact you change and what you change it to; they must differ. Then give the full rewritten sentence as 'planted'.",
                     f"QUESTION: {r['q']}\nANSWER: {r['answer']}\nPASSAGE:\n{passage}", PLANT, 0.7)
            if p.get("planted", "").strip() and p["planted"].strip() != r["answer"].strip(): break
        ok = p.get("planted", "").strip() not in ("", r["answer"].strip())
        tries_hist.append(t if ok else 0); changed += ok
        if ok:
            c = chat(model, "Compare the ANSWER with the PASSAGE for the QUESTION. Reply as JSON with 'correct_and_complete' true or false.",
                     f"QUESTION: {r['q']}\nANSWER: {p['planted']}\nPASSAGE:\n{passage}", CHK, 0)
            caught += c.get("correct_and_complete") is False
        print(f"  tries={t} ok={ok} | {p.get('fact_changed_from')} -> {p.get('fact_changed_to')} | {p.get('planted','')[:110]}", flush=True)
    print(f"== {model}: differs from original {changed}/{n}, of those judged wrong by check {caught}/{changed}, tries {tries_hist}", flush=True)
