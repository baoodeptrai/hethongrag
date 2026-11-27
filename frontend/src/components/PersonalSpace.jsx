import { useEffect, useState } from "react";
import { addMyWebSource, createTask, deleteMyDocument, deleteMyWebSource, deleteTask, getMyDocuments, getMyWebSourceContent, getMyWebSources, getTasks, openMyPdf, saveProfile, updateTask, uploadMyDocument } from "../services/accountService";

export default function PersonalSpace({ token, user, onProfileSaved }) {
  const [profile, setProfile] = useState({ faculty: user.faculty || "", major: user.major || "", cohort: user.cohort || "" });
  const [tasks, setTasks] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [webSources, setWebSources] = useState([]);
  const [expandedSource, setExpandedSource] = useState("");
  const [sourceContent, setSourceContent] = useState({});
  const [loadingSource, setLoadingSource] = useState("");
  const [webSource, setWebSource] = useState({ url: "", faculty: "", major: "", cohort: "" });
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function refreshTasks() {
    const data = await getTasks(token);
    setTasks(data.tasks || []);
  }
  async function refreshDocuments() {
    const data = await getMyDocuments(token);
    setDocuments(data.documents || []);
  }
  async function refreshWebSources() {
    const data = await getMyWebSources(token);
    setWebSources(data.sources || []);
  }
  useEffect(() => { Promise.all([refreshTasks(), refreshDocuments(), refreshWebSources()]).catch((error) => setNotice(error.message)); }, [token]);

  async function submitProfile(event) {
    event.preventDefault(); setBusy(true); setNotice("");
    try { onProfileSaved(await saveProfile(token, profile)); setNotice("Đã lưu hồ sơ."); }
    catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function submitTask(event) {
    event.preventDefault(); if (!title.trim()) return;
    setBusy(true); setNotice("");
    try { await createTask(token, { title, due_date: dueDate }); setTitle(""); setDueDate(""); await refreshTasks(); }
    catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function toggleTask(task) {
    try { await updateTask(token, task.id, { done: !task.done }); await refreshTasks(); }
    catch (error) { setNotice(error.message); }
  }

  async function removeTask(id) {
    try { await deleteTask(token, id); await refreshTasks(); }
    catch (error) { setNotice(error.message); }
  }

  async function submitDocument(event) {
    event.preventDefault(); if (!file) return;
    setBusy(true); setNotice("");
    try {
      const result = await uploadMyDocument(token, file);
      setNotice(result.message); setFile(null); event.currentTarget.reset(); await refreshDocuments();
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function removeDocument(document) {
    if (!window.confirm(`Xóa tài liệu “${document.title}” khỏi không gian cá nhân?`)) return;
    setBusy(true); setNotice("");
    try { await deleteMyDocument(token, document.file_name); await refreshDocuments(); setNotice("Đã xóa tài liệu riêng."); }
    catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function openDocument(document) {
    try { await openMyPdf(token, document.file_name); }
    catch (error) { setNotice(error.message); }
  }

  async function submitWebSource(event) {
    event.preventDefault(); if (!webSource.url.trim()) return;
    setBusy(true); setNotice("Đang lấy trang và cập nhật kho riêng…");
    try {
      const result = await addMyWebSource(token, webSource);
      setNotice(result.message); setWebSource({ url: "", faculty: "", major: "", cohort: "" }); await refreshWebSources();
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function removeWebSource(source) {
    if (!window.confirm(`Gỡ nguồn “${source.title || source.url}” khỏi không gian của bạn?`)) return;
    setBusy(true); setNotice("Đang cập nhật kho riêng…");
    try { await deleteMyWebSource(token, source.file_name); await refreshWebSources(); setNotice("Đã gỡ nguồn web riêng."); }
    catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function refreshWebSource(source) {
    setBusy(true); setNotice("Đang quét lại các trang trong website…");
    try {
      const result = await addMyWebSource(token, { url: source.url, faculty: source.faculty, major: source.major, cohort: source.cohort });
      setExpandedSource("");
      setSourceContent((old) => { const next = { ...old }; delete next[source.file_name]; return next; });
      setNotice(result.message); await refreshWebSources();
    } catch (error) { setNotice(error.message); }
    finally { setBusy(false); }
  }

  async function toggleWebSource(source) {
    if (expandedSource === source.file_name) { setExpandedSource(""); return; }
    setExpandedSource(source.file_name);
    if (sourceContent[source.file_name]) return;
    setLoadingSource(source.file_name);
    try {
      const result = await getMyWebSourceContent(token, source.file_name);
      setSourceContent((old) => ({ ...old, [source.file_name]: result }));
    } catch (error) { setNotice(error.message); setExpandedSource(""); }
    finally { setLoadingSource(""); }
  }

  return (
    <section className="personal-space">
      {notice && <p className="personal-notice" role="status">{notice}</p>}
      <div className="personal-grid">
        <form className="personal-card" onSubmit={submitProfile}>
          <h2>Hồ sơ sinh viên</h2><p>Thông tin này dùng để cá nhân hóa các chức năng sau.</p>
          <label>Khoa<input value={profile.faculty} maxLength={120} onChange={(e) => setProfile({ ...profile, faculty: e.target.value })} /></label>
          <label>Ngành<input value={profile.major} maxLength={120} onChange={(e) => setProfile({ ...profile, major: e.target.value })} /></label>
          <label>Khóa / năm học<input value={profile.cohort} maxLength={40} onChange={(e) => setProfile({ ...profile, cohort: e.target.value })} /></label>
          <button className="primary-button" disabled={busy}>Lưu hồ sơ</button>
        </form>
        <div className="personal-card">
          <h2>Tri thức của tôi</h2><p>Tài liệu và website riêng, chỉ tài khoản của bạn được dùng khi hỏi AI.</p>
          <form className="personal-document-form" onSubmit={submitDocument}>
            <input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(event) => setFile(event.target.files?.[0] || null)} required />
            <button className="primary-button" disabled={busy}>{busy ? "Đang lập chỉ mục…" : "Tải lên và lập chỉ mục"}</button>
          </form>
          <ul className="personal-document-list">
            {documents.map((document) => <li key={document.file_name}>
              <span className="personal-document-title">{document.title}</span>
              {document.file_name.toLowerCase().endsWith(".pdf") && <button type="button" className="secondary-button" onClick={() => openDocument(document)}>Mở</button>}
              <button type="button" className="task-delete" disabled={busy} onClick={() => removeDocument(document)} aria-label={`Xóa ${document.title}`}>×</button>
            </li>)}
            {!documents.length && <li className="empty-tasks">Chưa có tài liệu riêng.</li>}
          </ul>
          <div className="personal-section-divider" />
          <h3>Website học vụ</h3>
          <p>Thêm URL HTTPS công khai. Hệ thống lấy tối đa 20 trang cùng website và tối đa 5 PDF liên kết (20 MB mỗi file), nếu robots.txt cho phép.</p>
          <form className="personal-document-form" onSubmit={submitWebSource}>
            <input type="url" aria-label="URL website" placeholder="https://truong.edu.vn/thong-bao" value={webSource.url} onChange={(e) => setWebSource({ ...webSource, url: e.target.value })} required />
            <input placeholder="Khoa (bỏ trống nếu toàn trường)" value={webSource.faculty} onChange={(e) => setWebSource({ ...webSource, faculty: e.target.value })} />
            <input placeholder="Ngành" value={webSource.major} onChange={(e) => setWebSource({ ...webSource, major: e.target.value })} />
            <input placeholder="Khóa / năm học" value={webSource.cohort} onChange={(e) => setWebSource({ ...webSource, cohort: e.target.value })} />
            <button className="primary-button" disabled={busy}>{busy ? "Đang đồng bộ…" : "Thêm website"}</button>
          </form>
          <ul className="personal-document-list">
            {webSources.map((source) => <li className="web-source-item" key={source.file_name}>
              <div className="web-source-top">
                <span className="personal-document-title"><a className="personal-source-link" href={source.url} target="_blank" rel="noreferrer">{source.title || source.url} ↗</a><small>{source.url}{source.faculty ? ` · ${source.faculty}` : ""}{source.major ? ` · ${source.major}` : ""}{source.cohort ? ` · ${source.cohort}` : ""}</small><small>{source.index_status === "active" ? `Đã lập chỉ mục · ${source.page_count || 1} trang` : "Chưa lập chỉ mục"}</small>{source.change_summary && <small>Lần quét gần nhất: +{source.change_summary.added || 0} trang mới · {source.change_summary.updated || 0} cập nhật · {source.change_summary.removed || 0} đã gỡ</small>}</span>
                <button type="button" className="source-preview-toggle" disabled={busy} onClick={() => refreshWebSource(source)}>Cập nhật</button>
                <button type="button" className="source-preview-toggle" onClick={() => toggleWebSource(source)}>{loadingSource === source.file_name ? "Đang tải…" : expandedSource === source.file_name ? "Thu gọn" : "Xem dữ liệu"}</button>
                <button type="button" className="task-delete" disabled={busy} onClick={() => removeWebSource(source)} aria-label={`Gỡ ${source.url}`}>×</button>
              </div>
              {expandedSource === source.file_name && <div className="source-preview">
                {sourceContent[source.file_name] ? <><div>Đã lấy {sourceContent[source.file_name].page_count} trang · {sourceContent[source.file_name].characters} ký tự{sourceContent[source.file_name].truncated ? " · một số phần xem trước được rút gọn" : ""}</div>{sourceContent[source.file_name].pages.map((page) => <article className="source-preview-page" key={`${page.url}-${page.page_number || "html"}`}><a href={page.url} target="_blank" rel="noreferrer">{page.title || page.url}{page.page_number ? ` · Trang ${page.page_number}` : ""} ↗</a><pre>{page.content || "Trang không có nội dung văn bản."}</pre>{page.truncated && <small>Phần xem trước đã được rút gọn.</small>}</article>)}</> : <span>Đang tải nội dung đã cào…</span>}
              </div>}
            </li>)}
            {!webSources.length && <li className="empty-tasks">Chưa có website riêng.</li>}
          </ul>
        </div>
        <div className="personal-card">
          <h2>Việc cần làm</h2><p>Danh sách riêng, chỉ tài khoản của bạn truy cập được.</p>
          <form className="task-form" onSubmit={submitTask}>
            <input aria-label="Tên việc cần làm" placeholder="Ví dụ: Nộp bài tập môn học" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} required />
            <input aria-label="Hạn hoàn thành" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
            <button className="primary-button" disabled={busy}>Thêm</button>
          </form>
          <ul className="task-list">
            {tasks.map((task) => <li key={task.id} className={task.done ? "task-done" : ""}>
              <label><input type="checkbox" checked={task.done} onChange={() => toggleTask(task)} /><span>{task.title}</span></label>
              <span className="task-date">{task.due_date || ""}</span>
              <button type="button" className="task-delete" onClick={() => removeTask(task.id)} aria-label={`Xóa ${task.title}`}>×</button>
            </li>)}
            {!tasks.length && <li className="empty-tasks">Chưa có việc cần làm.</li>}
          </ul>
        </div>
      </div>
    </section>
  );
}
