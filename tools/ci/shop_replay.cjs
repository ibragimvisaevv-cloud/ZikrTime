/* Full product and moderation journey with real Python domain logic.
 * External network is blocked, storage and Telegram exist only in memory. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const { chromium }=require("playwright");
const { spawn }=require("node:child_process");
const readline=require("node:readline");
const out=path.resolve("ci-out/acceptance");
fs.mkdirSync(out,{recursive:true});
const child=spawn("python3",["-u","shop-bot/store_fixture.py"],{stdio:["pipe","pipe","inherit"]});
const answers=[];
readline.createInterface({input:child.stdout}).on("line",line=>answers.shift()(JSON.parse(line)));
const call=payload=>new Promise(resolve=>{answers.push(resolve);child.stdin.write(JSON.stringify(payload)+"\n")});
const result=async action=>(await call({uid:1,action}))[1];
const errors=[],requests=[],photos={};
let outage=false,resend=false,photoRetry=false;
async function session(browser,uid,width) {
 const page=await browser.newPage({viewport:{width,height:780},reducedMotion:"reduce"});
 page.setDefaultTimeout(7500);
 page.on("pageerror",error=>errors.push(String(error)));
 await page.addInitScript(()=>{window.Telegram={WebApp:{
  initData:"SYNTHETIC",ready(){},expand(){},setHeaderColor(){},onEvent(){},
  BackButton:{show(){},hide(){},onClick(){}},HapticFeedback:{notificationOccurred(){},impactOccurred(){}}
 }}});
 await page.route("**/*",async route=>{
  const u=new URL(route.request().url()), name=u.pathname.slice(1);
  if(u.hostname==="telegram.org")return route.fulfill({contentType:"application/javascript",body:""});
  if(u.hostname==="storage.yandexcloud.net"&&Object.hasOwn(photos,u.href))return route.fulfill({contentType:"image/jpeg",body:photos[u.href]});
  if(u.hostname!=="localhost")return route.abort();
  if(name==="config.js")return route.fulfill({contentType:"application/javascript",body:"window.ZT_API='/api';"});
  if(["index.html","style.css","app.js"].includes(name))return route.fulfill({path:path.resolve("shop-bot/miniapp",name)});
  if(name!=="api")return route.abort();
  const data=route.request().postDataJSON(); assert.equal(data.initData,"SYNTHETIC");
  assert.ok(["me","seller_save","product_save","offer_save","mod_seller","mod_review","photo"].includes(data.action));
  requests.push({uid,action:data.action,request:data.request_id});
  if(data.action==="photo"){
   assert.equal(await page.locator("#save").isDisabled(),true);
   assert.equal(await page.locator("#save").getAttribute("aria-busy"),"true");
   if(!photoRetry) {
    photoRetry=true;
    return route.fulfill({status:503,json:{error:"Не удалось загрузить фото"}});
   }
   await new Promise(resolve=>setTimeout(resolve,750));
   assert.equal(await page.locator("#save").isDisabled(),true);
  }
  if(!outage&&data.action==="product_save"){data.simulate_failure=true;outage=true}
  const [status,json]=await call({...data,uid});
  if(data.action==="photo"&&json.url)photos[json.url]=Buffer.from(data.data.split(",").at(-1),"base64");
  if(data.action==="seller_save"&&!resend&&json.seller){
   resend=true;
   return route.fulfill({status:200,body:"{",contentType:"application/json"})
  }
  return route.fulfill({status,json});
 });
 await page.goto("http://localhost/index.html");
 await page.getByRole("heading",{name:"Личный кабинет"}).waitFor();
 return page;
}
const shot=async(p,id)=>{
 assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 await p.screenshot({path:path.join(out,id+".png"),fullPage:true});
};
(async()=>{
 const browser=await chromium.launch({headless:true});
 try {
  const page=await session(browser,2,320);
  await page.locator('[data-tab="mine"]').click();
  await page.locator("#add").click();
  await page.locator("#save").click();
  await page.locator("#toast").filter({hasText:"Заполните"}).waitFor();
  await page.locator("#name").fill("Тестовая компания");
  await page.locator("#city").fill("Грозный");
  await page.locator("#phone").fill("+70000000000");
  await page.locator("#whatsapp").check();
  const image=await page.screenshot();
  const choose=async(id)=>{
   const chooser=page.waitForEvent("filechooser");
   await page.locator(id).click();
   await (await chooser).setFiles({name:"qa.png",mimeType:"image/png",buffer:image});
  };
  await page.getByRole("button",{name:"Загрузить обложку"}).waitFor();
  await choose("#cover");
  await page.locator("#toast").filter({hasText:"Не удалось загрузить фото"}).waitFor();
  assert.equal(await page.locator("#whatsapp").isChecked(),true);
  assert.equal(await page.locator("#save").isEnabled(),true);
  assert.equal(await page.locator("#name").inputValue(),"Тестовая компания");
  await shot(page,"00-photo-retry");
  await choose("#cover");
  await page.waitForSelector("#cover[style*='background-image']");
  await choose("#logo");
  await page.waitForSelector("#logo[style*='background-image']");
  assert.equal(await page.locator("#whatsapp").isChecked(),true);
  await page.locator("#save").click();
  await page.locator("#toast").filter({hasText:"неполный ответ"}).waitFor();
  assert.equal(await page.locator("#name").inputValue(),"Тестовая компания");
  await shot(page,"01-incomplete");
  await page.locator("#save").click();
  await page.locator("#edit").getByText("На проверке").waitFor();
  assert.equal((await result("fixture_result")).sellers.length,0);
  await page.waitForSelector("#toast.show",{state:"detached"});
  await shot(page,"02-pending");
  const owner=await session(browser,1,360);
  await owner.locator('[data-tab="manage"]').click();
  assert.equal(await owner.locator(".tabs button").evaluateAll(els=>els.every(el=>el.scrollWidth<=el.clientWidth && el.offsetHeight<=50)),true);
  await owner.getByRole("heading",{name:"Новые компании (1)"}).waitFor();
  await owner.getByRole("button",{name:"Одобрить",exact:true}).click();
  await owner.getByText("Новых компаний нет").waitFor();
  await owner.locator('[data-mod="partner"]').click();
  await owner.waitForSelector('[data-mod="partner"][aria-pressed="true"]');
  await owner.waitForSelector("#toast.show",{state:"detached"});
  await shot(owner,"03-approved");
  assert.equal((await result("fixture_result")).sellers.length,1);
  await page.locator("#addProduct").click();
  await page.locator("#title").fill("Тестовый товар");
  await page.locator("#price").fill("900");
  await page.locator("#old_price").fill("1000");
  await page.getByRole("button",{name:"Добавить фото товара"}).waitFor();
  await choose("#addPic");
  await page.getByRole("button",{name:"Убрать фото 1"}).waitFor();
  await page.locator("#save").click();
  await page.locator("#toast").filter({hasText:"Ошибка сервера"}).waitFor();
  await shot(page,"04-outage");
  assert.equal(await page.locator("#title").inputValue(),"Тестовый товар");
  await page.locator("#save").click();
  await page.locator(".product[data-pid]").waitFor();
  await page.locator("#shopOffers").click();
  await page.locator("#newOffer").click();
  await page.locator("#offerTitle").fill("Особое предложение");
  await page.locator("#offerConditions").fill("Только для проверки");
  await page.locator("#offerUntil").fill("2099-12-30");
  await page.locator("#saveOffer").click();
  await page.getByText("Особое предложение",{exact:true}).waitFor();
  await page.waitForSelector("#toast.show",{state:"detached"});
  await shot(page,"05-offers");
  const cat=await result("fixture_result");
  assert.equal(cat.sellers.length,1);assert.equal(cat.sellers[0].offers.length,1);
  assert.equal(cat.sellers[0].partner,true);assert.ok(cat.sellers[0].whatsapp);
  assert.equal(cat.products.length,1);assert.equal(cat.products[0].price,900);assert.equal(cat.products[0].images.length,1);
  assert.equal((await result("fixture_reviews")).pending,2);
  await owner.reload();await owner.locator('[data-tab="manage"]').click();
  await owner.getByText("Review <0>",{exact:true}).waitFor();
  await shot(owner,"06-review");
  await owner.locator('[data-rev="ok"]').first().click();
  await owner.getByRole("heading",{name:"Отзывы на проверке (1)"}).waitFor();
  await owner.locator('[data-rev="no"]').click();
  await owner.locator('[data-rev="no"]').waitFor({state:"detached"});
  const published=await result("fixture_published");
  assert.equal(Object.values(published.reviews)[0].n,1);
  assert.ok(!JSON.stringify(published).includes("device"));
  for (const action of ["seller_save","product_save"]) {
   const ids=requests.filter(r=>r.action===action).map(r=>r.request);
   assert.ok(ids.length>=2&&ids[0]);assert.equal(new Set(ids).size,1)
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(path.join(out,"catalog.json"),JSON.stringify(cat));
  fs.writeFileSync(path.join(out,"reviews.json"),JSON.stringify(published));
  for (const [file,body] of Object.entries(await result("fixture_photos"))) {
   if(!/^img\/[a-zA-Z0-9]+\/[a-zA-Z0-9]+\.jpg$/.test(file))throw Error(file);
   fs.mkdirSync(path.dirname(path.join(out,file)),{recursive:true});
   fs.writeFileSync(path.join(out,file),Buffer.from(body,"base64"));
  }
  fs.writeFileSync(path.join(out,"calls.json"),JSON.stringify(requests));
  console.log("PASS photo_503_retry delayed_750ms seller_retry product_retry photo checkbox free_approval offer review_moderation one_published_catalog");
 } catch(e) {
  for (const [i,c] of browser.contexts().entries()) for(const p of c.pages()){
   console.log("page",i,(await p.locator("body").innerText()).slice(0,800));
   await p.screenshot({path:path.join(out,"failure-"+i+".png"),fullPage:true});
  }
  throw e;
 } finally {
  await browser.close();child.kill();
 }
})().catch(err=>{console.error(err);child.kill();process.exitCode=1;});
