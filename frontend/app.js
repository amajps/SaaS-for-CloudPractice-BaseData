"use strict";

const byId = (id) => document.getElementById(id);
const loginForm = byId("login-form");
const createForm = byId("create-form");
const moveForm = byId("move-form");
const createDialog = byId("create-dialog");
const detailDialog = byId("detail-dialog");
const search = byId("search");
const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

let token = sessionStorage.getItem("basedata-token");
let profile;
let activeArticle;
let listRequest = 0;
let detailRequest = 0;
let searchTimer;

function showError(id, message = "") {
  const node = byId(id);
  node.textContent = message;
  node.hidden = !message;
}

async function api(path, { method = "GET", body } = {}) {
  const requestToken = token;
  const headers = {};
  if (requestToken) headers.Authorization = "Bearer " + requestToken;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch("/api" + path, { method, headers, body: JSON.stringify(body) });
  } catch {
    throw new Error("Could not reach BaseData. Check that the application is running.");
  }
  if (response.status === 204) return null;
  const result = await response.json().catch(() => null);
  if (response.ok && result !== null) return result;
  if (response.status === 401 && path !== "/auth/login" && requestToken === token) {
    signOut();
    showError("login-error", "Your session expired. Sign in again.");
  }
  throw new Error(result?.message ?? "Request failed (" + response.status + ").");
}

function signOut() {
  token = null;
  profile = null;
  activeArticle = null;
  listRequest += 1;
  detailRequest += 1;
  clearTimeout(searchTimer);
  sessionStorage.removeItem("basedata-token");
  createDialog.close();
  detailDialog.close();
  createForm.reset();
  byId("articles").replaceChildren();
  for (const id of ["detail-heading", "detail-meta", "detail-body", "organisation", "username", "access"]) {
    byId(id).textContent = "";
  }
  byId("dashboard-view").hidden = true;
  byId("login-view").hidden = false;
  loginForm.reset();
  showError("login-error");
  loginForm.elements.username.focus();
}

async function showDashboard() {
  const user = await api("/auth/me");
  profile = user;
  byId("organisation").textContent = user.organisation;
  byId("username").textContent = user.username;
  byId("access").textContent = user.department ? user.role + " · " + user.department : "Organisation administrator";
  byId("create-department").hidden = user.role !== "Admin";
  moveForm.hidden = user.role !== "Admin";
  search.value = "";
  byId("plan").textContent = user.plan;
  byId("usage").textContent = "Loading…";
  byId("usage-meter").hidden = true;
  byId("login-view").hidden = true;
  byId("dashboard-view").hidden = false;
  showError("dashboard-error");
  await Promise.all([loadArticles(), loadUsage()]);
}

async function loadUsage() {
  const requestToken = token;
  try {
    const data = await api("/usage");
    if (token !== requestToken) return;
    const meter = byId("usage-meter");
    byId("plan").textContent = data.plan;
    byId("usage").textContent = data.article_limit === null
      ? data.current + " articles / Unlimited"
      : data.current + " / " + data.article_limit + " articles used";
    meter.hidden = !data.article_limit;
    if (data.article_limit) {
      meter.max = data.article_limit;
      meter.value = data.current;
    }
  } catch (error) {
    if (token !== requestToken) return;
    byId("usage").textContent = "Usage unavailable";
    showError("dashboard-error", error.message);
  }
}

async function loadArticles() {
  const request = ++listRequest;
  const state = byId("article-state");
  const list = byId("articles");
  const query = search.value.trim();
  list.replaceChildren();
  state.textContent = "Loading articles…";
  state.hidden = false;
  try {
    const rows = await api("/articles?" + new URLSearchParams({ search: query }));
    if (request !== listRequest) return;
    state.textContent = query ? "No matching articles." : "No articles yet.";
    state.hidden = rows.length > 0;
    for (const row of rows) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      const title = document.createElement("span");
      const meta = document.createElement("span");
      button.type = "button";
      button.className = "article-link";
      title.textContent = row.title;
      meta.textContent = row.department + " · " + row.author + " · " + dateFormat.format(new Date(row.created_at));
      button.append(title, meta);
      button.addEventListener("click", () => openArticle(row.id));
      item.append(button);
      list.append(item);
    }
  } catch (error) {
    if (request === listRequest) state.textContent = error.message;
  }
}

function renderArticle(article) {
  activeArticle = article;
  byId("detail-heading").textContent = article.title;
  byId("detail-meta").textContent = article.department + " · " + article.author + " · " +
    dateFormat.format(new Date(article.created_at));
  byId("detail-body").textContent = article.body;
  moveForm.elements.department.value = article.department;
}

async function openArticle(id) {
  const request = ++detailRequest;
  showError("dashboard-error");
  try {
    const article = await api("/articles/" + id);
    if (request !== detailRequest) return;
    renderArticle(article);
    showError("detail-error");
    if (!detailDialog.open) detailDialog.showModal();
  } catch (error) {
    if (request === detailRequest) showError("dashboard-error", error.message);
  }
}

async function processForm(event, errorId, action) {
  event.preventDefault();
  const submit = event.submitter ?? event.currentTarget.querySelector('[type="submit"]');
  showError(errorId);
  submit.disabled = true;
  try {
    await action();
  } catch (error) {
    showError(errorId, error.message);
  } finally {
    submit.disabled = false;
  }
}

loginForm.addEventListener("submit", (event) => processForm(event, "login-error", async () => {
  const result = await api("/auth/login", { method: "POST", body: Object.fromEntries(new FormData(loginForm)) });
  token = result.access_token;
  sessionStorage.setItem("basedata-token", token);
  loginForm.reset();
  await showDashboard();
}));
byId("logout").addEventListener("click", signOut);
byId("search-form").addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(searchTimer);
  loadArticles();
});
search.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadArticles, 220);
});
byId("new-article").addEventListener("click", () => {
  createForm.reset();
  showError("create-error");
  createDialog.showModal();
});
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
createForm.addEventListener("submit", (event) => processForm(event, "create-error", async () => {
  const requestToken = token;
  const body = { title: createForm.elements.title.value, body: createForm.elements.body.value };
  if (profile.role === "Admin") body.department = createForm.elements.department.value;
  const article = await api("/articles", { method: "POST", body });
  if (token !== requestToken) return;
  createDialog.close();
  search.value = "";
  clearTimeout(searchTimer);
  await Promise.all([loadArticles(), loadUsage(), openArticle(article.id)]);
}));
moveForm.addEventListener("submit", (event) => processForm(event, "detail-error", async () => {
  const requestToken = token;
  const id = activeArticle.id;
  const article = await api("/articles/" + id + "/department", {
    method: "PATCH", body: { department: moveForm.elements.department.value },
  });
  if (token !== requestToken) return;
  if (activeArticle?.id === id && detailDialog.open) renderArticle(article);
  await loadArticles();
}));
byId("delete-article").addEventListener("click", async (event) => {
  const requestToken = token;
  const article = activeArticle;
  if (!window.confirm("Delete this article?")) return;
  const button = event.currentTarget;
  button.disabled = true;
  showError("detail-error");
  try {
    await api("/articles/" + article.id, { method: "DELETE" });
    if (token !== requestToken) return;
    if (activeArticle?.id === article.id) detailDialog.close();
    await Promise.all([loadArticles(), loadUsage()]);
  } catch (error) {
    showError("detail-error", error.message);
  } finally {
    button.disabled = false;
  }
});
if (token) showDashboard().catch((error) => showError("login-error", error.message));
