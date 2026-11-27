const form = document.querySelector("#lead-form");
const resultBox = document.querySelector("#form-result");
const list = document.querySelector("#lead-list");

function initials(name) {
  return String(name || "?").split(/\s+/).slice(0, 2).map((word) => word[0] || "").join("").toUpperCase();
}

async function loadCRM() {
  try {
    const responses = await Promise.all([fetch("/api/crm"), fetch("/api/review")]);
    if (responses.some((response) => !response.ok)) throw new Error("API unavailable");
    const crm = await responses[0].json();
    const review = await responses[1].json();
    document.querySelector("#total-count").textContent = crm.count;
    document.querySelector("#hot-count").textContent = crm.counts.hot;
    document.querySelector("#warm-count").textContent = crm.counts.warm;
    document.querySelector("#cold-count").textContent = crm.counts.cold;
    document.querySelector("#review-count").textContent = review.count;
    if (!crm.leads.length) {
      list.innerHTML = '<div class="empty-state"><span class="empty-icon">↘</span><strong>Ready for the first lead</strong><span>Submit the form and your CRM updates here.</span></div>';
      return;
    }
    list.replaceChildren();
    crm.leads.slice(0, 5).forEach((lead) => {
      const row = document.createElement("div");
      row.className = "crm-row";
      const contact = document.createElement("div");
      contact.className = "crm-contact";
      const avatar = document.createElement("span");
      avatar.className = "crm-avatar";
      avatar.textContent = initials(lead.name);
      const meta = document.createElement("span");
      meta.className = "crm-meta";
      const name = document.createElement("strong");
      name.textContent = lead.name;
      const detail = document.createElement("small");
      detail.textContent = lead.email || lead.phone || "No contact details";
      meta.append(name, detail);
      contact.append(avatar, meta);
      const score = document.createElement("div");
      score.className = "crm-score";
      const scoreNumber = document.createElement("b");
      scoreNumber.textContent = lead.score;
      const scoreMax = document.createElement("span");
      scoreMax.textContent = "/100";
      const status = document.createElement("span");
      status.className = "status-pill status-" + lead.classification;
      status.textContent = lead.classification;
      score.append(scoreNumber, scoreMax, document.createElement("br"), status);
      row.append(contact, score);
      list.append(row);
    });
  } catch {
    list.innerHTML = '<div class="empty-state"><strong>Could not connect to the local API</strong><span>Check that the demo server is running.</span></div>';
  }
}

async function loadMode() {
  const badge = document.querySelector("#mode-badge");
  try {
    const response = await fetch("/api/health");
    const health = await response.json();
    badge.innerHTML = "<i></i> " + (health.scoring_mode === "mock" ? "Mock AI · Local" : "OpenAI-compatible");
  } catch {
    badge.innerHTML = "<i></i> Local demo";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector(".submit-button");
  const payload = Object.fromEntries(new FormData(form).entries());
  button.disabled = true;
  button.textContent = "Qualifying…";
  resultBox.className = "form-result";
  try {
    const response = await fetch("/api/leads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "The lead could not be saved.");
    resultBox.replaceChildren();
    if (result.status === "review") {
      resultBox.textContent = "Added to the human review queue. " + result.review.issues.join(" ");
    } else {
      const q = result.qualification;
      resultBox.append(document.createTextNode("Lead " + (result.status === "created" ? "added" : "matched and updated") + " · "));
      const grade = document.createElement("strong");
      grade.textContent = q.classification.toUpperCase() + " · " + q.score + "/100";
      resultBox.append(grade, document.createTextNode(" — " + q.reason + " (" + q.mode + " mode)"));
    }
    resultBox.classList.add("visible");
    await loadCRM();
  } catch (error) {
    resultBox.textContent = error.message;
    resultBox.classList.add("visible", "error");
  } finally {
    button.disabled = false;
    button.textContent = "Qualify this lead ↗";
  }
});

document.querySelector("#fill-sample").addEventListener("click", () => {
  form.elements.name.value = "Jordan Miller";
  form.elements.email.value = "jordan@northstar.example";
  form.elements.phone.value = "+1 555 010 2040";
  form.elements.source.value = "referral";
  form.elements.message.value = "We want to automate our intake and CRM. Can we book a demo this week? We have budget approved.";
});

document.querySelector("#refresh-crm").addEventListener("click", loadCRM);
document.querySelector("#show-review").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/review");
    const queue = await response.json();
    if (!queue.count) {
      window.alert("The review queue is empty.");
      return;
    }
    const summary = queue.items.map((item) => "#" + item.id + ": " + item.issues.join(" ")).join("\n");
    window.alert("Review queue (" + queue.count + ")\n\n" + summary);
  } catch {
    window.alert("Could not load the local review queue.");
  }
});

loadCRM();
loadMode();

