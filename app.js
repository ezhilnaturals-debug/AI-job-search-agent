/* app.js - UI logic. No preset skills, titles, locations or experience: all inputs come from the user's CV and filters. */
(function () {
  "use strict";

  var $ = function (id) { return document.getElementById(id); };
  var cv = null;
  var feed = { jobs: [], updated: "" };
  var pageSize = 25, shown = pageSize;
  var MAX_CV_BYTES = 5 * 1024 * 1024;
  var MAX_CV_PAGES = 40;
  var MAX_CV_TEXT_CHARS = 500000;

  if (window.pdfjsLib) {
    pdfjsLib.GlobalWorkerOptions.workerSrc = "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js";
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (m) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m];
    });
  }
  function toText(html) {
    html = String(html || "");
    if (html.indexOf("<") === -1) return html;
    return (new DOMParser().parseFromString(html, "text/html").body.textContent || "").replace(/\s+/g, " ").trim();
  }
  function chips(list, cls, max) {
    return list.slice(0, max || 30).map(function (s) { return "<span class='tag " + (cls || "") + "'>" + esc(s) + "</span>"; }).join("");
  }
  function myYears() {
    var v = parseFloat($("myyears").value);
    return v > 0 ? v : 0;
  }

  /* ---------- 1. CV upload ---------- */
  $("cv").addEventListener("change", async function () {
    var file = this.files && this.files[0];
    if (!file) return;
    var status = $("cvstatus");
    status.textContent = "Reading CV...";
    cv = null;
    try {
      if (!file.size || file.size > MAX_CV_BYTES) throw new Error("Choose a non-empty CV smaller than 5 MB.");
      var name = file.name.toLowerCase(), text = "";
      if (name.endsWith(".txt")) {
        text = await file.text();
      } else if (name.endsWith(".pdf")) {
        if (!window.pdfjsLib) throw new Error("The PDF reader could not be loaded. Refresh and try again.");
        var pdf = await pdfjsLib.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false }).promise;
        if (pdf.numPages > MAX_CV_PAGES) throw new Error("This PDF has more than " + MAX_CV_PAGES + " pages.");
        var pages = [];
        for (var i = 1; i <= pdf.numPages; i++) {
          var page = await pdf.getPage(i);
          var content = await page.getTextContent();
          pages.push(content.items.map(function (x) { return x.str; }).join(" "));
        }
        text = pages.join("\n");
      } else {
        throw new Error("Unsupported file type. Upload a PDF or TXT file.");
      }
      if (text.length > MAX_CV_TEXT_CHARS) throw new Error("The extracted CV text is too long to process safely.");
      if (text.trim().length < 100) throw new Error("No readable text found. Scanned PDFs are not supported yet.");
      cv = Matcher.buildCv(text);
      status.textContent = "CV loaded (" + text.length + " characters). Your CV remains in this browser.";
      showProfile();
      scoreAll();
      renderJobs();
    } catch (e) {
      cv = null;
      $("profile").style.display = "none";
      status.textContent = "Could not read this CV: " + (e && e.message ? e.message : "Please use a text-based PDF or TXT file.");
      renderJobs();
    }
  });

  function showProfile() {
    var det = Matcher.detectYears(cv.text);
    $("myyears").value = det.years || "";
    $("yearsnote").textContent = det.years
      ? "Detected " + det.years + " years (" + det.source + "). Change it if wrong."
      : "Could not detect experience in your CV. Enter it to include experience in scores.";
    $("cvterms").innerHTML = cv.topTerms.length
      ? chips(cv.topTerms.map(function (t) { return t.label; }), "", 24)
      : "<span class='note'>No repeated terms found.</span>";
    $("profile").style.display = "block";
  }

  /* ---------- 2. Job feed from jobs.json ---------- */
  function loadFeed() {
    fetch("jobs.json", { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        if (!d || typeof d !== "object" || !Array.isArray(d.jobs)) throw new Error("Invalid job feed format");
        feed.updated = typeof d.updated_at === "string" ? d.updated_at : "";
        feed.jobs = d.jobs.filter(function (j) {
          return j && typeof j === "object" && typeof j.title === "string" && j.title.trim() &&
            typeof j.url === "string" && /^https?:\/\//i.test(j.url);
        }).map(function (j) {
          var text = toText(typeof j.description === "string" ? j.description : "");
          return {
            title: j.title.trim(), company: typeof j.company === "string" ? j.company : "",
            location: typeof j.location === "string" ? j.location : "",
            date: typeof j.date === "string" ? j.date : "", url: j.url,
            source: typeof j.source === "string" ? j.source : "",
            tags: Array.isArray(j.tags) ? j.tags.filter(function (tag) { return typeof tag === "string"; }) : [],
            salary: typeof j.salary === "string" ? j.salary : "",
            employmentType: typeof j.employment_type === "string" ? j.employment_type : (typeof j.job_type === "string" ? j.job_type : ""),
            seniority: typeof j.seniority === "string" ? j.seniority : "",
            workMode: typeof j.work_mode === "string" ? j.work_mode : "",
            jobId: typeof j.job_id === "string" || typeof j.job_id === "number" ? String(j.job_id) : "",
            text: text, req: Matcher.requiredYears(text), a: null, score: 0
          };
        });
        var sources = {};
        feed.jobs.forEach(function (j) { if (j.source) sources[j.source] = 1; });
        $("f_source").innerHTML = "<option value=''>All sources (default)</option>" +
          "<optgroup label='Search a job board'><option value='board:linkedin'>LinkedIn</option><option value='board:naukri'>Naukri</option><option value='board:indeed'>Indeed</option><option value='board:google'>Google Jobs</option><option value='board:timesjobs'>TimesJobs</option><option value='board:shine'>Shine</option><option value='board:foundit'>Foundit</option><option value='board:glassdoor'>Glassdoor</option><option value='board:internshala'>Internshala</option><option value='board:freshersworld'>Freshersworld</option><option value='board:iimjobs'>iimjobs</option><option value='board:apna'>Apna</option></optgroup>" +
          "<optgroup label='Filter collected listings'>" + Object.keys(sources).sort().map(function (s) { return "<option value='feed:" + esc(s) + "'>" + esc(s) + "</option>"; }).join("") + "</optgroup>";
        if (cv) scoreAll();
        renderJobs();
      })
      .catch(function () {
        $("joblist").innerHTML = "<p class='note'>Job feed (jobs.json) could not be loaded.</p>";
      });
  }

  function scoreAll() {
    feed.jobs.forEach(function (j) {
      j.a = Matcher.analyze(j.title, j.text, cv);
    });
    rescore();
  }
  function rescore() {
    var y = myYears();
    feed.jobs.forEach(function (j) { if (j.a) j.score = Matcher.combine(j.a.termScore, y, j.req); });
  }

  /* ---------- filters ---------- */
  function readFilters() {
    return {
      kw: $("f_kw").value.split(",").map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean),
      role: $("f_role").value.trim().toLowerCase(),
      loc: $("f_loc").value.split(",").map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean),
      mode: $("f_mode").value,
      source: $("f_source").value,
      days: parseInt($("f_days").value, 10) || 0,
      min: parseInt($("f_min").value, 10) || 0,
      hide: $("f_hide").checked,
      sort: $("f_sort").value
    };
  }
  function hasPhrase(hay, phrase) {
    var re = new RegExp("(^|[^a-z0-9])" + phrase.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "($|[^a-z0-9])");
    return re.test(hay);
  }
  function passes(j, f) {
    var hay = (j.title + " " + j.tags.join(" ") + " " + j.text).toLowerCase();
    if (f.role && !f.role.split(/\s+/).some(function (word) { return word.length > 2 && hasPhrase(hay, word); })) return false;
    if (f.kw.length && !f.kw.some(function (k) { return hasPhrase(hay, k); })) return false;
    if (f.loc.length && !f.loc.some(function (place) { return j.location.toLowerCase().indexOf(place) !== -1; })) return false;
    if (f.mode) {
      var modeText = (j.workMode + " " + j.location + " " + j.text).toLowerCase();
      var isRemote = /remote|work from home|anywhere|distributed/.test(modeText);
      var isHybrid = /hybrid/.test(modeText);
      var isOnsite = /on.site|onsite|office.based|in.office/.test(modeText);
      if (f.mode === "remote" && !isRemote) return false;
      if (f.mode === "hybrid" && !isHybrid) return false;
      if (f.mode === "onsite" && !(isOnsite || (!isRemote && !isHybrid && j.location))) return false;
    }
    if (f.source && f.source.indexOf("feed:") === 0 && j.source !== f.source.slice(5)) return false;
    if (f.days) {
      var t = Date.parse(j.date);
      if (!t || (Date.now() - t) / 86400000 > f.days) return false;
    }
    if (j.score < f.min) return false;
    if (f.hide && j.req && myYears() && j.req > myYears()) return false;
    return true;
  }

  function externalSearchLinks(keyword, location) {
    if (!keyword) return "";
    var q = encodeURIComponent, query = keyword + " jobs" + (location ? " " + location : "");
    var links = [
      ["LinkedIn", "https://www.linkedin.com/jobs/search/?keywords=" + q(keyword) + (location ? "&location=" + q(location) : "")],
      ["Indeed", "https://www.indeed.com/jobs?q=" + q(keyword) + (location ? "&l=" + q(location) : "")],
      ["Google Jobs", "https://www.google.com/search?q=" + q(query)],
      ["Glassdoor", "https://www.glassdoor.com/Job/jobs.htm?sc.keyword=" + q(keyword) + (location ? "&locT=C&locKeyword=" + q(location) : "")]
    ];
    return "<p class='note'>No listing in the current feed passed your filters. Search these wider job boards too:</p>" +
      links.map(function (l) { return "<a class='btn' href='" + l[1] + "' target='_blank' rel='noopener noreferrer'>" + l[0] + " jobs ↗</a>"; }).join("");
  }

  function renderJobs() {
    var box = $("joblist");
    if (!feed.jobs.length) return;
    var f = readFilters();
    var list = feed.jobs.filter(function (j) { return passes(j, f); });
    list.sort(f.sort === "date" || !cv
      ? function (a, b) { return (Date.parse(b.date) || 0) - (Date.parse(a.date) || 0); }
      : function (a, b) { return b.score - a.score; });

    $("jobmeta").textContent = list.length + " of " + feed.jobs.length + " jobs match your filters" +
      (feed.updated ? " \u2022 feed updated " + new Date(feed.updated).toLocaleDateString() : "");

    if (!list.length) {
      var fallbackKeyword = [f.role].concat(f.kw).join(" ").trim() || (cv && cv.topTerms.length ? cv.topTerms.slice(0, 5).map(function (t) { return t.label; }).join(" ") : "");
      box.innerHTML = "<p class='note'>No jobs in the current feed match these filters. This does not mean there are no suitable jobs online.</p>" +
        externalSearchLinks(fallbackKeyword, $("f_loc").value.trim());
      return;
    }
    var html = list.slice(0, shown).map(function (j) {
      var v = Matcher.verdict(j.score);
      var analysis = j.a || {matched: [], missing: []};
      var meta = [j.company, j.location, j.source, j.date ? new Date(j.date).toLocaleDateString() : ""].filter(Boolean).map(esc).join(" \u2022 ");
      var safeUrl = /^https?:\/\//i.test(j.url) ? j.url : "#";
      var facts = [
        ["Salary", j.salary],
        ["Experience", j.req ? j.req + "+ years (estimated from description)" : "Not provided"],
        ["Employment", j.employmentType],
        ["Work mode", j.workMode],
        ["Seniority", j.seniority],
        ["Job ID", j.jobId]
      ];
      var factHtml = facts.filter(function (x) { return !!x[1]; }).map(function (x) {
        return "<div class='job-fact'><span>" + esc(x[0]) + "</span><b>" + esc(x[1]) + "</b></div>";
      }).join("");
      var excerpt = j.text ? "<details class='job-description'><summary>View job description</summary><p>" + esc(j.text.slice(0, 1800)) + (j.text.length > 1800 ? "…" : "") + "</p></details>" : "";
      return "<article class='job'>" +
        "<div class='jobtop'><div><b>" + esc(j.title) + "</b><div class='note'>" + meta + "</div></div>" +
        "<div class='badge " + (cv ? v.cls : "") + "'>" + (cv ? j.score + "%<small> match</small>" : "—<small> upload CV to match</small>") + "</div></div>" +
        "<div class='job-facts'>" + factHtml + "</div>" +
        (j.tags.length ? "<p class='small'><b>Key skills / tags</b></p><div class='chips'>" + chips(j.tags, "", 12) + "</div>" : "") +
        (j.req ? "<p class='note'>Experience requirement estimated from the description: " + j.req + "+ years. Please verify with the employer.</p>" : "") +
        excerpt +
        "<details class='match-details'><summary>Why this match?</summary>" +
        (cv && analysis.matched.length ? "<p class='green small'>Skills / terms found in your CV</p>" + chips(analysis.matched, "", 24) : "<p class='note'>Upload a CV to see matched skills and potential gaps.</p>") +
        (cv && analysis.missing.length ? "<p class='yellow small'>Potential gaps to review</p>" + chips(analysis.missing, "", 24) : "") +
        "</details>" +
        "<a class='btn' href='" + esc(safeUrl) + "' target='_blank' rel='noopener noreferrer' aria-label='Apply now at " + esc(j.company || "the employer") + "'>Apply Now \\u2197</a>" +
        "<p class='note'>Source: " + esc(j.source || "Job provider") + ". You will continue to the original employer or job-provider application page to submit your application.</p></article>";
    }).join("");
    if (list.length > shown) html += "<button class='secondary' id='more'>Show more (" + (list.length - shown) + " left)</button>";
    box.innerHTML = html;
    var more = $("more");
    if (more) more.onclick = function () { shown += pageSize; renderJobs(); };
  }

  ["f_kw", "f_role", "f_loc"].forEach(function (id) { $(id).addEventListener("input", function () { shown = pageSize; renderJobs(); }); });
  ["f_mode", "f_source", "f_days", "f_hide", "f_sort"].forEach(function (id) { $(id).addEventListener("change", function () { shown = pageSize; renderJobs(); }); });
  $("f_min").addEventListener("input", function () { $("f_min_val").textContent = this.value === "0" ? "No minimum" : this.value + "%"; shown = pageSize; renderJobs(); });
  $("myyears").addEventListener("input", function () { if (cv) { rescore(); renderJobs(); } });

  /* ---------- search links ---------- */
  $("searchbtn").addEventListener("click", async function () {
    var manual = $("f_kw").value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
    var role = $("f_role").value.trim();
    var cvTerms = cv && cv.topTerms ? cv.topTerms.filter(function (t) { return t.n === 2; }).slice(0, 5).map(function (t) { return t.label; }) : [];
    var kw = [role].concat(manual).concat(cvTerms).filter(Boolean).join(" ");
    if (!kw && cv && cv.topTerms.length) {
      var phrases = cv.topTerms.filter(function (t) { return t.n === 2; });
      var pick = phrases.length ? phrases.slice(0, 5) : cv.topTerms.slice(0, 5);
      kw = pick.map(function (t) { return t.label; }).join(" ");
    }
    var loc = $("f_loc").value.trim();
    if (!kw && !loc) {
      $("searchlinks").innerHTML = "<p class='note'>Upload a CV or enter a role, keyword or location to search live providers.</p>";
      return;
    }
    shown = pageSize;
    $("searchbtn").disabled = true;
    $("searchbtn").textContent = "Searching live job sources...";
    var status = "";
    var apiBase = (window.JOB_SEARCH_API_BASE || "").replace(/\/$/, "");
    if (apiBase) {
      try {
        var params = new URLSearchParams();
        if (kw) params.set("q", kw);
        if (loc) params.set("location", loc);
        if ($("f_mode").value) params.set("work_mode", $("f_mode").value);
        var response = await fetch(apiBase + "/api/v1/search?" + params.toString(), {headers: {"Accept":"application/json"}});
        if (!response.ok) throw new Error("Live search service returned " + response.status);
        var data = await response.json();
        var live = (data.jobs || []).filter(function (j) {
          return j && j.title && j.url && /^https?:\/\//i.test(j.url);
        }).map(function (j) {
          var description = toText(j.description || "");
          var analysis = cv ? Matcher.analyze(j.title, description, cv) : {matched:[], missing:[], termScore:0};
          return {
            title:j.title, company:j.company || "", location:j.location || "", date:j.date || "",
            url:j.url, source:j.source || "Live provider", tags:Array.isArray(j.tags)?j.tags:[],
            salary:j.salary || "", employmentType:j.employment_type || "", seniority:"",
            workMode:j.work_mode || "", jobId:"", text:description, req:Matcher.requiredYears(description),
            a:analysis, score:cv?Matcher.combine(analysis.termScore,myYears(),Matcher.requiredYears(description)):0
          };
        });
        var existing = {};
        feed.jobs.forEach(function (j) { existing[j.url.split("?")[0].replace(/\/$/,"")] = true; });
        live.forEach(function (j) {
          var key = j.url.split("?")[0].replace(/\/$/,"");
          if (!existing[key]) { feed.jobs.push(j); existing[key] = true; }
        });
        status = "Live search returned " + live.length + " listings from " +
          (data.providers_configured || []).join(", ") + ".";
        if (data.provider_errors && data.provider_errors.length) status += " Some providers were unavailable.";
        if (cv) scoreAll();
        else renderJobs();
      } catch (error) {
        status = "Live search could not connect: " + esc(error.message) +
          ". Showing the previously collected feed and external search links.";
      }
    } else {
      status = "Live provider search is not connected yet. Configure JOB_SEARCH_API_BASE after deploying the API; showing the collected feed meanwhile.";
    }
    renderJobs();
    var q = encodeURIComponent, slug = function (v) { return q(v.toLowerCase().replace(/\s+/g, "-")); };
    var links = [
      ["LinkedIn", "board:linkedin", "https://www.linkedin.com/jobs/search/?keywords=" + q(kw) + (loc ? "&location=" + q(loc) : "")],
      ["Naukri", "board:naukri", "https://www.naukri.com/" + slug(kw || loc) + "-jobs" + (loc ? "-in-" + slug(loc) : "")],
      ["Indeed", "board:indeed", "https://in.indeed.com/jobs?q=" + q(kw) + (loc ? "&l=" + q(loc) : "")],
      ["Google Jobs", "board:google", "https://www.google.com/search?q=" + q((kw || loc) + " jobs" + (loc ? " " + loc : ""))],
      ["TimesJobs", "board:timesjobs", "https://www.timesjobs.com/candidate/job-search.html?txtKeywords=" + q(kw) + (loc ? "&txtLocation=" + q(loc) : "")],
      ["Shine", "board:shine", "https://www.shine.com/job-search/" + slug(kw || "jobs") + "-jobs" + (loc ? "-in-" + slug(loc) : "")],
      ["Foundit", "board:foundit", "https://www.foundit.in/srp/results?query=" + q(kw) + (loc ? "&locations=" + q(loc) : "")],
      ["Glassdoor", "board:glassdoor", "https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword=" + q(kw) + (loc ? "&locT=C&locName=" + q(loc) : "")],
      ["Internshala", "board:internshala", "https://internshala.com/jobs/"],
      ["Freshersworld", "board:freshersworld", "https://www.freshersworld.com/jobs"],
      ["iimjobs", "board:iimjobs", "https://www.iimjobs.com/"],
      ["Apna", "board:apna", "https://apna.co/jobs"]
    ];
    var selectedBoard = $("f_source").value;
    if (selectedBoard.indexOf("board:") === 0) links = links.filter(function (l) { return l[1] === selectedBoard; });
    $("searchlinks").innerHTML = "<p class='note'>" + status + " External job-board searches open on the selected provider; results are not imported into this portal.</p>" +
      links.map(function (l) { return "<a class='btn' href='" + l[2] + "' target='_blank' rel='noopener noreferrer'>" + l[0] + " jobs \u2197</a>"; }).join("");
    $("searchbtn").disabled = false;
    $("searchbtn").textContent = "Search jobs";
  });

  /* ---------- 3. Analyze one pasted job ---------- */
  $("analyzebtn").addEventListener("click", function () {
    if (!cv) { alert("Please upload your CV first."); return; }
    var jd = $("jd").value.trim();
    if (!jd) { alert("Please paste the job description."); return; }
    var title = $("title").value.trim(), company = $("company").value.trim();
    var a = Matcher.analyze(title, jd, cv);
    var typed = parseFloat($("years").value);
    var req = typed > 0 ? typed : Matcher.requiredYears(jd);
    var y = myYears();
    var score = Matcher.combine(a.termScore, y, req);
    var v = Matcher.verdict(score);

    var exp;
    if (req && y) exp = y >= req
      ? "<p class='green'>Your " + y + " years meets the " + req + "+ years asked.</p>"
      : "<p class='yellow'>Possible gap: the job asks " + req + "+ years, your CV shows " + y + ".</p>";
    else if (req) exp = "<p class='note'>The job asks " + req + "+ years, but your experience is not set above, so it is not scored.</p>";
    else exp = "<p class='note'>No experience requirement found in this job, so experience is not scored.</p>";

    var applyUrl = $("applyurl").value.trim();
    var applyLink = "";
    if (applyUrl) {
      try {
        var parsedApplyUrl = new URL(applyUrl);
        if (parsedApplyUrl.protocol === "https:" || parsedApplyUrl.protocol === "http:") {
          applyLink = "<a class='btn' href='" + esc(parsedApplyUrl.href) + "' target='_blank' rel='noopener noreferrer'>Open original job and apply \u2197</a>";
        }
      } catch (_) {}
    }
    var recommendation = score >= 75
      ? "Strong alignment detected. Review the job requirements and apply if the role fits your goals."
      : score >= 50
        ? "Some alignment detected. Review the potential gaps before applying."
        : "Limited keyword alignment detected. Consider related roles or review whether your CV describes your transferable skills clearly.";
    var html = "<div class='card'><h2>Job match report</h2>" +
      "<div class='score " + v.cls + "'>" + score + "%</div><h3 class='" + v.cls + "'>" + v.label + "</h3>" +
      "<p><b>" + esc(title || "Job role") + "</b>" + (company ? " \\u2022 " + esc(company) : "") + "</p>" +
      "<p class='note'>" + recommendation + "</p><hr>" +
      "<h3>Skills &amp; related-term match</h3><h3>Synonym-aware coverage: " + a.termScore + "%</h3>" +
      "<p class='note'>Matched " + a.matched.length + " of " + a.termCount + " important terms selected from this job description.</p>" +
      "<h4 class='green'>Skills / categories detected in your CV</h4>" +
      (cv.topTerms.length ? chips(cv.topTerms.map(function (t) { return t.label; }), "", 24) : "<p class='note'>No repeated skill terms detected; review the extracted CV text.</p>") +
      (a.matched.length ? "<h4 class='green'>Matched job skills</h4>" + chips(a.matched, "", 40) : "") +
      (a.missing.length ? "<h4 class='yellow'>Potential missing keywords</h4>" + chips(a.missing, "", 40) +
        "<p class='note'>Only add a skill to your CV if you genuinely have that experience. Some related wording may still not be recognized by this matcher.</p>" : "<p class='green'>No major keyword gaps detected.</p>") +
      "<hr><h3>Experience comparison</h3>" + exp + applyLink +
      "<p class='note'>This is an automated synonym-aware text-matching estimate, not a human or AI hiring decision and not a guarantee of selection. CV text is processed in this browser.</p></div>";
    $("report").innerHTML = html;
    $("report").scrollIntoView({ behavior: "smooth" });
  });

  $("f_min_val").textContent = $("f_min").value === "0" ? "No minimum" : $("f_min").value + "%";
  renderJobs();
  loadFeed();
})();