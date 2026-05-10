console.log("REAL chat.js loaded RAG003");

let conversation_id = null;
let currentUser = null;
let authMode = "login";

function escapeHTML(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function appendMessage(role, text) {
    const div = document.createElement("div");
    div.className = "message " + role;
    div.innerHTML = `<div class="bubble">${escapeHTML(text).replace(/\n/g, "<br>")}</div>`;
    const box = document.getElementById("messages");
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
}

function toggleSidebar() {
    const sidebar = document.getElementById("sidebar");
    const container = document.getElementById("container");
    sidebar.classList.toggle("collapsed");
    container.classList.toggle("sidebar-collapsed");
}

function submitHomeInput() {
    const input = document.getElementById("home-input");
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    sendMessageFromHome(text);
}

async function sendMessageFromHome(text) {
    await streamChat(text, true);
}

async function sendMessage() {
    const input = document.getElementById("input");
    const text = input.value.trim();
    if (!text) return;
    input.value = "";
    await streamChat(text, false);
}

function newChat() {
    conversation_id = null;
    document.getElementById("messages").innerHTML = "";
    updateUI();
}

async function loadConversations() {
    const res = await fetch("/conversations");
    const conversations = await res.json();
    const chatlist = document.getElementById("chat-list");
    chatlist.innerHTML = "";
    conversations.forEach(convo => {
        const div = document.createElement("div");
        div.className = "chat-item" + (conversation_id === convo.id ? " active" : "");
        div.innerHTML = `
            <span class="title">${escapeHTML(convo.title)}</span>
            <div class="menu">
                <span class="dots">⋯</span>
                <div class="dropdown hidden">
                    <div class="menu-item rename">Rename</div>
                    <div class="menu-item delete">Delete</div>
                </div>
            </div>
        `;
        const dots = div.querySelector(".dots");
        const dropdown = div.querySelector(".dropdown");
        const renameBtn = div.querySelector(".rename");
        const deleteBtn = div.querySelector(".delete");
        div.onclick = () => {
            switchChat(convo.id);
        };
        dots.onclick = (e) => {
            e.stopPropagation();
            document.querySelectorAll(".dropdown").forEach(d => {
                if (d !== dropdown) d.classList.add("hidden");
            });
            dropdown.classList.toggle("hidden");
        };
        renameBtn.onclick = async (e) => {
            e.stopPropagation();
            const newTitle = prompt("Rename chat:", convo.title);
            if (!newTitle) return;
            await fetch(`/conversations/${convo.id}?title=${encodeURIComponent(newTitle)}`, {
                method: "PUT"
            });
            loadConversations();
        };
        deleteBtn.onclick = async (e) => {
            e.stopPropagation();
            const confirmDelete = confirm("Delete this conversation?");
            if (!confirmDelete) return;
            await fetch(`/conversations/${convo.id}`, {
                method: "DELETE"
            });
            if (conversation_id === convo.id) {
                conversation_id = null;
                document.getElementById("messages").innerHTML = "";
                updateUI();
            }
            loadConversations();
        };
        chatlist.appendChild(div);
    });
}

async function switchChat(id) {
    conversation_id = id;
    updateUI();
    const res = await fetch(`/messages/${id}`);
    const data = await res.json();
    const box = document.getElementById("messages");
    box.innerHTML = "";
    data.forEach(msg => {
        appendMessage(msg.role, msg.content);
    });
    loadConversations();
}

function updateUI() {
    const home = document.getElementById("home-screen");
    const messages = document.getElementById("messages");
    const inputArea = document.querySelector(".input-area");
    if (!conversation_id) {
        home.style.display = "flex";
        messages.style.display = "none";
        inputArea.style.display = "none";
    } else {
        home.style.display = "none";
        messages.style.display = "flex";
        inputArea.style.display = "flex";
    }
}

function appendMessageElement(role, initialText = "") {
    const div = document.createElement("div");
    div.className = "message " + role;
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = initialText;
    div.appendChild(bubble);
    const box = document.getElementById("messages");
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return bubble;
}

function updateBubble(bubble, text) {
    bubble.textContent = text;
    const box = document.getElementById("messages");
    box.scrollTop = box.scrollHeight;
}

async function streamChat(text, fromHome = false) {
    if (!text) return;
    if (fromHome) {
        updateUIForStreamingStart();
    }
    appendMessage("user", text);
    const assistantBubble = appendMessageElement("assistant", "");
    const res = await fetch("/chat-stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            message: text,
            conversation_id: conversation_id
        })
    });
    const newConversationId = res.headers.get("X-Conversation-Id");
    if (newConversationId) {
        conversation_id = newConversationId;
        await loadConversations();   // 先刷新側邊欄，馬上看到新對話
        updateUI();
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let fullText = "";
    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        fullText += chunk;
        updateBubble(assistantBubble, fullText);
    }
    await loadConversations(); // 串流結束後再刷一次，確保排序/標題正確
}

function updateUIForStreamingStart() {
    document.getElementById("home-screen").style.display = "none";
    document.getElementById("messages").style.display = "flex";
    document.querySelector(".input-area").style.display = "flex";
}

/* ===== Auth ===== */
function openAuthModal(mode) {
    authMode = mode;
    document.getElementById("auth-backdrop").classList.add("show");
    document.getElementById("auth-error").textContent = "";
    document.getElementById("auth-password").value = "";
    if (mode === "login") {
        document.getElementById("auth-title").textContent = "Login";
        document.getElementById("auth-subtitle").textContent = "Welcome back!";
        document.getElementById("auth-submit-btn").textContent = "Login";
    } else {
        document.getElementById("auth-title").textContent = "Register";
        document.getElementById("auth-subtitle").textContent = "Create your Turbinex account.";
        document.getElementById("auth-submit-btn").textContent = "Register";
    }
}

function closeAuthModal() {
    document.getElementById("auth-backdrop").classList.remove("show");
}

function handleBackdropClick(event) {
    if (event.target.id === "auth-backdrop") {
        closeAuthModal();
    }
}

async function submitAuth() {
    const email = document.getElementById("auth-email").value.trim();
    const password = document.getElementById("auth-password").value.trim();
    const errorBox = document.getElementById("auth-error");
    if (!email || !password) {
        errorBox.textContent = "Please fill in all the information";
        return;
    }
    const endpoint = authMode === "login" ? "/auth/login" : "/auth/register";
    const res = await fetch(endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ email, password })
    });
    const data = await res.json();
    if (!data.ok) {
        errorBox.textContent = data.error || "Operate failed";
        return;
    }
    currentUser = data.user;
    renderAuthUI();
    closeAuthModal();
    await loadConversations();
}

async function loadCurrentUser() {
    const res = await fetch("/auth/me");
    const data = await res.json();
    if (data.logged_in) {
        currentUser = data.user;
    } else {
        currentUser = null;
    }
    renderAuthUI();
}

function renderAuthUI() {
    const loginBtn = document.getElementById("login-btn");
    const registerBtn = document.getElementById("register-btn");
    const userChip = document.getElementById("user-chip");
    const userEmail = document.getElementById("user-email");
    if (currentUser) {
        loginBtn.style.display = "none";
        registerBtn.style.display = "none";
        userChip.style.display = "flex";
        userEmail.textContent = currentUser.email;
    } else {
        loginBtn.style.display = "inline-block";
        registerBtn.style.display = "inline-block";
        userChip.style.display = "none";
        userEmail.textContent = "";
    }
}

async function logout() {
    await fetch("/auth/logout", { method: "POST" });
    currentUser = null;
    renderAuthUI();
    conversation_id = null;
    document.getElementById("messages").innerHTML = "";
    document.getElementById("chat-list").innerHTML = "";
    updateUI();
}

async function openSummaryPanel() {
    const panel = document.getElementById("summary-panel");
    const content = document.getElementById("summary-content");
    panel.classList.add("show");
    if (!conversation_id) {
        content.textContent = "No active conversation.";
        return;
    }
    content.textContent = "Loading memory...";
    const res = await fetch(`/conversations/${conversation_id}/summary`);
    if (!res.ok) {
        content.textContent = "Failed to load summary.";
        return;
    }
    const data = await res.json();
    if (!data.summary) {
        content.textContent = "No summary yet. Keep chatting until enough messages are accumulated.";
        return;
    }
    content.textContent = `Summarized messages: ${data.summarized_message_count}\n\n${data.summary}`;
}

async function refreshSummary() {
    const btns = document.querySelectorAll(".summary-icon-btn");
    btns.forEach(b => b.style.opacity = "0.5");
    const content = document.getElementById("summary-content");
    if (!conversation_id) {
        content.textContent = "No active conversation.";
        btns.forEach(b => b.style.opacity = "1");
        return;
    }
    content.textContent = "Refreshing memory...";
    const res = await fetch(`/conversations/${conversation_id}/summary/refresh`, {
        method: "POST"
    });
    btns.forEach(b => b.style.opacity = "1");
    if (!res.ok) {
        content.textContent = "Failed to refresh summary.";
        return;
    }
    const data = await res.json();
    content.textContent =
        `Summarized messages: ${data.summarized_message_count}\n\n${data.summary}`;
}

function closeSummaryPanel() {
    document.getElementById("summary-panel").classList.remove("show");
}

window.openKnowledgePanel = async function () {
    console.log("Opening knowledge panel...");
    document.getElementById("knowledge-panel").classList.add("show");
    await loadKnowledgeList();
};

window.closeKnowledgePanel = function () {
    document.getElementById("knowledge-panel").classList.remove("show");
};

async function saveKnowledge() {
    const titleInput = document.getElementById("knowledge-title");
    const contentInput = document.getElementById("knowledge-content");
    const status = document.getElementById("knowledge-status");
    const title = titleInput.value.trim();
    const content = contentInput.value.trim();
    if (!title || !content) {
        status.textContent = "Please fill in title and content.";
        return;
    }
    status.textContent = "Saving knowledge...";
    const res = await fetch("/documents/", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ title, content })
    });
    if (!res.ok) {
        status.textContent = "Failed to save knowledge.";
        return;
    }
    const data = await res.json();
    if (!data.ok) {
        status.textContent = data.error || "Failed to save knowledge.";
        return;
    }
    titleInput.value = "";
    contentInput.value = "";
    status.textContent = "Knowledge saved. RAG is ready.";
    await loadKnowledgeList();
}

async function loadKnowledgeList() {
    const list = document.getElementById("knowledge-list");
    list.innerHTML = "Loading...";
    const res = await fetch("/documents/");
    if (!res.ok) {
        list.innerHTML = `<div class="knowledge-status">Failed to load knowledge.</div>`;
        return;
    }
    const docs = await res.json();
    if (!docs.length) {
        list.innerHTML = `<div class="knowledge-status">No knowledge uploaded yet.</div>`;
        return;
    }
    list.innerHTML = "";
    docs.forEach(doc => {
        const item = document.createElement("div");
        item.className = "knowledge-item";
        item.innerHTML = `
            <div class="knowledge-item-title">${escapeHTML(doc.title)}</div>
            <div class="knowledge-item-time">${escapeHTML(doc.created_at)}</div>
        `;
        list.appendChild(item);
    });
}

console.log("RAG functions:", window.openKnowledgePanel, window.closeKnowledgePanel);

function openPersonalityPanel() {
    document.getElementById("personality-panel").classList.add("show");
}

function closePersonalityPanel() {
    document.getElementById("personality-panel").classList.remove("show");
}

async function changePersonality() {
    const select = document.getElementById("personality-select");
    const status = document.getElementById("personality-status");
    const mode = select.value;
    status.textContent = "Updating...";
    const res = await fetch(`/auth/personality?mode=${mode}`, {
        method: "PUT"
    });
    if (!res.ok) {
        status.textContent = "Failed to update.";
        return;
    }
    status.textContent = "Personality updated.";
}

window.onload = async () => {
    await loadCurrentUser();
    if (currentUser) {
        await loadConversations();
    }
    updateUI();
    document.addEventListener("click", () => {
        document.querySelectorAll(".dropdown").forEach(d => d.classList.add("hidden"));
    });
    document.getElementById("home-input").addEventListener("keydown", function(e) {
        if (e.key === "Enter") submitHomeInput();
    });
    document.getElementById("input").addEventListener("keydown", function(e) {
        if (e.key === "Enter") sendMessage();
    });
    document.getElementById("auth-password").addEventListener("keydown", function(e) {
        if (e.key === "Enter") submitAuth();
    });
};