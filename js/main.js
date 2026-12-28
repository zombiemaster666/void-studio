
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
        filterAll:"全部",filterApps:"应用",filterPlugins:"插件",filterExperiments:"实验",motionTitle:"面板跟随幅度",motionLow:"微弱",motionHigh:"灵动",
        projectExpand:"展开详情",projectClose:"收起详情",projectDetails:"项目介绍",projectLongDetails:"详细功能",projectFeatures:"主要功能",projectUpdates:"最近更新",projectDownload:"下载文件",projectNoDownload:"暂无下载",projectSourceDownload:"下载源码",projectWebsite:"项目主页",projectRepository:"代码仓库",musicUnconfigured:"背景音乐尚未设置",musicPlay:"播放背景音乐",musicPause:"暂停背景音乐"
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
        filterAll:"All",filterApps:"Apps",filterPlugins:"Plugins",filterExperiments:"Experiments",motionTitle:"Panel follow strength",motionLow:"Subtle",motionHigh:"Expressive",
        projectExpand:"DETAILS",projectClose:"CLOSE DETAILS",projectDetails:"About this project",projectLongDetails:"Detailed overview",projectFeatures:"Key features",projectUpdates:"Latest updates",projectDownload:"Download",projectNoDownload:"Not available",projectSourceDownload:"Download source",projectWebsite:"Project website",projectRepository:"Source repository",musicUnconfigured:"Background music is not configured",musicPlay:"Play background music",musicPause:"Pause background music"
      }
    };
    const storage = {
      get(key) { try { return localStorage.getItem(key); } catch (_) { return null; } },
      set(key, value) { try { localStorage.setItem(key, value); } catch (_) {} }
    };
    const savedLanguage = storage.get("void-language");
    let lang = savedLanguage === "en" ? "en" : "zh";
    let siteContent = null;
    const langBtn = document.getElementById("langToggle");
    const themeBtn = document.getElementById("themeToggle");
    function setLang(next, persist=true) {
      lang = next; if(persist)storage.set("void-language", next); document.documentElement.lang = next === "zh" ? "zh-CN" : "en";
      document.querySelectorAll("[data-i18n]").forEach(el => {
        const key = el.dataset.i18n; if (translations[next][key]) el.textContent = translations[next][key];
      });
      langBtn.textContent = next === "zh" ? "中" : "EN";
      document.getElementById("searchInput").placeholder = next === "zh" ? "搜索项目 / Search projects" : "Search projects";
      syncMusicButton();
      if (siteContent) renderSiteContent();
    }
    langBtn.addEventListener("click", () => setLang(lang === "zh" ? "en" : "zh"));
    const savedTheme = storage.get("void-theme");
    document.documentElement.dataset.theme = savedTheme === "dark" ? "dark" : "light";
    const glassBtn = document.getElementById("glassToggle");
    const savedGlass = storage.get("void-glass");
    document.documentElement.dataset.glass = savedGlass === "clear" ? "clear" : "frosted";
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
      if (typeof applyModalFrameTheme === "function") applyModalFrameTheme();
    });
    setLang(lang);
    const motionRange=document.getElementById("motionRange"),motionValue=document.getElementById("motionValue");
    const savedMotionValue=storage.get("void-motion-strength"),savedMotion=Number(savedMotionValue);if(savedMotionValue!==null&&Number.isFinite(savedMotion)&&savedMotion>=0&&savedMotion<=10)motionRange.value=String(savedMotion);
    function syncMotion(){motionValue.value=`${motionRange.value} / 10`;motionValue.textContent=motionValue.value;}
    syncMotion();motionRange.addEventListener("input",()=>{syncMotion();storage.set("void-motion-strength",motionRange.value);});
    document.addEventListener("click",async event=>{const button=event.target.closest("[data-copy-contact]");if(!button)return;const handle=button.dataset.copyContact;const label=button.querySelector("span");try{await navigator.clipboard.writeText(handle);}catch(_){const field=document.createElement("textarea");field.value=handle;field.style.position="fixed";field.style.opacity="0";document.body.appendChild(field);field.select();document.execCommand("copy");field.remove();}label.textContent=translations[lang].copiedWechat;setTimeout(()=>label.textContent=translations[lang].copyWechat,1300);});
    const filterButtons = [...document.querySelectorAll(".filters .filter[data-filter]")];
    let currentFilter = "all";
    const searchInput = document.getElementById("searchInput");
    let cards = [...document.querySelectorAll(".project")];
    const projectGrid = document.getElementById("projectGrid");
    let visualModeActive=false,previousProjectView=null;
    function filterCards(rearrange=false,animate=true) {
      cards.forEach(card=>{card.classList.remove("expanded");card.setAttribute("aria-expanded","false");const details=card.querySelector(".project-details");if(details)details.hidden=true;});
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
      const coverPriority=siteContent?.defaults?.projectCoverPriorityLayout!==false;
      if(coverPriority){
        visible.forEach(card=>{if(card.dataset.hasCover==="true")card.classList.add("wide");});
      }else if(rearrange){
        visible.forEach((card,i)=>{
          if(currentFilter==="all"){if(i===0){card.classList.add("featured");card.classList.add("wide");}else if(i%3===0)card.classList.add("wide");}
          else if(currentFilter==="plugin"&&i%2===0)card.classList.add("wide");
          else if(currentFilter==="experiment"&&i===0)card.classList.add("wide");
        });
      }
      const defaults=siteContent?.defaults||{};
      visible.forEach(card=>{
        const large=card.classList.contains("featured")||card.classList.contains("wide")||card.dataset.featured==="true"||card.dataset.hasCover==="true";
        card.dataset.size=large?"large":"small";
        const shouldOpen=large?defaults.projectLargeDefaultExpanded!==false:defaults.projectSmallDefaultExpanded===true;
        if(shouldOpen){card.classList.add("expanded");card.setAttribute("aria-expanded","true");const details=card.querySelector(".project-details");if(details)details.hidden=false;}
      });
      if(rearrange&&animate&&!matchMedia("(prefers-reduced-motion: reduce)").matches){requestAnimationFrame(()=>visible.forEach((card,i)=>{card.getAnimations().forEach(a=>{if(a.id==="project-reflow")a.cancel();});const old=previousPositions.get(card),now=card.getBoundingClientRect();const dx=old?old.left-now.left:0,dy=old?old.top-now.top:18;const animation=card.animate([{transform:`translate(${dx}px,${dy+13}px) scale(.94)`,opacity:.35},{transform:`translate(${dx*.18}px,-5px) scale(1.025)`,opacity:1,offset:.72},{transform:"translate(0,0) scale(1)",opacity:1}],{duration:620,delay:i*45,easing:"cubic-bezier(.2,.9,.28,1.28)",fill:"none"});animation.id="project-reflow";}));}
      document.getElementById("emptyState").style.display = count ? "none" : "block";
    }
    filterButtons.forEach(btn => btn.addEventListener("click", () => {
      if(visualModeActive)return;
      currentFilter = btn.dataset.filter; filterButtons.forEach(b => b.classList.toggle("active", b === btn)); filterCards(true);
    }));
    searchInput.addEventListener("input",()=>{if(!visualModeActive)filterCards();});
    function setVisualMode(enabled){
      visualModeActive=enabled;filterButtons.forEach(button=>button.disabled=enabled);searchInput.disabled=enabled;
      if(enabled){
        previousProjectView={filter:currentFilter,search:searchInput.value};currentFilter="all";searchInput.value="";filterButtons.forEach(button=>button.classList.toggle("active",button.dataset.filter==="all"));
        projectGrid.dataset.visualMode="levels";projectGrid.dataset.layout="all";
        projectGrid.querySelectorAll(".visual-mode-empty").forEach(tile=>tile.remove());
        cards.forEach(card=>projectGrid.appendChild(card));
        cards.forEach(card=>{card.hidden=false;card.classList.remove("expanded","wide","featured");card.dataset.visualLevel="1";card.setAttribute("aria-expanded","false");const details=card.querySelector(".project-details");if(details)details.hidden=true;});
        for(let i=cards.length;i<15;i++){const tile=document.createElement("div");tile.className="visual-mode-empty";tile.setAttribute("aria-hidden","true");tile.innerHTML=`<span>VOID / SLOT</span><b>${String(i+1).padStart(2,"0")}</b>`;projectGrid.appendChild(tile);}
        document.getElementById("emptyState").style.display="none";
      }else{
        delete projectGrid.dataset.visualMode;projectGrid.querySelectorAll(".visual-mode-empty").forEach(tile=>tile.remove());
        currentFilter=previousProjectView?.filter||"all";searchInput.value=previousProjectView?.search||"";filterButtons.forEach(button=>{button.disabled=false;button.classList.toggle("active",button.dataset.filter===currentFilter);});searchInput.disabled=false;previousProjectView=null;filterCards(true);
      }
    }
    function animateProjectReflow(previous,opened){
      if(matchMedia("(prefers-reduced-motion: reduce)").matches)return;
      requestAnimationFrame(()=>cards.filter(card=>!card.hidden).forEach((card,index)=>{
        const before=previous.get(card),after=card.getBoundingClientRect();if(!before)return;
        const dx=before.left-after.left,dy=before.top-after.top;
        if(Math.abs(dx)+Math.abs(dy)<2&&card!==opened)return;
        const anim=card.animate([
          {transform:`translate3d(${dx}px,${dy}px,0) scale(.975)`},
          {transform:`translate3d(${dx*.12}px,${dy*.12-5}px,0) scale(${card===opened?1.018:1.012})`,offset:.7},
          {transform:"translate3d(0,0,0) scale(1)"}
        ],{duration:680,delay:card===opened?0:Math.min(index*22,180),easing:"cubic-bezier(.18,.9,.28,1.24)",fill:"none"});
        anim.id="project-expand-reflow";
      }));
    }
    function expandVisualModeCard(card){
      const previous=new Map(cards.filter(item=>!item.hidden).map(item=>[item,item.getBoundingClientRect()]));
      cards.filter(item=>item!==card&&["2","3"].includes(item.dataset.visualLevel)).forEach(item=>{item.dataset.visualLevel="1";item.classList.remove("expanded");item.setAttribute("aria-expanded","false");const details=item.querySelector(".project-details");if(details)details.hidden=true;});
      card.dataset.visualLevel="2";card.classList.add("expanded");card.setAttribute("aria-expanded","true");const details=card.querySelector(".project-details");if(details)details.hidden=false;
      animateProjectReflow(previous,card);
    }
    function canExpandProject(card){const defaults=siteContent?.defaults||{};return card.dataset.size==="large"?defaults.projectLargeExpandEnabled===true:defaults.projectSmallExpandEnabled===true;}
    function toggleProjectCard(card){
      if(!canExpandProject(card))return;
      const previous=new Map(cards.filter(item=>!item.hidden).map(item=>[item,item.getBoundingClientRect()]));
      const opening=!card.classList.contains("expanded");
      if(opening)cards.forEach(item=>{if(item===card||item.dataset.size!==card.dataset.size)return;item.classList.remove("expanded");item.setAttribute("aria-expanded","false");const details=item.querySelector(".project-details");if(details)details.hidden=true;});
      else{card.classList.remove("expanded");card.setAttribute("aria-expanded","false");const details=card.querySelector(".project-details");if(details)details.hidden=true;}
      if(opening){const details=card.querySelector(".project-details");card.classList.add("expanded");card.setAttribute("aria-expanded","true");if(details)details.hidden=false;}
      animateProjectReflow(previous,opening?card:null);
    }
    projectGrid.addEventListener("click",event=>{
      const card=event.target.closest(".project");if(!card||event.target.closest("a,button"))return;
      if(visualModeActive){if(card.dataset.visualLevel==="1")expandVisualModeCard(card);else openProjectModal(card);return;}
      if(canExpandProject(card)){toggleProjectCard(card);return;}
      openProjectModal(card);
    });
    projectGrid.addEventListener("keydown",event=>{const card=event.target.closest(".project");if(!card||event.target!==card||!["Enter"," "].includes(event.key))return;event.preventDefault();if(visualModeActive){if(card.dataset.visualLevel==="1")expandVisualModeCard(card);else openProjectModal(card);}else if(canExpandProject(card))toggleProjectCard(card);else openProjectModal(card);});
    const projectModal=document.getElementById("projectModal");
    const modalFrame=document.getElementById("projectModalFrame");
    const modalEmbedFallback=document.getElementById("projectModalEmbedFallback");
    let modalFrameObserver=null;
    function applyModalFrameTheme(doc){
      if(!doc){try{doc=modalFrame.contentDocument;}catch(_){return;}}
      if(!doc||!doc.documentElement)return;
      try{
        const dark=document.documentElement.dataset.theme==="dark";
        const vars=dark
          ?"--text:#f3f4f6;--muted:#cbd5e1;--subtle:#94a3b8;--faint:#64748b;--border:rgba(255,255,255,.18);--grid:rgba(255,255,255,.18);--accent:#60a5fa;--surface:rgba(255,255,255,.07);--chart-1:#60a5fa;--chart-2:#a78bfa;--chart-3:#22d3ee;--chart-4:#34d399;--chart-5:#fbbf24;--chart-6:#f87171;--chart-7:#f472b6;--chart-8:#a3e635;"
          :"--text:#111827;--muted:#374151;--subtle:#4b5563;--faint:#6b7280;--border:rgba(255,255,255,.55);--grid:rgba(255,255,255,.55);--accent:#2563eb;--surface:rgba(255,255,255,.26);--chart-1:#2563eb;--chart-2:#7c3aed;--chart-3:#0891b2;--chart-4:#059669;--chart-5:#d97706;--chart-6:#dc2626;--chart-7:#db2777;--chart-8:#65a30d;";
        let style=doc.getElementById("void-studio-embed-theme");
        if(!style){style=doc.createElement("style");style.id="void-studio-embed-theme";doc.head.appendChild(style);}
        style.textContent=":root{"+vars+"}html,body{background:transparent!important;scrollbar-width:none!important;}.diagram{background:transparent!important;}html::-webkit-scrollbar,body::-webkit-scrollbar{display:none!important;width:0!important;height:0!important;}";
      }catch(_){}
    }
    modalFrame.addEventListener("load",()=>{
      if(modalFrameObserver){modalFrameObserver.disconnect();modalFrameObserver=null;}
      let doc;try{doc=modalFrame.contentDocument;}catch(_){return;}
      if(!doc||!doc.documentElement)return;
      applyModalFrameTheme(doc);
      if(!doc.__voidPointerBound){
        doc.__voidPointerBound=true;
        doc.addEventListener("pointermove",event=>{
          if(event.pointerType==="touch")return;
          const panel=projectModal.querySelector(".project-modal");if(!panel)return;
          const frameRect=modalFrame.getBoundingClientRect();
          applyPointerShift(panel,frameRect.left+event.clientX,frameRect.top+event.clientY);
        },{passive:true});
        doc.addEventListener("pointerleave",()=>{
          const panel=projectModal.querySelector(".project-modal");if(panel)resetPanel(panel);
        },{passive:true});
      }
      const fit=()=>{const body=doc.body;const height=Math.max(320,body?body.scrollHeight:doc.documentElement.scrollHeight);modalFrame.style.height=height+"px";};
      fit();
      if(window.ResizeObserver&&doc.body){modalFrameObserver=new ResizeObserver(fit);modalFrameObserver.observe(doc.body);}
      setTimeout(fit,120);
    });
    let modalProjectCard=null;
    function openProjectModal(card){
      const project=(siteContent.projects||[]).find(item=>item.id===card.dataset.id);if(!project)return;
      modalProjectCard=card;if(visualModeActive)card.dataset.visualLevel="3";
      const name=localized(project.name),features=localized(project.features).split(/\r?\n/).map(item=>item.trim()).filter(Boolean),updates=localized(project.updates).split(/\r?\n/).map(item=>item.trim()).filter(Boolean);
      const listMarkup=(items,empty)=>items.length?`<ul>${items.map(item=>`<li>${escapeHtml(item)}</li>`).join("")}</ul>`:`<p>${escapeHtml(empty)}</p>`;
      document.getElementById("projectModalTitle").textContent=name;
      document.getElementById("projectModalFeatures").innerHTML=listMarkup(features,lang==="zh"?"暂未填写功能说明":"No feature notes yet");
      document.getElementById("projectModalUpdates").innerHTML=listMarkup(updates,lang==="zh"?"暂未填写更新记录":"No update notes yet");
      document.getElementById("projectModalStatus").textContent=localized(project.status);
      document.getElementById("projectModalTags").innerHTML=(project.tags||[]).map(tag=>`<span class="tag">${escapeHtml(tag)}</span>`).join("");
      const link=document.getElementById("projectModalLink"),href=safeHref(project.href);link.href=href;link.textContent=project.linkLabel|| (lang==="zh"?"打开项目 ↗":"OPEN PROJECT ↗");link.hidden=href==="#";
      const downloadLink=document.getElementById("projectModalDownload"),download=safeDownload(project.downloadUrl);downloadLink.classList.toggle("is-unavailable",!download);downloadLink.setAttribute("aria-disabled",String(!download));downloadLink.href=download||"#";downloadLink.removeAttribute("target");downloadLink.removeAttribute("rel");downloadLink.removeAttribute("download");if(download.startsWith("assets/"))downloadLink.setAttribute("download","");else if(download){downloadLink.target="_blank";downloadLink.rel="noreferrer";}
      const architecture=safeAsset(project.architectureHtml);
      if(architecture&&/\.html?$/i.test(architecture)){
        modalEmbedFallback.hidden=true;modalEmbedFallback.innerHTML="";
        modalFrame.hidden=false;
        if(modalFrame.getAttribute("src")!==architecture){modalFrame.style.height="";modalFrame.setAttribute("src",architecture);}
      }else{
        modalFrame.hidden=true;modalFrame.removeAttribute("src");modalFrame.style.height="";
        modalEmbedFallback.hidden=false;
        modalEmbedFallback.innerHTML=`<div class="project-modal-embed-empty">${escapeHtml(lang==="zh"?"暂无架构图":"No architecture diagram yet")}</div>`;
      }
      projectModal.hidden=false;document.body.classList.add("modal-open");requestAnimationFrame(()=>projectModal.classList.add("is-open"));document.getElementById("projectModalClose").focus();
    }
    function closeProjectModal(){if(projectModal.hidden)return;projectModal.classList.remove("is-open");document.body.classList.remove("modal-open");if(visualModeActive&&modalProjectCard){modalProjectCard.dataset.visualLevel="2";modalProjectCard.classList.add("expanded");modalProjectCard.setAttribute("aria-expanded","true");}modalProjectCard=null;setTimeout(()=>{projectModal.hidden=true;},260);}
    document.getElementById("projectModalClose").addEventListener("click",closeProjectModal);
    document.getElementById("projectModalDownload").addEventListener("click",event=>{if(event.currentTarget.getAttribute("aria-disabled")==="true")event.preventDefault();});
    projectModal.addEventListener("click",event=>{if(event.target===projectModal)closeProjectModal();});
    document.addEventListener("keydown",event=>{if(event.key==="Escape"){closeProjectModal();if(visualModeActive)return;const expanded=projectGrid.querySelectorAll(".project.expanded");expanded.forEach(card=>{card.classList.remove("expanded");card.setAttribute("aria-expanded","false");const details=card.querySelector(".project-details");if(details)details.hidden=true;});}});
    filterCards(true);
    const navLinks=[...document.querySelectorAll("header nav a")];
    function setActiveNav(id){document.querySelectorAll("header nav a,.mobile-dock a").forEach(link=>link.classList.toggle("active",link.getAttribute("href")===`#${id}`));}
    navLinks.forEach(link=>link.addEventListener("click",()=>setActiveNav(link.hash.slice(1))));
    if("IntersectionObserver" in window){const navObserver=new IntersectionObserver(entries=>{const current=entries.filter(entry=>entry.isIntersecting).sort((a,b)=>b.intersectionRatio-a.intersectionRatio)[0];if(current)setActiveNav(current.target.id);},{rootMargin:"-24% 0px -62% 0px",threshold:[0,.12,.3,.55]});navLinks.forEach(link=>{const section=document.querySelector(link.getAttribute("href"));if(section)navObserver.observe(section);});}
    const interactivePanelSelector=".glass,header nav a,.filters .filter";
    function resetPanel(panel){panel.style.transform="";panel.style.setProperty("--pointer-shift-x","0px");panel.style.setProperty("--pointer-shift-y","0px");panel.style.setProperty("--px","50%");panel.style.setProperty("--py","50%");}
    function applyPointerShift(panel,clientX,clientY){
      if(!panel)return;
      const r=panel.getBoundingClientRect();if(!r.width||!r.height)return;
      const x=clientX-r.left,y=clientY-r.top,maxShift=Number(motionRange.value)*.8;
      if(!panel.matches(".project-modal")){panel.style.setProperty("--px",`${x}px`);panel.style.setProperty("--py",`${y}px`);}
      panel.style.setProperty("--pointer-shift-x",`${((x/r.width)-.5)*2*maxShift}px`);panel.style.setProperty("--pointer-shift-y",`${((y/r.height)-.5)*2*maxShift}px`);
    }
    document.addEventListener("pointermove",e=>{
      if(e.pointerType==="touch")return;
      const panel=e.target.closest?.(interactivePanelSelector);if(!panel)return;
      applyPointerShift(panel,e.clientX,e.clientY);
    },{passive:true});
    document.addEventListener("pointerout",e=>{
      const panel=e.target.closest?.(interactivePanelSelector);
      if(!panel||(e.relatedTarget instanceof Node&&panel.contains(e.relatedTarget)))return;
      resetPanel(panel);
    },{passive:true});
    const backdropWall = document.getElementById("backdropWall"), backdropToggle = document.getElementById("backdropToggle"), backdropMenu = document.getElementById("backdropMenu"), videoFile = document.getElementById("videoFile"), backdropVideo = document.getElementById("backdropVideo"), backdropImage = document.getElementById("backdropImage"), backdropSound = document.getElementById("backdropSound");
    let defaultBackdropUrl = "assets/images/backgrounds/default-artwork.webp";
    let importedMediaUrl = "";
    function wallpaperDb(){return new Promise((resolve,reject)=>{const req=indexedDB.open("void-studio-background",1);req.onupgradeneeded=()=>req.result.createObjectStore("media");req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});}
    async function saveWallpaperBlob(blob){try{const db=await wallpaperDb();await new Promise((resolve,reject)=>{const tx=db.transaction("media","readwrite");tx.objectStore("media").put(blob,"current");tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();}catch(_){}}
    async function readWallpaperBlob(){try{const db=await wallpaperDb();const blob=await new Promise((resolve,reject)=>{const req=db.transaction("media").objectStore("media").get("current");req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error);});db.close();return blob;}catch(_){return null;}}
    async function removeWallpaperBlob(){try{const db=await wallpaperDb();await new Promise((resolve,reject)=>{const tx=db.transaction("media","readwrite");tx.objectStore("media").delete("current");tx.oncomplete=resolve;tx.onerror=()=>reject(tx.error);});db.close();}catch(_){}}
    function clearImportedMedia(){if(importedMediaUrl)URL.revokeObjectURL(importedMediaUrl);importedMediaUrl="";backdropImage.src=defaultBackdropUrl;backdropVideo.pause();backdropVideo.removeAttribute("src");backdropVideo.load();backdropVideo.muted=true;backdropSound.hidden=true;document.getElementById("backdropSoundLabel").textContent="开启壁纸声音";backdropSound.lastElementChild.textContent="SOUND OFF";}
    function displayImportedMedia(file){clearImportedMedia();importedMediaUrl=URL.createObjectURL(file);for(const media of [backdropImage,backdropVideo]){media.style.width="100vw";media.style.height="100vh";media.style.objectFit="cover";media.style.objectPosition="50% 50%";}if(file.type.startsWith("video/")){backdropVideo.src=importedMediaUrl;backdropVideo.play().catch(()=>{});backdropWall.dataset.backdrop="video";backdropSound.hidden=false;}else{backdropImage.src=importedMediaUrl;backdropWall.dataset.backdrop="image";}}
    const savedBackdrop = storage.get("void-backdrop"); if (savedBackdrop === "ice" || savedBackdrop === "aurora" || savedBackdrop === "artwork") backdropWall.dataset.backdrop = savedBackdrop;
    backdropToggle.addEventListener("click", () => {const open=backdropMenu.hidden;backdropMenu.hidden=!open;backdropToggle.setAttribute("aria-expanded",String(open));});
    document.querySelectorAll("[data-backdrop-choice]").forEach(button=>button.addEventListener("click",()=>{clearImportedMedia();removeWallpaperBlob();const choice=button.dataset.backdropChoice;storage.set("void-backdrop",choice);if(choice==="default"){applyDefaultWallpaper();}else{backdropWall.dataset.backdrop=choice;}backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");}));
    document.getElementById("chooseVideo").addEventListener("click",()=>videoFile.click());
    videoFile.addEventListener("change",()=>{const file=videoFile.files?.[0];if(!file)return;displayImportedMedia(file);saveWallpaperBlob(file);storage.set("void-backdrop","media");backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");videoFile.value="";});
    backdropSound.addEventListener("click",()=>{backdropVideo.muted=!backdropVideo.muted;document.getElementById("backdropSoundLabel").textContent=backdropVideo.muted?"开启壁纸声音":"关闭壁纸声音";backdropSound.lastElementChild.textContent=backdropVideo.muted?"SOUND OFF":"SOUND ON";if(!backdropVideo.paused)backdropVideo.play().catch(()=>{});});
    addEventListener("pagehide",clearImportedMedia,{once:true});
    document.addEventListener("pointerdown",e=>{if(!e.target.closest(".backdrop-picker")){backdropMenu.hidden=true;backdropToggle.setAttribute("aria-expanded","false");}});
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

    function escapeHtml(value){return String(value??"").replace(/[&<>"']/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));}
    function localized(value){if(Array.isArray(value))return value.join("\n");if(value&&typeof value==="object"){const picked=value[lang]??value.en??value.zh??"";return Array.isArray(picked)?picked.join("\n"):String(picked);}return String(value??"");}
    function siteValue(path){return path.split(".").reduce((value,key)=>value?.[key],siteContent);}
    function safeAsset(value){const path=String(value??"");return path.startsWith("assets/")&&!path.includes("..")&&!path.includes("\\")?path:"";}
    function safeHref(value){const href=String(value??"").trim();return href.startsWith("#")||/^https?:\/\//i.test(href)?href:"#";}
    function safeDownload(value){const url=String(value??"").trim();if(/^https:\/\//i.test(url))return url;if(url.startsWith("assets/downloads/")&&!url.includes("..")&&!url.includes("\\")&&url.toLowerCase().endsWith(".zip"))return url;return "";}
    function safeExternal(value){const url=String(value??"").trim();return /^https:\/\//i.test(url)?url:"";}
    function renderSiteContent(){
      if(!siteContent)return;
      document.querySelectorAll("[data-content]").forEach(element=>{
        const value=localized(siteValue(element.dataset.content));
        if(element.id==="heroTitle"){const [first,second]=value.split("|",2);element.innerHTML=escapeHtml(first||value)+(second?`<br><span>${escapeHtml(second)}</span>`:"");}
        else element.textContent=value;
      });
      const avatar=document.getElementById("profileAvatar"),avatarPath=safeAsset(siteContent.profile?.avatar);if(avatarPath)avatar.src=avatarPath;
      const typeNames={app:lang==="zh"?"应用":"APP",plugin:lang==="zh"?"插件":"PLUGIN",experiment:lang==="zh"?"实验":"LAB"};
      const projectGrid=document.getElementById("projectGrid");
      const clickExpandEnabled=siteContent.defaults?.projectClickExpandEnabled!==false;
      projectGrid.dataset.clickExpand=String(clickExpandEnabled);
      projectGrid.innerHTML=(siteContent.projects||[]).map((project,index)=>{
        const name=localized(project.name),description=localized(project.description),status=localized(project.status),type=typeNames[project.type]||typeNames.app;
        const tags=(project.tags||[]).map(tag=>`<span class="tag">${escapeHtml(tag)}</span>`).join("");
        const cover=safeAsset(project.cover);
        const artwork=cover?`<div class="project-art"><img class="project-cover" src="${escapeHtml(cover)}" alt="${escapeHtml(name)}"></div>`:"";
        const detail=localized(project.details)||description;
        const quark=safeExternal(project.quarkUrl);
        const search=[name,localized(project.name?.zh),localized(project.name?.en),description,localized(project.description?.zh),localized(project.description?.en),detail,...(project.tags||[])].join(" ").toLowerCase();
        const downloadMarkup=quark?`<a class="project-download" href="${escapeHtml(quark)}" target="_blank" rel="noreferrer">⇩ ${escapeHtml(translations[lang].projectDownload)}</a>`:`<button class="project-download unavailable" type="button" disabled>⇩ ${escapeHtml(translations[lang].projectNoDownload)}</button>`;
        const expandedArtwork=cover?`<div class="project-detail-cover"><img src="${escapeHtml(cover)}" alt="${escapeHtml(name)} 的项目封面" loading="lazy"></div>`:"";
        return `<article class="glass project${project.featured?" featured":""}" data-id="${escapeHtml(project.id||"")}" data-featured="${project.featured?"true":"false"}" data-type="${escapeHtml(project.type||"app")}" data-has-cover="${cover?"true":"false"}" data-search="${escapeHtml(search)}" tabindex="0" aria-expanded="false"><div class="project-top"><span class="pill">${escapeHtml(type)} · ${String(index+1).padStart(2,"0")}</span><span class="pill">● ${escapeHtml(status)}</span></div>${artwork}<h3>${escapeHtml(name)}</h3><p>${escapeHtml(description)}</p><div class="tags">${tags}</div><div class="project-details${cover?"":" no-cover"}" hidden>${expandedArtwork}<div class="project-detail-copy"><p>${escapeHtml(detail)}</p></div></div>${downloadMarkup}</article>`;
      }).join("");
      document.getElementById("projectCount").textContent=String((siteContent.projects||[]).length).padStart(2,"0");
      document.getElementById("pluginCount").textContent=String((siteContent.plugins||[]).length).padStart(2,"0");
      document.getElementById("experimentCount").textContent=String((siteContent.laboratory||[]).length).padStart(2,"0");
      document.getElementById("pluginList").innerHTML=(siteContent.plugins||[]).map(plugin=>{
        const link=plugin.url||plugin.repository||"";
        const href=safeHref(link),external=href.startsWith("https://")?` target="_blank" rel="noreferrer"`:"";
        return `<article class="plugin-entry"><div class="plugin-entry-head"><strong>${escapeHtml(localized(plugin.name))}</strong><span class="tag">${escapeHtml(plugin.version||"")}</span></div><p>${escapeHtml(localized(plugin.description))}</p><div class="tags">${(plugin.platforms||[]).map(platform=>`<span class="tag">${escapeHtml(platform)}</span>`).join("")}</div>${link?`<a class="project-link" href="${escapeHtml(href)}"${external}>${escapeHtml(lang==="zh"?"打开插件 ↗":"OPEN PLUGIN ↗")}</a>`:""}</article>`;
      }).join("");
      document.getElementById("activityList").innerHTML=(siteContent.laboratory||[]).map(item=>`<div class="activity-row"><i></i><div><b>${escapeHtml(localized(item.title))}</b><br><span>${escapeHtml(localized(item.description))} · ${escapeHtml(localized(item.status))}</span></div></div>`).join("");
      document.getElementById("aboutTags").innerHTML=[...(siteContent.about?.interests||[]),...(siteContent.about?.stack||[])].map(tag=>`<span class="tag">${escapeHtml(tag)}</span>`).join("");
      document.getElementById("contactGrid").innerHTML=(siteContent.contacts||[]).map(contact=>{
        const name=localized(contact.name),handle=escapeHtml(contact.handle),icon=safeAsset(contact.icon),id=escapeHtml(contact.id);
        const action=contact.id==="wechat"?`<button class="contact-action" data-copy-contact="${handle}" type="button"><span>${escapeHtml(lang==="zh"?"复制账号":"Copy ID")}</span></button>`:contact.url?`<a class="contact-action" href="${escapeHtml(safeHref(contact.url))}" target="_blank" rel="noreferrer">${escapeHtml(lang==="zh"?`打开 ${name} ↗`:`Open ${name} ↗`)}</a>`:"";
        return `<article class="glass contact-card ${id}"><div class="contact-card-top"><span class="contact-symbol"><img src="${escapeHtml(icon)}" alt="${escapeHtml(name)}"></span><span class="contact-state">${id.toUpperCase()}</span></div><h3>${escapeHtml(name)}</h3><p class="contact-handle">${handle}</p>${action}</article>`;
      }).join("");
      cards=[...projectGrid.querySelectorAll(".project")];
      if(typeof filterCards==="function")filterCards(true,false);
      if(siteContent.defaults?.projectThreeLevelVisualMode===true)setVisualMode(true);
    }
    let initialEntryPlayed=false;
    function playInitialEntry(){
      if(initialEntryPlayed)return;initialEntryPlayed=true;
      const defaults=siteContent?.defaults||{};
      if(defaults.entryBounceEnabled===false||matchMedia("(prefers-reduced-motion: reduce)").matches)return;
      const strength=Math.max(0,Math.min(10,Number(defaults.entryBounceStrength??5)));
      if(!strength)return;
      const lift=strength*2.6,settle=-lift*.2,scale=1-strength*.006;
      document.querySelectorAll("main .glass,main .activity-row").forEach((panel,index)=>{
        panel.animate([
          {transform:`translate3d(0,${lift}px,0) scale(${scale})`,opacity:.55},
          {transform:`translate3d(0,${settle}px,0) scale(1.008)`,opacity:1,offset:.72},
          {transform:"translate3d(0,0,0) scale(1)",opacity:1}
        ],{duration:650+strength*24,delay:Math.min(index*28,500),easing:"cubic-bezier(.2,.86,.28,1.28)",fill:"none"});
      });
    }
    function syncMusicButton(){const button=document.getElementById("musicToggle"),audio=document.getElementById("backgroundMusic");if(!button)return;const configured=button.dataset.configured==="true",playing=configured&&audio&&!audio.paused;button.disabled=!configured;button.textContent="♫";button.classList.toggle("is-playing",playing);button.setAttribute("aria-pressed",String(playing));button.setAttribute("aria-label",configured?translations[lang][playing?"musicPause":"musicPlay"]:translations[lang].musicUnconfigured);button.title=button.getAttribute("aria-label");}
    const musicToggle=document.getElementById("musicToggle"),backgroundMusic=document.getElementById("backgroundMusic");
    let audioContext=null,audioAnalyser=null,audioSourceNode=null,audioFrame=0;
    function stopAudioReactive(){if(audioFrame){cancelAnimationFrame(audioFrame);audioFrame=0;}document.querySelectorAll(".audio-reactive .glass").forEach(panel=>{panel.style.removeProperty("--audio-shift-x");panel.style.removeProperty("--audio-shift-y");panel.style.removeProperty("--audio-glow");panel.style.removeProperty("--audio-glow-alpha");});document.documentElement.classList.remove("audio-reactive");}
    function startAudioReactive(){const settings=siteContent?.defaults||{},strength=Math.max(0,Math.min(10,Number(settings.musicReactiveStrength??3)));if(!settings.musicReactiveMotion||strength===0||backgroundMusic.paused||matchMedia("(prefers-reduced-motion: reduce)").matches){stopAudioReactive();return;}const Context=window.AudioContext||window.webkitAudioContext;if(!Context)return;try{if(!audioContext){audioContext=new Context();audioAnalyser=audioContext.createAnalyser();audioAnalyser.fftSize=128;audioSourceNode=audioContext.createMediaElementSource(backgroundMusic);audioSourceNode.connect(audioAnalyser);audioAnalyser.connect(audioContext.destination);}audioContext.resume().then(()=>{if(audioFrame||backgroundMusic.paused)return;document.documentElement.classList.add("audio-reactive");const frequencies=new Uint8Array(audioAnalyser.frequencyBinCount);const panels=[...document.querySelectorAll(".shell .glass")];const tick=()=>{if(backgroundMusic.paused||!settings.musicReactiveMotion||matchMedia("(prefers-reduced-motion: reduce)").matches){stopAudioReactive();return;}audioAnalyser.getByteFrequencyData(frequencies);panels.forEach((panel,index)=>{if(!panel.isConnected)return;const binA=frequencies[(index*3)%24]||0,binB=frequencies[(index*3+5)%24]||0,amplitude=((binA*.55+binB*.45)/255)*(strength*.16);const phase=performance.now()/45+index*1.71;panel.style.setProperty("--audio-shift-x",`${(Math.sin(phase)*amplitude).toFixed(2)}px`);panel.style.setProperty("--audio-shift-y",`${(Math.cos(phase*1.21)*amplitude).toFixed(2)}px`);panel.style.setProperty("--audio-glow",`${(amplitude*8).toFixed(2)}px`);panel.style.setProperty("--audio-glow-alpha",(Math.min(.18,amplitude*.11)).toFixed(3));});audioFrame=requestAnimationFrame(tick);};audioFrame=requestAnimationFrame(tick);}).catch(()=>{});}catch(_){stopAudioReactive();}}
    function configureBackgroundMusic(defaults){const audio=backgroundMusic,button=musicToggle,source=String(defaults.musicSource||"").trim();const local=source.startsWith("assets/audio/")&&!source.includes("..")&&!source.includes("\\");const remote=/^https:\/\//i.test(source);if(!local&&!remote){button.dataset.configured="false";syncMusicButton();return;}audio.src=local?safeAsset(source):source;button.dataset.configured="true";audio.addEventListener("play",()=>{syncMusicButton();startAudioReactive();});audio.addEventListener("pause",()=>{syncMusicButton();stopAudioReactive();});syncMusicButton();const preference=storage.get("void-music");if(preference==="off"||(preference===null&&!defaults.musicAutoplay))return;audio.play().then(syncMusicButton).catch(syncMusicButton);}
    musicToggle.addEventListener("click",()=>{if(musicToggle.dataset.configured!=="true")return;if(backgroundMusic.paused){backgroundMusic.play().then(()=>{storage.set("void-music","on");syncMusicButton();startAudioReactive();}).catch(syncMusicButton);}else{backgroundMusic.pause();storage.set("void-music","off");}syncMusicButton();});
    addEventListener("pagehide",()=>{stopAudioReactive();audioContext?.close().catch(()=>{});},{once:true});
    function applyDefaultWallpaper(){const defaults=siteContent?.defaults||{};const wallpaper=["artwork","ice","aurora","custom"].includes(defaults.wallpaper)?defaults.wallpaper:"artwork";if(wallpaper==="custom"){const asset=safeAsset(defaults.wallpaperAsset);defaultBackdropUrl=asset||"assets/images/backgrounds/default-artwork.webp";backdropImage.src=defaultBackdropUrl;backdropWall.dataset.backdrop="artwork";}else{defaultBackdropUrl="assets/images/backgrounds/default-artwork.webp";backdropImage.src=defaultBackdropUrl;backdropWall.dataset.backdrop=wallpaper;}}
    function applyStartupDefaults(){const defaults=siteContent?.defaults||{};const shape=Math.max(0,Math.min(10,Number(defaults.projectCardShape??6))),size=Math.max(0,Math.min(10,Number(defaults.projectCardSize??2))),minWidth=Math.max(220,Math.min(480,Number(defaults.projectCardMinWidth??300)));projectGrid.style.setProperty("--project-card-min-width",`${minWidth}px`);projectGrid.style.setProperty("--project-card-min-height",`${Math.max(226+size*14,minWidth)}px`);projectGrid.style.setProperty("--project-card-padding",`${12+size*1.1}px`);projectGrid.style.setProperty("--project-art-min",`${82+size*5}px`);projectGrid.style.setProperty("--project-card-radius",`${30-shape*1.5}px`);["SmallWidth","SmallHeight","SmallExpandedWidth","SmallExpandedHeight","LargeWidth","LargeHeight","LargeExpandedWidth","LargeExpandedHeight"].forEach(key=>projectGrid.style.setProperty(`--project-${key.replace(/[A-Z]/g,m=>`-${m.toLowerCase()}`).toLowerCase()}`,`${Math.max(180,Math.min(1100,Number(defaults[`project${key}`]||300)))}px`));configureBackgroundMusic(defaults);if(!savedLanguage&&["zh","en"].includes(defaults.language))setLang(defaults.language,false);if(!savedTheme&&["light","dark"].includes(defaults.theme)){document.documentElement.dataset.theme=defaults.theme;updateThemeIcon();}if(!savedGlass&&["frosted","clear"].includes(defaults.glass)){document.documentElement.dataset.glass=defaults.glass;updateGlassIcon();}if(storage.get("void-motion-strength")===null&&Number.isFinite(Number(defaults.motionStrength))){motionRange.value=String(Math.max(0,Math.min(10,Number(defaults.motionStrength))));syncMotion();}if(!savedBackdrop||savedBackdrop==="default")applyDefaultWallpaper();}
    fetch("data/site-content.json",{cache:"no-store"}).then(response=>{if(!response.ok)throw new Error(`Content load failed: ${response.status}`);return response.json();}).then(data=>{if(data.schemaVersion!==1)throw new Error("Unsupported site content schema");siteContent=data;applyStartupDefaults();renderSiteContent();playInitialEntry();if(savedBackdrop==="media")readWallpaperBlob().then(blob=>{if(blob)displayImportedMedia(blob);});else if(savedBackdrop&&savedBackdrop!=="default"&&["ice","aurora","artwork"].includes(savedBackdrop))backdropWall.dataset.backdrop=savedBackdrop;}).catch(error=>console.error("VOID STUDIO content could not be loaded",error));
  
