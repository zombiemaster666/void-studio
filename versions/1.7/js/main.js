
    const translations = {
      zh: {
        navHome:"首页",navProjects:"项目",navPlugins:"插件",navLab:"实验室",navAbout:"关于",navContact:"联系作者",
        heroEyebrow:"个人数字实验室 · 始于 2026",heroCopy:"这里是我的数字实验室。收录自主开发的软件、代码插件、自动化工具，以及那些还在不断生长的技术实验。",
        explore:"探索项目",status:"持续创造中",sideTitle:"ZombieMaster",sideCopy:"Build small. Think beyond.",
        statProjects:"项目作品",statPlugins:"插件与工具",statExperiments:"实验记录",statUpdates:"最近更新",
        projectsTitle:"项目",projectsSub:"一些正在构建、持续打磨的数字作品。",
        p1:"个人智能助手界面与本地自动化工作流研究。",p2:"让系统滚动更细腻自然的交互实验。",
        p3:"面向桌面的轻量玻璃质感 UI 概念。",p4:"多模型 API 接入、调用体验与成本观察实验。",
        p5:"日常文件处理与效率增强工具集合。",pluginTitle:"插件与工具",
        pluginCopy:"小而专注的扩展，让现有软件和工作流变得更顺手。",labTitle:"实验室动态",
        activity1:"研究玻璃材质与响应式卡片布局 · 进行中",activity2:"整理模型接口与调用方案 · 计划中",
        activity3:"交互原型与全局滚动测试 · 研究中",
        aboutCopy:"一个持续探索技术与创意交汇点的个人空间。这里展示的不只是完成品，也包括过程、尝试与迭代。",
        contactKicker:"DIRECT CHANNELS / 00",contactTitle:"联系作者",contactSub:"通过你常用的平台找到我。",wechatTitle:"微信",qqTitle:"QQ",telegramTitle:"Telegram",contactPending:"账号信息待补充",contactPendingButton:"等待账号信息",copyWechat:"复制微信号",copiedWechat:"已复制",openQzone:"打开 QQ 空间 ↗",openTelegram:"打开 Telegram ↗",
        filterAll:"全部",filterApps:"应用",filterPlugins:"插件",filterExperiments:"实验",motionTitle:"面板跟随幅度",motionLow:"微弱",motionHigh:"灵动"
      },
      en: {
        navHome:"Home",navProjects:"Projects",navPlugins:"Plugins",navLab:"Lab",navAbout:"About",navContact:"Contact",
        heroEyebrow:"PERSONAL DIGITAL LAB · EST. 2026",heroCopy:"A space for independent software, code plugins, automation tools, and technical experiments that are always evolving.",
        explore:"Explore projects",status:"Always creating",sideTitle:"ZombieMaster",sideCopy:"Build small. Think beyond.",
        statProjects:"Projects",statPlugins:"Plugins & Tools",statExperiments:"Experiments",statUpdates:"Latest update",
        projectsTitle:"Projects",projectsSub:"A collection of things being built and refined.",
        p1:"A personal AI companion interface and local automation workflow study.",p2:"An interaction experiment for smoother system-wide scrolling.",
        p3:"A lightweight glass-inspired desktop UI concept.",p4:"Experiments with multi-model APIs, usage experience and cost tracking.",
        p5:"A collection of everyday file utilities and productivity tools.",pluginTitle:"Plugins & tools",
        pluginCopy:"Small, focused extensions that make existing software and workflows better.",labTitle:"Lab activity",
        activity1:"Exploring glass materials and responsive card layouts · In progress",activity2:"Mapping model APIs and integration options · Planned",
        activity3:"Interaction prototype and global scroll tests · Researching",
        aboutCopy:"A personal space exploring the intersection of technology and creativity. Not only finished products, but also the process, experiments and iterations.",
        contactKicker:"DIRECT CHANNELS / 00",contactTitle:"Contact the author",contactSub:"Find me on your preferred platform.",wechatTitle:"WeChat",qqTitle:"QQ",telegramTitle:"Telegram",contactPending:"Account details pending",contactPendingButton:"Waiting for account details",copyWechat:"Copy WeChat ID",copiedWechat:"Copied",openQzone:"Open QQ Zone ↗",openTelegram:"Open Telegram ↗",
        filterAll:"All",filterApps:"Apps",filterPlugins:"Plugins",filterExperiments:"Experiments",motionTitle:"Panel follow strength",motionLow:"Subtle",motionHigh:"Expressive"
      }
    };
    const storage = {
      get(key) { try { return localStorage.getItem(key); } catch (_) { return null; } },
      set(key, value) { try { localStorage.setItem(key, value); } catch (_) {} }
    };
    let lang = "zh";
    const langBtn = document.getElementById("langToggle");
    const themeBtn = document.getElementById("themeToggle");
    function setLang(next) {
      lang = next; document.documentElement.lang = next === "zh" ? "zh-CN" : "en";
      document.querySelectorAll("[data-i18n]").forEach(el => {
        const key = el.dataset.i18n; if (translations[next][key]) el.textContent = translations[next][key];
      });
      langBtn.textContent = next === "zh" ? "中" : "EN";
      document.getElementById("searchInput").placeholder = next === "zh" ? "搜索项目 / Search projects" : "Search projects";
    }
    langBtn.addEventListener("click", () => setLang(lang === "zh" ? "en" : "zh"));
    const savedTheme = storage.get("void-theme");
    document.documentElement.dataset.theme = savedTheme === "dark" ? "dark" : "light";
    const glassBtn = document.getElementById("glassToggle");
    document.documentElement.dataset.glass = storage.get("void-glass") === "clear" ? "clear" : "frosted";
    function updateGlassIcon(){ glassBtn.textContent = document.documentElement.dataset.glass === "clear" ? "◌" : "◍"; glassBtn.title = document.documentElement.dataset.glass === "clear" ? "切换到磨砂玻璃" : "切换到极透玻璃"; }
    updateGlassIcon();
    glassBtn.addEventListener("click", () => {
      const next = document.documentElement.dataset.glass === "clear" ? "frosted" : "clear";
      document.documentElement.dataset.glass = next; storage.set("void-glass", next); updateGlassIcon();
    });
    function updateThemeIcon(){ themeBtn.textContent = document.documentElement.dataset.theme === "dark" ? "☼" : "☾"; }
    updateThemeIcon();
    themeBtn.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = next; storage.set("void-theme", next); updateThemeIcon();
    });
    setLang(lang);
    const motionRange=document.getElementById("motionRange"),motionValue=document.getElementById("motionValue");
    const savedMotion=Number(storage.get("void-motion-strength"));if(Number.isFinite(savedMotion)&&savedMotion>=0&&savedMotion<=10)motionRange.value=String(savedMotion);
    function syncMotion(){motionValue.value=`${motionRange.value} / 10`;motionValue.textContent=motionValue.value;}
    syncMotion();motionRange.addEventListener("input",()=>{syncMotion();storage.set("void-motion-strength",motionRange.value);});
    document.getElementById("copyWechat").addEventListener("click",async()=>{const label=document.getElementById("copyWechatLabel");try{await navigator.clipboard.writeText("zombie-master");}catch(_){const field=document.createElement("textarea");field.value="zombie-master";field.style.position="fixed";field.style.opacity="0";document.body.appendChild(field);field.select();document.execCommand("copy");field.remove();}label.textContent=translations[lang].copiedWechat;setTimeout(()=>label.textContent=translations[lang].copyWechat,1300);});
    const filterButtons = [...document.querySelectorAll(".filter")];
    let currentFilter = "all";
    const searchInput = document.getElementById("searchInput");
    const cards = [...document.querySelectorAll(".project")];
    const projectGrid = document.getElementById("projectGrid");
    function filterCards(rearrange=false) {
      const q = searchInput.value.trim().toLowerCase(); let count = 0, visible=[];
      const previousPositions=new Map(cards.filter(card=>!card.hidden).map(card=>[card,card.getBoundingClientRect()]));
      cards.forEach(card => {
        const matchType = currentFilter === "all" || card.dataset.type === currentFilter;
        const matchText = !q || (card.dataset.search + " " + card.innerText).toLowerCase().includes(q);
        card.hidden = !(matchType && matchText); card.classList.remove("layout-enter");
        card.style.gridColumn="";card.style.gridRow="";card.classList.remove("featured","wide");
        if(!card.hidden){count++;visible.push(card);}
      });
      projectGrid.dataset.layout=currentFilter;
      if(rearrange&&currentFilter==="all"){for(let i=visible.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[visible[i],visible[j]]=[visible[j],visible[i]];}visible.forEach(card=>projectGrid.appendChild(card));}
      if(rearrange){
        const mobile=matchMedia("(max-width:680px)").matches;
        visible.forEach((card,i)=>{
          if(mobile){if(currentFilter==="all"&&i===0)card.classList.add("featured");}
          else if(currentFilter==="all"){const spans=[8,4,6,6,7,5];card.style.gridColumn=`span ${spans[i%spans.length]}`;if(i===0){card.classList.add("featured");card.style.gridRow="span 2";}else if(i%3===0)card.classList.add("wide");}
          else if(currentFilter==="app"){card.style.gridColumn="span 6";}
          else if(currentFilter==="plugin"){card.style.gridColumn=i===0?"span 5":"span 7";}
          else if(currentFilter==="experiment"){card.style.gridColumn="span 8";card.classList.add("wide");}
        });
        if(!matchMedia("(prefers-reduced-motion: reduce)").matches){requestAnimationFrame(()=>visible.forEach((card,i)=>{card.getAnimations().forEach(a=>{if(a.id==="project-reflow")a.cancel();});const old=previousPositions.get(card),now=card.getBoundingClientRect();const dx=old?old.left-now.left:0,dy=old?old.top-now.top:18;const animation=card.animate([{transform:`translate(${dx}px,${dy+13}px) scale(.94)`,opacity:.35},{transform:`translate(${dx*.18}px,-5px) scale(1.025)`,opacity:1,offset:.72},{transform:"translate(0,0) scale(1)",opacity:1}],{duration:620,delay:i*45,easing:"cubic-bezier(.2,.9,.28,1.28)",fill:"none"});animation.id="project-reflow";}));}
      }
      document.getElementById("emptyState").style.display = count ? "none" : "block";
    }
    filterButtons.forEach(btn => btn.addEventListener("click", () => {
      currentFilter = btn.dataset.filter; filterButtons.forEach(b => b.classList.toggle("active", b === btn)); filterCards(true);
    }));
    searchInput.addEventListener("input", filterCards);
    filterCards(true);
    const navLinks=[...document.querySelectorAll("header nav a")];
    function setActiveNav(id){document.querySelectorAll("header nav a,.mobile-dock a").forEach(link=>link.classList.toggle("active",link.getAttribute("href")===`#${id}`));}
    navLinks.forEach(link=>link.addEventListener("click",()=>setActiveNav(link.hash.slice(1))));
    if("IntersectionObserver" in window){const navObserver=new IntersectionObserver(entries=>{const current=entries.filter(entry=>entry.isIntersecting).sort((a,b)=>b.intersectionRatio-a.intersectionRatio)[0];if(current)setActiveNav(current.target.id);},{rootMargin:"-24% 0px -62% 0px",threshold:[0,.12,.3,.55]});navLinks.forEach(link=>{const section=document.querySelector(link.getAttribute("href"));if(section)navObserver.observe(section);});}
    document.querySelectorAll(".glass,header nav a,.filters .filter").forEach(panel => {
      panel.addEventListener("pointermove", e => {
        if (e.pointerType === "touch") return;
        const r = panel.getBoundingClientRect(), x = e.clientX-r.left, y = e.clientY-r.top;
        panel.style.setProperty("--px", `${x}px`); panel.style.setProperty("--py", `${y}px`);
        const maxShift=Number(motionRange.value)*.8;
        panel.style.translate = `${((x/r.width)-.5)*2*maxShift}px ${((y/r.height)-.5)*2*maxShift}px`;
      }, {passive:true});
      panel.addEventListener("pointerleave", () => {panel.style.transform="";panel.style.translate="0 0";panel.style.setProperty("--px","50%");panel.style.setProperty("--py","50%");});
    });
    const backdropWall = document.getElementById("backdropWall"), backdropToggle = document.getElementById("backdropToggle"), backdropMenu = document.getElementById("backdropMenu"), videoFile = document.getElementById("videoFile"), backdropVideo = document.getElementById("backdropVideo"), backdropImage = document.getElementById("backdropImage"), backdropSound = document.getElementById("backdropSound");
    const defaultBackdropUrl = "assets/images/backgrounds/default-artwork.webp";
    let importedMediaUrl = "";
    function wallpaperDb(){return new Promise((resolve,reject)=>{const req=indexedDB.open("void-studio-background",1);req.onupgradeneeded=()=>req.result.createObjectStore("media");req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
    async function saveWallpaperBlob(blob){try{const db=await wallpaperDb();await new Promise((resolve,reject)=>{const tx=db.transaction("media","readwrite");tx.objectStore("media").put(blob,"current");tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();}catch(_){}}
    async function readWallpaperBlob(){try{const db=await wallpaperDb();const blob=await new Promise((resolve,reject)=>{const req=db.transaction("media").objectStore("media").get("current");req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});db.close();return blob;}catch(_){return null;}}
    async function removeWallpaperBlob(){try{const db=await wallpaperDb();await new Promise((resolve,reject)=>{const tx=db.transaction("media","readwrite");tx.objectStore("media").delete("current");tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();}catch(_){}}
    function clearImportedMedia(){if(importedMediaUrl)URL.revokeObjectURL(importedMediaUrl);importedMediaUrl="";backdropImage.src=defaultBackdropUrl;backdropVideo.pause();backdropVideo.removeAttribute("src");backdropVideo.load();backdropVideo.muted=true;backdropSound.hidden=true;document.getElementById("backdropSoundLabel").textContent="开启壁纸声音";backdropSound.lastElementChild.textContent="SOUND OFF";}
    function displayImportedMedia(file){clearImportedMedia();importedMediaUrl=URL.createObjectURL(file);for(const media of [backdropImage,backdropVideo]){media.style.width="100vw";media.style.height="100vh";media.style.objectFit="cover";media.style.objectPosition="50% 50%";}if(file.type.startsWith("video/")){backdropVideo.src=importedMediaUrl;backdropVideo.play().catch(()=>{});backdropWall.dataset.backdrop="video";backdropSound.hidden=false;}else{backdropImage.src=importedMediaUrl;backdropWall.dataset.backdrop="image";}}
    const savedBackdrop = storage.get("void-backdrop"); if (savedBackdrop === "ice" || savedBackdrop === "aurora" || savedBackdrop === "artwork") backdropWall.dataset.backdrop = savedBackdrop;
    backdropToggle.addEventListener("click", () => {const open=backdropMenu.hidden;backdropMenu.hidden=!open;backdropToggle.setAttribute("aria-expanded",String(open));});
    document.querySelectorAll("[data-backdrop-choice]").forEach(button=>button.addEventListener("click",()=>{clearImportedMedia();removeWallpaperBlob();backdropWall.dataset.backdrop=button.dataset.backdropChoice;storage.set("void-backdrop",button.dataset.backdropChoice);backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");}));
    document.getElementById("chooseVideo").addEventListener("click",()=>videoFile.click());
    videoFile.addEventListener("change",()=>{const file=videoFile.files?.[0];if(!file)return;displayImportedMedia(file);saveWallpaperBlob(file);storage.set("void-backdrop","media");backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");videoFile.value="";});
    backdropSound.addEventListener("click",()=>{backdropVideo.muted=!backdropVideo.muted;document.getElementById("backdropSoundLabel").textContent=backdropVideo.muted?"开启壁纸声音":"关闭壁纸声音";backdropSound.lastElementChild.textContent=backdropVideo.muted?"SOUND OFF":"SOUND ON";if(!backdropVideo.paused)backdropVideo.play().catch(()=>{});});
    addEventListener("pagehide",clearImportedMedia,{once:true});
    document.addEventListener("pointerdown",e=>{if(!e.target.closest(".backdrop-picker")){backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");}});
    if(storage.get("void-backdrop")==="media")readWallpaperBlob().then(blob=>{if(blob)displayImportedMedia(blob);});
    document.getElementById("menuToggle").addEventListener("click", () => {
      document.querySelector("nav").style.display = document.querySelector("nav").style.display === "flex" ? "none" : "flex";
      document.querySelector("nav").style.position = "absolute"; document.querySelector("nav").style.top = "68px";
      document.querySelector("nav").style.right = "0"; document.querySelector("nav").style.padding = "10px";
      document.querySelector("nav").style.flexDirection = "column"; document.querySelector("nav").style.background = "var(--nav)";
      document.querySelector("nav").style.border = "1px solid var(--line)"; document.querySelector("nav").style.borderRadius = "18px";
    });
    document.querySelectorAll('a[href^="#"]').forEach(a => a.addEventListener("click", () => {
      document.querySelectorAll(".mobile-dock a").forEach(x => x.classList.toggle("active", x.getAttribute("href") === a.getAttribute("href")));
    }));
  
