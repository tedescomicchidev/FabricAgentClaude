/* Fabric Data Agent – chat front-end */
(function () {
  "use strict";

  const messagesEl = document.getElementById("messages");
  const form = document.getElementById("input-bar");
  const input = document.getElementById("user-input");
  const sendBtn = document.getElementById("btn-send");
  const newChatBtn = document.getElementById("btn-new-chat");

  let busy = false;

  // --- Helpers ----------------------------------------------------------------

  function scrollToBottom() {
    messagesEl.scrollTo({ top: messagesEl.scrollHeight, behavior: "smooth" });
  }

  function autoResize() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
  }

  /** Very small Markdown-to-HTML converter (tables, code, bold, lists). */
  function renderMarkdown(text) {
    // Escape HTML first
    let html = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

    // Fenced code blocks
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, function (_, lang, code) {
      return "<pre><code>" + code.trim() + "</code></pre>";
    });

    // Inline code
    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");

    // Bold
    html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");

    // Markdown tables
    html = html.replace(
      /((?:\|.+\|\n?)+)/g,
      function (_, tableBlock) {
        const rows = tableBlock.trim().split("\n");
        if (rows.length < 2) return tableBlock;

        let table = "<table>";
        rows.forEach(function (row, i) {
          // Skip separator row (|---|---|)
          if (/^\|[\s\-:|]+\|$/.test(row.trim())) return;
          const tag = i === 0 ? "th" : "td";
          const cells = row
            .split("|")
            .filter(function (c) { return c.trim() !== ""; });
          table += "<tr>";
          cells.forEach(function (cell) {
            table += "<" + tag + ">" + cell.trim() + "</" + tag + ">";
          });
          table += "</tr>";
        });
        table += "</table>";
        return table;
      }
    );

    // Unordered lists
    html = html.replace(/((?:^|\n)[*-] .+(?:\n[*-] .+)*)/g, function (_, block) {
      const items = block
        .trim()
        .split("\n")
        .map(function (line) { return "<li>" + line.replace(/^[*-] /, "") + "</li>"; })
        .join("");
      return "<ul>" + items + "</ul>";
    });

    // Ordered lists
    html = html.replace(/((?:^|\n)\d+\. .+(?:\n\d+\. .+)*)/g, function (_, block) {
      const items = block
        .trim()
        .split("\n")
        .map(function (line) { return "<li>" + line.replace(/^\d+\. /, "") + "</li>"; })
        .join("");
      return "<ol>" + items + "</ol>";
    });

    // Paragraphs (double newlines)
    html = html.replace(/\n{2,}/g, "</p><p>");
    html = "<p>" + html + "</p>";
    html = html.replace(/<p><\/p>/g, "");

    return html;
  }

  // --- DOM builders -----------------------------------------------------------

  function clearWelcome() {
    const welcome = messagesEl.querySelector(".welcome");
    if (welcome) welcome.remove();
  }

  function addUserMessage(text) {
    clearWelcome();
    const el = document.createElement("div");
    el.className = "msg user";
    el.innerHTML =
      '<div class="msg-avatar">U</div>' +
      '<div class="msg-body">' +
      text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") +
      "</div>";
    messagesEl.appendChild(el);
    scrollToBottom();
  }

  function addThinking() {
    const el = document.createElement("div");
    el.className = "thinking";
    el.id = "thinking";
    el.innerHTML =
      '<div class="msg-avatar">A</div>' +
      '<div class="dot-pulse"><span></span><span></span><span></span></div>';
    messagesEl.appendChild(el);
    scrollToBottom();
    return el;
  }

  function removeThinking() {
    const el = document.getElementById("thinking");
    if (el) el.remove();
  }

  function addAgentMessage(data) {
    removeThinking();
    const el = document.createElement("div");
    el.className = "msg agent";

    let stepsHtml = "";
    if (data.steps && data.steps.length) {
      stepsHtml = '<div class="msg-steps"><details><summary>Agent steps (' + data.steps.length + ")</summary><ul>";
      data.steps.forEach(function (s) {
        stepsHtml +=
          "<li><span class='step-badge'>" +
          (s.tool || s.type) +
          "</span> " +
          s.status +
          "</li>";
      });
      stepsHtml += "</ul></details></div>";
    }

    el.innerHTML =
      '<div class="msg-avatar">A</div>' +
      '<div class="msg-body">' +
      renderMarkdown(data.answer) +
      stepsHtml +
      "</div>";
    messagesEl.appendChild(el);
    scrollToBottom();
  }

  function showError(msg) {
    const el = document.createElement("div");
    el.className = "error-toast";
    el.textContent = msg;
    document.body.appendChild(el);
    setTimeout(function () { el.remove(); }, 4000);
  }

  // --- API calls --------------------------------------------------------------

  function sendQuestion(question) {
    if (busy) return;
    busy = true;
    sendBtn.disabled = true;
    addUserMessage(question);
    addThinking();

    fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: question }),
    })
      .then(function (res) { return res.json().then(function (j) { return { ok: res.ok, body: j }; }); })
      .then(function (result) {
        if (!result.ok || result.body.error) {
          removeThinking();
          showError(result.body.error || "Request failed.");
          return;
        }
        addAgentMessage(result.body);
      })
      .catch(function (err) {
        removeThinking();
        showError("Network error: " + err.message);
      })
      .finally(function () {
        busy = false;
        sendBtn.disabled = !input.value.trim();
      });
  }

  function resetChat() {
    fetch("/api/reset", { method: "POST" }).catch(function () {});
    messagesEl.innerHTML =
      '<div class="welcome">' +
      "<h1>Fabric Data Agent</h1>" +
      '<p>Ask questions about your data in natural language.</p>' +
      '<div class="suggestions">' +
      '<button class="suggestion" data-q="What data sources are available?">What data sources are available?</button>' +
      '<button class="suggestion" data-q="Show me the schema of the main tables">Show me the schema of the main tables</button>' +
      '<button class="suggestion" data-q="What were the total sales last quarter?">What were the total sales last quarter?</button>' +
      "</div></div>";
    bindSuggestions();
  }

  // --- Event listeners --------------------------------------------------------

  input.addEventListener("input", function () {
    autoResize();
    sendBtn.disabled = !input.value.trim() || busy;
  });

  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (input.value.trim() && !busy) form.requestSubmit();
    }
  });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    const q = input.value.trim();
    if (!q) return;
    input.value = "";
    autoResize();
    sendBtn.disabled = true;
    sendQuestion(q);
  });

  newChatBtn.addEventListener("click", resetChat);

  function bindSuggestions() {
    document.querySelectorAll(".suggestion").forEach(function (btn) {
      btn.addEventListener("click", function () {
        sendQuestion(btn.dataset.q);
      });
    });
  }

  bindSuggestions();
})();
