const launcher = document.querySelector("#chat-launcher");
const panel = document.querySelector("#chat-panel");
const chatForm = document.querySelector("#chat-form");
const chatInput = document.querySelector("#chat-input");
const messages = document.querySelector("#chat-messages");

function setChatOpen(open) {
  launcher.setAttribute("aria-expanded", String(open));
  panel.setAttribute("aria-hidden", String(!open));
  panel.classList.toggle("is-open", open);
  if (open) setTimeout(() => chatInput.focus(), 160);
}

function addMessage(text, role, mode, handoff, question) {
  const bubble = document.createElement("div");
  bubble.className = "message message-" + role;
  bubble.textContent = text;
  if (mode) {
    const label = document.createElement("span");
    label.className = "message-mode";
    label.textContent = mode === "mock" ? "FAQ MATCH · LOCAL MOCK" : mode === "mock-fallback" ? "LOCAL FAQ FALLBACK" : "FAQ-GROUNDED AI";
    bubble.append(label);
  }
  if (handoff) {
    const link = document.createElement("a");
    link.className = "message-handoff";
    const recipient = encodeURIComponent(handoff.email).replace("%40", "@");
    link.href = "mailto:" + recipient + "?subject=" + encodeURIComponent("Pageclerk support question") + "&body=" + encodeURIComponent(question || "");
    link.textContent = "Continue by email ↗";
    bubble.append(link);
  }
  messages.append(bubble);
  messages.scrollTop = messages.scrollHeight;
  return bubble;
}

async function sendQuestion(question) {
  const cleanQuestion = question.trim();
  if (!cleanQuestion) return;
  addMessage(cleanQuestion, "user");
  const typing = document.createElement("div");
  typing.className = "typing";
  typing.textContent = "Checking the help center…";
  messages.append(typing);
  messages.scrollTop = messages.scrollHeight;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: cleanQuestion })
    });
    const result = await response.json();
    typing.remove();
    if (!response.ok) throw new Error(result.detail || "Could not reach the support chat.");
    const route = result.handoff ? { email: result.support_email } : null;
    addMessage(result.answer, "assistant", result.mode, route, cleanQuestion);
  } catch (error) {
    typing.remove();
    addMessage(error.message, "assistant");
  }
}

launcher.addEventListener("click", () => setChatOpen(launcher.getAttribute("aria-expanded") !== "true"));
document.querySelector("#close-chat").addEventListener("click", () => setChatOpen(false));
document.querySelectorAll("[data-open-chat]").forEach((button) => {
  button.addEventListener("click", () => setChatOpen(true));
});
document.querySelectorAll(".suggestions button").forEach((button) => {
  button.addEventListener("click", () => sendQuestion(button.textContent));
});

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = chatInput.value;
  chatInput.value = "";
  chatInput.style.height = "auto";
  sendQuestion(question);
});

chatInput.addEventListener("input", () => {
  chatInput.style.height = "auto";
  chatInput.style.height = Math.min(chatInput.scrollHeight, 72) + "px";
});
chatInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});

fetch("/api/health").then((response) => response.json()).then((health) => {
  const mode = health.chat_mode === "mock" ? "FAQ support · mock mode" : "FAQ support · AI mode";
  document.querySelector("#chat-mode").textContent = mode;
  document.querySelector(".chat-footnote").textContent =
    health.chat_mode === "mock" ? "⌑ Mock mode · unanswered questions saved locally" : "⌑ Unanswered questions saved locally";
}).catch(() => {});

