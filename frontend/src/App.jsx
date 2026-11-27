import { useEffect, useMemo, useRef, useState } from "react";
import ChatWindow from "./components/ChatWindow";
import DocumentLibrary from "./components/DocumentLibrary";
import { sendChatMessage } from "./services/chatService";
import AccountGate from "./components/AccountGate";
import PersonalSpace from "./components/PersonalSpace";
import { ACCOUNT_TOKEN_KEY, getCurrentUser, logout as logoutAccount } from "./services/accountService";
import "./App.css";

const STORAGE_KEY = "uniassist-conversations-v1";
const conversationStorageKey = (userId) => `${STORAGE_KEY}-user-${userId}`;

function makeId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function createConversation() {
  return {
    id: makeId(),
    title: "Cuộc trò chuyện mới",
    messages: [],
    updatedAt: Date.now(),
  };
}

function loadConversations(key = STORAGE_KEY) {
  try {
    const saved = localStorage.getItem(key);
    if (!saved) return null;
    const parsed = JSON.parse(saved);
    if (!Array.isArray(parsed) || parsed.length === 0) return null;
    return parsed.filter((item) =>
      item && typeof item.id === "string" && Array.isArray(item.messages)
    );
  } catch {
    return null;
  }
}

function App() {
  const [conversations, setConversations] = useState([createConversation()]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [activeTab, setActiveTab] = useState("chat");
  const [authToken, setAuthToken] = useState(() => localStorage.getItem(ACCOUNT_TOKEN_KEY) || "");
  const [user, setUser] = useState(null);
  const [userConversationsLoaded, setUserConversationsLoaded] = useState(false);
  const [authChecking, setAuthChecking] = useState(Boolean(localStorage.getItem(ACCOUNT_TOKEN_KEY)));
  const abortRef = useRef(null);

  const activeConversation = useMemo(
    () => conversations.find((item) => item.id === activeConversationId) || conversations[0],
    [conversations, activeConversationId]
  );
  const messages = activeConversation?.messages || [];

  useEffect(() => {
    if (!activeConversationId && conversations[0]) setActiveConversationId(conversations[0].id);
  }, [activeConversationId, conversations]);

  useEffect(() => {
    if (!user?.id) { setUserConversationsLoaded(false); return; }
    const saved = loadConversations(conversationStorageKey(user.id));
    const next = saved?.length ? saved : [createConversation()];
    setConversations(next);
    setActiveConversationId(next[0].id);
    setUserConversationsLoaded(true);
  }, [user?.id]);

  useEffect(() => {
    if (!user?.id || !userConversationsLoaded) return;
    try {
      localStorage.setItem(conversationStorageKey(user.id), JSON.stringify(conversations));
    } catch {
      setNotice("Không thể lưu lịch sử vào trình duyệt. Bạn vẫn có thể tiếp tục sử dụng phiên hiện tại.");
    }
  }, [conversations, user?.id, userConversationsLoaded]);

  useEffect(() => () => abortRef.current?.abort(), []);

  useEffect(() => {
    if (window.location.pathname.replace(/\/$/, "") === "/admin") {
      window.history.replaceState({}, "", "/");
    }
  }, []);

  useEffect(() => {
    if (!authToken) { setAuthChecking(false); return; }
    getCurrentUser(authToken).then(setUser).catch(() => {
      localStorage.removeItem(ACCOUNT_TOKEN_KEY);
      setAuthToken("");
      setUser(null);
    }).finally(() => setAuthChecking(false));
  }, [authToken]);

  function handleAuthenticated(result) {
    localStorage.setItem(ACCOUNT_TOKEN_KEY, result.access_token);
    setAuthToken(result.access_token);
    setUser(result.user);
    setUserConversationsLoaded(false);
    setAuthChecking(false);
  }

  async function signOut() {
    try { await logoutAccount(authToken); } catch { /* Local sign-out still clears this device. */ }
    localStorage.removeItem(ACCOUNT_TOKEN_KEY);
    setAuthToken(""); setUser(null); setUserConversationsLoaded(false); setActiveTab("chat");
    const fresh = [createConversation()];
    setConversations(fresh); setActiveConversationId(fresh[0].id);
  }

  function handleProfileSaved(nextUser) { setUser(nextUser); }

  function updateConversation(id, updater) {
    setConversations((old) => old.map((conversation) =>
      conversation.id === id ? updater(conversation) : conversation
    ));
  }

  function newConversation() {
    abortRef.current?.abort();
    const conversation = createConversation();
    setConversations((old) => [conversation, ...old]);
    setActiveConversationId(conversation.id);
    setInput("");
    setLoading(false);
    setNotice("");
    setActiveTab("chat");
  }

  function chooseConversation(conversation) {
    abortRef.current?.abort();
    setActiveConversationId(conversation.id);
    setInput("");
    setLoading(false);
    setNotice("");
    setActiveTab("chat");
  }

  function deleteConversation(id) {
    abortRef.current?.abort();
    setConversations((old) => {
      const remaining = old.filter((item) => item.id !== id);
      return remaining.length ? remaining : [createConversation()];
    });

    if (activeConversationId === id) {
      const remaining = conversations.filter((item) => item.id !== id);
      setActiveConversationId(remaining[0]?.id || null);
      setInput("");
      setLoading(false);
    }
    setNotice("Đã xóa hội thoại khỏi lịch sử lưu trên trình duyệt. Dữ liệu trên máy chủ (nếu có) không bị xóa.");
  }

  async function sendMessage(value = input) {
    const question = value.trim();
    if (!question || loading || !activeConversation) return;

    const conversationId = activeConversation.id;
    const userMessage = {
      id: makeId(),
      role: "user",
      text: question,
      citations: [],
      createdAt: Date.now(),
    };

    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      title: conversation.title === "Cuộc trò chuyện mới"
        ? question.slice(0, 42) + (question.length > 42 ? "…" : "")
        : conversation.title,
      messages: [...conversation.messages, userMessage],
      updatedAt: Date.now(),
    }));
    setInput("");
    setLoading(true);
    setNotice("");

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const result = await sendChatMessage({
        message: question,
        sessionId: conversationId,
        signal: controller.signal,
      });

      const answerMessage = {
        id: makeId(),
        role: "assistant",
        text: result.answer,
        citations: result.citations || [],
        insufficientEvidence: result.insufficientEvidence,
        createdAt: Date.now(),
      };
      updateConversation(conversationId, (conversation) => ({
        ...conversation,
        messages: [...conversation.messages, answerMessage],
        updatedAt: Date.now(),
      }));
    } catch (error) {
      if (error.name !== "AbortError") {
        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: [...conversation.messages, {
            id: makeId(),
            role: "error",
            text: error.message || "Đã xảy ra lỗi không xác định. Vui lòng thử lại.",
            citations: [],
            createdAt: Date.now(),
          }],
          updatedAt: Date.now(),
        }));
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    sendMessage();
  }

  if (authChecking) return <main className="account-page"><p>Đang kiểm tra phiên đăng nhập…</p></main>;
  if (!authToken || !user) return <AccountGate onAuthenticated={handleAuthenticated} />;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">U</div>
          <div>
            <div className="brand-name">UniAssist</div>
            <div className="brand-caption">TRỢ LÝ HỌC VỤ CÁ NHÂN</div>
          </div>
        </div>

        <button className="new-chat-button" onClick={newConversation}>
          <span>＋</span> Cuộc trò chuyện mới
        </button>

        <div className="sidebar-label">KHÔNG GIAN HỌC TẬP</div>
        <button className={`nav-item ${activeTab === "chat" ? "selected" : ""}`} onClick={() => setActiveTab("chat")}>
          <span>▤</span> Hỏi đáp học vụ
        </button>
        <button className={`nav-item ${activeTab === "documents" ? "selected" : ""}`} onClick={() => setActiveTab("documents")}>
          <span>▧</span> Tài liệu trường
        </button>
        <button className={`nav-item ${activeTab === "personal" ? "selected" : ""}`} onClick={() => setActiveTab("personal")}>
          <span>◎</span> Không gian của tôi
        </button>

        <div className="sidebar-label history-label">GẦN ĐÂY</div>
        <div className="conversation-list">
          {conversations.map((conversation) => (
            <div className={`conversation-row ${activeConversationId === conversation.id ? "current" : ""}`} key={conversation.id}>
              <button className="conversation-button" onClick={() => chooseConversation(conversation)} title={conversation.title}>
                <span>◷</span><span className="conversation-title">{conversation.title}</span>
              </button>
              <button className="delete-conversation" title="Xóa khỏi lịch sử trình duyệt" aria-label={`Xóa ${conversation.title}`} onClick={() => deleteConversation(conversation.id)}>×</button>
            </div>
          ))}
        </div>

        <div className="sidebar-bottom">
          <div className="avatar">SV</div>
          <div className="profile-text"><strong>{user.email}</strong><span>{user.faculty || "Sinh viên"}</span></div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div>
            <div className="breadcrumb">UniAssist / {activeTab === "documents" ? "Tài liệu trường" : activeTab === "personal" ? "Không gian của tôi" : "Hỏi đáp học vụ"}</div>
            <h1>{activeTab === "documents" ? "Tài liệu trường" : activeTab === "personal" ? "Không gian của tôi" : "Hỏi đáp học vụ"}</h1>
          </div>
          <div className="user-menu">
            <span title={user.email}>{user.email}</span>
            <button className="topbar-sign-out" onClick={signOut}>Đăng xuất</button>
          </div>
        </header>

        {notice && <div className="app-notice" role="status">{notice}<button onClick={() => setNotice("")} aria-label="Đóng thông báo">×</button></div>}

        {activeTab === "documents" ? <DocumentLibrary /> : activeTab === "personal" ? <PersonalSpace token={authToken} user={user} onProfileSaved={handleProfileSaved} /> : <ChatWindow
          messages={messages}
          input={input}
          setInput={setInput}
          loading={loading}
          onSend={sendMessage}
          onSubmit={handleSubmit}
        />}
      </main>
    </div>
  );
}

export default App;
