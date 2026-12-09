(()=> {
const base="https://dontleadwontfollow.com";
const path=location.pathname==="/index.html"?"/":location.pathname;
const target=base+path;
const slots=new Map([[target,document.querySelector("#webmentions")]]);
for(const article of document.querySelectorAll("article.h-entry[id]")){
 const slot=document.createElement("section");slot.className="wm-section";slot.hidden=true;article.after(slot);
 slots.set(target+"#"+encodeURIComponent(article.id),slot);
}
async function load(url,slot){
 if(!slot)return;
 const endpoint=new URL("https://webmention.io/api/mentions.jf2");endpoint.searchParams.set("target",url);endpoint.searchParams.set("per-page","100");
 const response=await fetch(endpoint,{credentials:"omit"});if(!response.ok)return;
 const data=await response.json();
 const items=(data.children||[]).filter(m=>m["wm-target"]===url);
 if(!items.length)return;
 const heading=document.createElement("h2");heading.textContent="Webmentions";slot.append(heading);
 for(const m of items){
  let source;try{source=new URL(m.url||m["wm-source"]);if(!["http:","https:"].includes(source.protocol))continue;}catch{continue;}
  const item=document.createElement("div");item.className="wm-item";
  const link=document.createElement("a");link.href=source.href;link.rel="nofollow ugc noopener";link.textContent=m.author?.name||source.hostname;
  const kind={"in-reply-to":" replied","like-of":" liked","repost-of":" reposted","bookmark-of":" bookmarked"}[m["wm-property"]]||" mentioned this";
  item.append(link,document.createTextNode(kind));
  const body=m.content?.text||m.name;if(body){const p=document.createElement("p");p.textContent=String(body).slice(0,2000);item.append(p);}
  slot.append(item);
 }
 if(slot.querySelector(".wm-item"))slot.hidden=false;
}
for(const [url,slot] of slots)load(url,slot).catch(()=>{});
})();