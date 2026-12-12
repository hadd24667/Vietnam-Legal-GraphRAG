// Check the actual TypeScript API client with the network replaced by local input.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { api } from "../../frontend/src/services/api.ts";

const responses = JSON.parse(readFileSync(0, "utf8"));
let count = 0;
let markers = 0;
for (const data of responses) {
  globalThis.fetch = async (url, init) => {
    assert.ok(url.endsWith("/chat"));
    assert.equal(init.method, "POST");
    assert.equal(JSON.parse(init.body).query, data.query);
    return Response.json(data);
  };
  const mapped = await api.chat({ query: data.query, conversation_id: null });
  assert.equal(mapped.conversationId, null);
  assert.equal(mapped.answer, data.success ? data.answer.trim() : null);
  assert.equal(mapped.citations.length, data.citations.length);
  const ids = new Set();
  for (const [index, actual] of mapped.citations.entries()) {
    const wanted = data.citations[index];
    assert.equal("[" + actual.id + "]", wanted.citation_id);
    assert.ok(!ids.has(actual.id) && mapped.answer.includes(wanted.citation_id));
    assert.equal(actual.article, wanted.article_no);
    assert.equal(actual.clause, wanted.clause_no ?? undefined);
    assert.equal(actual.point, wanted.point_no ?? undefined);
    assert.equal(actual.sourceLabel, data.edition);
    assert.equal(actual.passage, wanted.text.trim());
    assert.equal(actual.sourceUrl, wanted.source_url ?? undefined);
    ids.add(actual.id);
    count++;
  }
  for (const match of (mapped.answer ?? "").matchAll(/\[(\d+)\]/g)) {
    assert.ok(ids.has(match[1]));
    markers++;
  }
}
process.stdout.write(JSON.stringify({ responses: responses.length, citations: count, markers }));
