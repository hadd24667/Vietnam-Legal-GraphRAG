import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const port = process.env.V2_PORT ?? "8102";
assert.match(port, /^\d+$/);
const url = "http://127.0.0.1:" + port;
const local = process.argv.includes("--local");
const browser = await chromium.launch({channel:"chrome", headless:true});
const page = await browser.newPage({viewport:{width:1440,height:900}});
const errors=[];
page.on("pageerror",e=>errors.push(e.message));
page.on("response",r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname]);});
page.setDefaultTimeout(12000);
const owned=new Set();
await page.route("**/api/conversations/*", route => {
  const req = route.request();
  if (req.method() === "DELETE" && !owned.has(req.url().split("/").pop())) return route.abort();
  return route.continue();
});
const button=name=>page.getByRole("button",{name,exact:true});
async function ask(query) {
  const before=await page.locator(".answer-sheet").count();
  await page.locator("#legal-query").fill(query);
  const reply=page.waitForResponse(r=>r.url()===url+"/api/chat",{timeout:120000});
  await button("Gửi câu hỏi").click();
  const response=await reply;
  assert.equal(response.status(),200);
  const data=await response.json();
  if(!response.request().postDataJSON().conversation_id)owned.add(data.conversation_id);
  await page.locator(".answer-sheet").nth(before).waitFor();
  console.log(data.status,data.provider,data.citations.map(c=>c.id));
  return data;
}
async function checkWidth(){
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
}
try {
  const health=await page.request.get(url+"/api/health");
  assert.equal((await health.json()).version,"2.0.0");
  await page.goto(url);
  await page.locator(".suggestions").waitFor();
  await checkWidth();
  await page.locator(".orb[data-ready=true]").waitFor();
  await page.locator(".index-open").click();
  const lookup=page.locator(".lookup input");
  assert.equal(await page.locator(".index-rows button").count(),410);
  await lookup.fill("trom cap tai san");
  await lookup.press("Enter");
  await page.locator(".dialog-index").waitFor({state:"hidden"});
  assert.equal(await page.locator(".pin-caption span").textContent(),"Điều 173");
  await page.locator(".pin-links button").click();
  assert.equal(await page.locator("#legal-query").inputValue(),"Trích Điều 173");
  await page.locator(".clear-draft").click();
  await button("Về góc nhìn ban đầu").click();
  await page.locator(".atlas-go:visible").click();
  await page.locator(".dialog-atlas .destination").first().click();
  assert.match(await page.locator(".atlas-location").textContent(), /Điều 54, khoản 1/);
  await page.locator(".atlas-reader .button-primary").click();
  assert.equal(await page.locator("#legal-query").inputValue(), "Trích khoản 1 Điều 54");
  if (local) {
    await button("Cài đặt mô hình").click();
    await page.locator("#llm-provider").selectOption("local");
    await page.keyboard.press("Escape");
  }
  const question="Cướp tài sản theo khoản 1 Điều 168 bị phạt tù bao lâu?";
  const first=await ask(question);
  assert.equal(first.provider,local ? "local" : "9router");
  if (!local) assert.equal(first.status,"answer");
  assert.ok(first.citations.some(c=>c.clause_no==="1"&&c.article_no==="168"));
  await page.locator(".citation-marker").first().click();
  const link=page.locator(".source-link:visible");
  await link.waitFor();
  assert.equal(await link.getAttribute("href"),first.citations[0].source_url);
  assert.equal(await page.locator("blockquote:visible").last().textContent(),first.citations[0].text);
  const second=await ask("Còn khoản 2?");
  assert.equal(second.conversation_id,first.conversation_id);
  assert.ok(second.citations.some(c=>c.clause_no==="2"&&c.article_no==="168"));
  await page.reload();
  await page.locator(".history-toggle").click();
  await page.locator(".history-item:visible").first().waitFor();
  const item=page.locator(".history-item").filter({hasText:question});
  if(await item.count()>1)throw Error("Ambiguous history title");
  await item.click();
  await page.locator(".answer-sheet").nth(1).waitFor();
  await page.locator(".answer-sheet").first().locator(".citation-marker").first().click();
  assert.equal(await link.getAttribute("href"),first.citations[0].source_url);
  await page.locator(".new-button:visible").click();
  await button("Cài đặt mô hình").click();
  await page.locator("#llm-provider").selectOption("local");
  await page.getByRole("radio",{name:/Theo dẫn chiếu/}).check();
  await page.keyboard.press("Escape");
  await page.setViewportSize({width:390,height:844});
  const third=await ask("Điều 59 và các khoản được dẫn chiếu");
  assert.equal(third.provider,"local");
  assert.ok(third.citations.some(c=>c.article_no==="54"));
  await page.locator(".source-index button").first().click();
  await page.locator("dialog .atlas-go").click();
  await page.locator(".dialog-atlas .destination").last().click();
  assert.match(await page.locator(".atlas-location").textContent(), /Điều 54, khoản 2/);
  await page.keyboard.press("Escape");
  await page.keyboard.press("Escape");
  await page.locator(".citation-marker").last().click();
  await page.locator("dialog .source-link:visible").waitFor();
  await checkWidth();
  await page.keyboard.press("Escape");
  await page.setViewportSize({width:1440,height:900});
  const current=page.locator('.history-row[data-current="true"]');
  const cid=third.conversation_id;
  await current.hover();
  await current.locator(".delete-item").click();
  const deleted=page.waitForResponse(r=>r.request().method()==="DELETE"&&r.url().endsWith("/"+cid));
  await button("Xóa cuộc trò chuyện").click();
  assert.equal((await deleted).status(),204);
  owned.delete(cid);
  assert.deepEqual(errors,[]);
  console.log("Desktop, reference map, answer, PDF, follow-up, restored history, provider switch, mobile drawer and deletion passed.");
} catch(e) {
  console.log(errors);
  throw e;
} finally {
  for(const id of owned)await page.request.delete(url+"/api/conversations/"+id);
  await browser.close();
}
