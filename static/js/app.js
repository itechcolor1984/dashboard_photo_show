(function () {
  "use strict";

  // ---------- Trạng thái chung ----------
  const state = {
    view: "all",        // all | folder | month | group
    filterValue: null,  // giá trị của folder / ym / group_id đang chọn
    filterLabel: "",
    q: "",
    page: 1,
    perPage: 60,
    total: 0,
    items: [],           // toàn bộ ảnh đã load trong lượt lọc hiện tại (dùng cho viewer)
    selectionMode: false,
    selectedIds: new Set(),
    groups: [],
  };

  // ---------- Helper DOM ----------
  const $ = (sel) => document.querySelector(sel);
  const grid = $("#grid");
  const emptyState = $("#emptyState");
  const loadMoreWrap = $("#loadMoreWrap");
  const currentFilterLabel = $("#currentFilterLabel");

  function toast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove("show"), 2200);
  }

  function debounce(fn, ms) {
    let t;
    return (...args) => {
      clearTimeout(t);
      t = setTimeout(() => fn(...args), ms);
    };
  }

  // ---------- Gọi API ----------
  async function api(path, opts) {
    const res = await fetch(path, opts);
    if (!res.ok) {
      let msg = "Có lỗi xảy ra";
      try { const j = await res.json(); msg = j.error || msg; } catch (e) {}
      throw new Error(msg);
    }
    return res.json();
  }

  // ---------- Tải danh sách ảnh ----------
  function buildQuery(page) {
    const params = new URLSearchParams();
    params.set("page", page);
    params.set("per_page", state.perPage);
    if (state.q) params.set("q", state.q);
    if (state.view === "folder" && state.filterValue) params.set("folder", state.filterValue);
    if (state.view === "month" && state.filterValue) params.set("ym", state.filterValue);
    if (state.view === "group" && state.filterValue) params.set("group_id", state.filterValue);
    return params.toString();
  }

  async function loadPhotos(reset) {
    if (reset) {
      state.page = 1;
      state.items = [];
      grid.innerHTML = "";
    }
    const data = await api(`/api/photos?${buildQuery(state.page)}`);
    state.total = data.total;
    state.items = state.items.concat(data.items);
    renderAppend(data.items);
    emptyState.style.display = state.items.length === 0 ? "block" : "none";
    loadMoreWrap.style.display = state.items.length < state.total ? "flex" : "none";
  }

  function renderAppend(items) {
    for (const p of items) {
      const div = document.createElement("div");
      div.className = "thumb-item";
      div.dataset.id = p.id;
      div.innerHTML = `
        <img src="${p.thumb_url}" loading="lazy" alt="${escapeHtml(p.filename)}">
        <div class="thumb-checkbox">✓</div>
      `;
      div.addEventListener("click", () => onThumbClick(p.id));
      grid.appendChild(div);
    }
  }

  function escapeHtml(s) {
    return (s || "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }

  function onThumbClick(id) {
    if (state.selectionMode) {
      toggleSelect(id);
    } else {
      const idx = state.items.findIndex((p) => p.id === id);
      openViewer(idx);
    }
  }

  function toggleSelect(id) {
    const el = grid.querySelector(`.thumb-item[data-id="${id}"]`);
    if (state.selectedIds.has(id)) {
      state.selectedIds.delete(id);
      el && el.classList.remove("selected");
    } else {
      state.selectedIds.add(id);
      el && el.classList.add("selected");
    }
    updateSelectionBar();
  }

  // ---------- Chế độ chọn nhiều ----------
  const selectionBar = $("#selectionBar");
  const btnRemoveFromGroup = $("#btnRemoveFromGroup");

  function updateSelectionBar() {
    const n = state.selectedIds.size;
    $("#selectionCount").textContent = `${n} ảnh đã chọn`;
    selectionBar.style.display = state.selectionMode ? "flex" : "none";
    btnRemoveFromGroup.style.display = state.view === "group" && state.filterValue ? "inline-block" : "none";
  }

  $("#btnSelectMode").addEventListener("click", () => {
    state.selectionMode = !state.selectionMode;
    if (!state.selectionMode) {
      state.selectedIds.clear();
      grid.querySelectorAll(".thumb-item.selected").forEach((el) => el.classList.remove("selected"));
    }
    updateSelectionBar();
  });

  $("#btnCancelSelect").addEventListener("click", () => {
    state.selectionMode = false;
    state.selectedIds.clear();
    grid.querySelectorAll(".thumb-item.selected").forEach((el) => el.classList.remove("selected"));
    updateSelectionBar();
  });

  // ---------- Tìm kiếm ----------
  $("#searchInput").addEventListener("input", debounce((e) => {
    state.q = e.target.value.trim();
    loadPhotos(true);
  }, 350));

  // ---------- Tab chuyển view ----------
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      state.view = tab.dataset.view;
      state.filterValue = null;
      state.filterLabel = "";
      updateFilterLabel();
      updateSelectionBar();
      if (state.view === "all") {
        loadPhotos(true);
      } else {
        openDrawer(state.view);
      }
    });
  });

  const filterLabelText = $("#filterLabelText");
  const btnDownloadFiltered = $("#btnDownloadFiltered");

  function updateFilterLabel() {
    filterLabelText.textContent = state.filterLabel;
    btnDownloadFiltered.style.display = state.view !== "all" && state.filterValue ? "inline-block" : "none";
  }

  function buildFilterOnlyQuery() {
    const params = new URLSearchParams();
    if (state.q) params.set("q", state.q);
    if (state.view === "folder" && state.filterValue) params.set("folder", state.filterValue);
    if (state.view === "month" && state.filterValue) params.set("ym", state.filterValue);
    if (state.view === "group" && state.filterValue) params.set("group_id", state.filterValue);
    return params.toString();
  }

  btnDownloadFiltered.addEventListener("click", () => {
    // điều hướng trực tiếp để trình duyệt tự tải file zip (chạy tốt cả trên iPhone/Android)
    window.location.href = `/api/download-zip?${buildFilterOnlyQuery()}`;
  });

  // ---------- Drawer (thư mục / tháng / nhóm) ----------
  const drawer = $("#sideDrawer");
  const drawerOverlay = $("#drawerOverlay");
  const drawerList = $("#drawerList");
  const drawerTitle = $("#drawerTitle");
  const drawerGroupActions = $("#drawerGroupActions");

  function openDrawer(kind) {
    drawerGroupActions.style.display = kind === "group" ? "block" : "none";
    if (kind === "folder") {
      drawerTitle.textContent = "Thư mục";
      loadDrawerFolders();
    } else if (kind === "month") {
      drawerTitle.textContent = "Theo tháng";
      loadDrawerMonths();
    } else if (kind === "group") {
      drawerTitle.textContent = "Nhóm của tôi";
      loadDrawerGroups();
    }
    drawer.classList.add("open");
    drawerOverlay.classList.add("open");
  }

  function closeDrawer() {
    drawer.classList.remove("open");
    drawerOverlay.classList.remove("open");
  }

  $("#btnMenu").addEventListener("click", () => openDrawer(state.view === "all" ? "folder" : state.view));
  $("#btnCloseDrawer").addEventListener("click", closeDrawer);
  drawerOverlay.addEventListener("click", closeDrawer);

  async function loadDrawerFolders() {
    const folders = await api("/api/folders");
    drawerList.innerHTML = "";
    folders.forEach((f) => {
      const row = document.createElement("div");
      row.className = "drawer-item";
      row.innerHTML = `<span>${escapeHtml(f.folder)}</span><span class="count">${f.count}</span>`;
      row.addEventListener("click", () => {
        state.view = "folder";
        state.filterValue = f.folder;
        state.filterLabel = `Thư mục: ${f.folder}`;
        setActiveTab("folder");
        updateFilterLabel();
        updateSelectionBar();
        loadPhotos(true);
        closeDrawer();
      });
      drawerList.appendChild(row);
    });
  }

  async function loadDrawerMonths() {
    const months = await api("/api/months");
    drawerList.innerHTML = "";
    months.forEach((m) => {
      const row = document.createElement("div");
      row.className = "drawer-item";
      row.innerHTML = `<span>${m.ym}</span><span class="count">${m.count}</span>`;
      row.addEventListener("click", () => {
        state.view = "month";
        state.filterValue = m.ym;
        state.filterLabel = `Tháng: ${m.ym}`;
        setActiveTab("month");
        updateFilterLabel();
        updateSelectionBar();
        loadPhotos(true);
        closeDrawer();
      });
      drawerList.appendChild(row);
    });
  }

  async function loadDrawerGroups() {
    const groups = await api("/api/groups");
    state.groups = groups;
    drawerList.innerHTML = "";
    if (groups.length === 0) {
      drawerList.innerHTML = `<div class="drawer-item" style="color:var(--text-dim)">Chưa có nhóm nào. Tạo nhóm mới bên dưới.</div>`;
    }
    groups.forEach((g) => {
      const row = document.createElement("div");
      row.className = "drawer-item";
      row.innerHTML = `
        <span>${escapeHtml(g.name)}</span>
        <span class="drawer-item-actions">
          <span class="count">${g.count}</span>
          <button data-act="rename" title="Đổi tên">✎</button>
          <button data-act="delete" title="Xóa nhóm">🗑</button>
        </span>`;
      row.querySelector('[data-act="rename"]').addEventListener("click", async (e) => {
        e.stopPropagation();
        const name = prompt("Tên nhóm mới:", g.name);
        if (name && name.trim()) {
          await api(`/api/groups/${g.id}`, {
            method: "PATCH", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: name.trim() }),
          });
          loadDrawerGroups();
        }
      });
      row.querySelector('[data-act="delete"]').addEventListener("click", async (e) => {
        e.stopPropagation();
        if (confirm(`Xóa nhóm "${g.name}"? (ảnh gốc không bị xóa)`)) {
          await api(`/api/groups/${g.id}`, { method: "DELETE" });
          if (state.filterValue == g.id) {
            state.filterValue = null;
            state.filterLabel = "";
            updateFilterLabel();
          }
          loadDrawerGroups();
        }
      });
      row.addEventListener("click", () => {
        state.view = "group";
        state.filterValue = g.id;
        state.filterLabel = `Nhóm: ${g.name}`;
        setActiveTab("group");
        updateFilterLabel();
        updateSelectionBar();
        loadPhotos(true);
        closeDrawer();
      });
      drawerList.appendChild(row);
    });
  }

  function setActiveTab(view) {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.view === view));
  }

  $("#btnNewGroup").addEventListener("click", () => openNewGroupModal(null));

  // ---------- Modal tạo nhóm mới ----------
  const modalNewGroup = $("#modalNewGroup");
  let afterCreateCallback = null;

  function openNewGroupModal(cb) {
    afterCreateCallback = cb;
    $("#newGroupName").value = "";
    modalNewGroup.style.display = "flex";
    setTimeout(() => $("#newGroupName").focus(), 50);
  }
  $("#btnCancelNewGroup").addEventListener("click", () => modalNewGroup.style.display = "none");
  $("#btnConfirmNewGroup").addEventListener("click", async () => {
    const name = $("#newGroupName").value.trim();
    if (!name) return;
    try {
      const g = await api("/api/groups", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      modalNewGroup.style.display = "none";
      toast("Đã tạo nhóm");
      if (afterCreateCallback) afterCreateCallback(g);
      else loadDrawerGroups();
    } catch (e) {
      toast(e.message);
    }
  });

  // ---------- Modal chọn nhóm để thêm ảnh ----------
  const modalPickGroup = $("#modalPickGroup");
  const pickGroupList = $("#pickGroupList");

  $("#btnDownloadSelected").addEventListener("click", async () => {
    if (state.selectedIds.size === 0) { toast("Chưa chọn ảnh nào"); return; }
    toast(`Đang đóng gói ${state.selectedIds.size} ảnh...`);
    try {
      const res = await fetch("/api/download-zip", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ photo_ids: Array.from(state.selectedIds) }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        toast(j.error || "Lỗi khi tải xuống");
        return;
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "anh_da_chon.zip";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (e) {
      toast("Lỗi khi tải xuống: " + e.message);
    }
  });

  $("#btnAddToGroup").addEventListener("click", async () => {
    if (state.selectedIds.size === 0) { toast("Chưa chọn ảnh nào"); return; }
    const groups = await api("/api/groups");
    state.groups = groups;
    renderPickGroupList();
    modalPickGroup.style.display = "flex";
  });

  function renderPickGroupList() {
    pickGroupList.innerHTML = "";
    if (state.groups.length === 0) {
      pickGroupList.innerHTML = `<div style="color:var(--text-dim);padding:8px 0">Chưa có nhóm nào.</div>`;
    }
    state.groups.forEach((g) => {
      const row = document.createElement("div");
      row.className = "pick-group-row";
      row.innerHTML = `<span>${escapeHtml(g.name)} <span class="count">(${g.count})</span></span><button>Thêm</button>`;
      row.querySelector("button").addEventListener("click", async () => {
        await api(`/api/groups/${g.id}/photos`, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ photo_ids: Array.from(state.selectedIds) }),
        });
        toast(`Đã thêm ${state.selectedIds.size} ảnh vào "${g.name}"`);
        modalPickGroup.style.display = "none";
        exitSelectionMode();
      });
      pickGroupList.appendChild(row);
    });
  }

  $("#btnPickGroupCancel").addEventListener("click", () => modalPickGroup.style.display = "none");
  $("#btnPickGroupNew").addEventListener("click", () => {
    modalPickGroup.style.display = "none";
    openNewGroupModal(async (g) => {
      await api(`/api/groups/${g.id}/photos`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ photo_ids: Array.from(state.selectedIds) }),
      });
      toast(`Đã thêm ${state.selectedIds.size} ảnh vào "${g.name}"`);
      exitSelectionMode();
    });
  });

  $("#btnRemoveFromGroup").addEventListener("click", async () => {
    if (state.selectedIds.size === 0 || !state.filterValue) return;
    if (!confirm(`Bỏ ${state.selectedIds.size} ảnh khỏi nhóm này?`)) return;
    await api(`/api/groups/${state.filterValue}/photos`, {
      method: "DELETE", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ photo_ids: Array.from(state.selectedIds) }),
    });
    toast("Đã bỏ khỏi nhóm");
    exitSelectionMode();
    loadPhotos(true);
  });

  function exitSelectionMode() {
    state.selectionMode = false;
    state.selectedIds.clear();
    grid.querySelectorAll(".thumb-item.selected").forEach((el) => el.classList.remove("selected"));
    updateSelectionBar();
  }

  // ---------- Xem thêm / cuộn ----------
  $("#btnLoadMore").addEventListener("click", () => {
    state.page += 1;
    loadPhotos(false);
  });

  // ---------- Quét lại thư viện ----------
  $("#btnScan").addEventListener("click", async () => {
    toast("Đang quét thư viện ảnh...");
    try {
      const stats = await api("/api/scan", { method: "POST" });
      let msg = `Xong: +${stats.added} mới, ${stats.updated} cập nhật, -${stats.removed} đã xóa`;
      if (stats.skipped_unsupported > 0) {
        msg += `. Bỏ qua ${stats.skipped_unsupported} ảnh (${stats.unsupported_exts.join(", ")}) vì thiếu thư viện RAW/HEIC - xem README.`;
      }
      toast(msg);
      loadPhotos(true);
    } catch (e) {
      toast("Lỗi quét: " + e.message);
    }
  });

  // ---------- Viewer / Slideshow ----------
  const viewer = $("#viewer");
  const viewerImage = $("#viewerImage");
  const viewerCaption = $("#viewerCaption");
  const btnDownload = $("#btnDownload");
  let viewerIndex = 0;
  let slideTimer = null;
  let playing = false;

  async function openViewer(idx) {
    viewerIndex = idx;
    viewer.style.display = "flex";
    document.body.style.overflow = "hidden";
    await showCurrent();
    await maybeLoadMoreIfNearEnd();
  }

  async function showCurrent() {
    const p = state.items[viewerIndex];
    if (!p) return;
    viewerImage.src = p.display_url;
    viewerCaption.textContent = `${p.filename}  •  ${p.taken_date || ""}`;
    btnDownload.href = p.original_url;
  }

  async function maybeLoadMoreIfNearEnd() {
    if (viewerIndex >= state.items.length - 5 && state.items.length < state.total) {
      state.page += 1;
      await loadPhotos(false);
    }
  }

  function closeViewer() {
    viewer.style.display = "none";
    document.body.style.overflow = "";
    stopSlideshow();
  }

  async function nextImage() {
    if (viewerIndex < state.items.length - 1) {
      viewerIndex += 1;
      await showCurrent();
      await maybeLoadMoreIfNearEnd();
    } else if (playing) {
      stopSlideshow(); // hết ảnh thì dừng lại
    }
  }

  function prevImage() {
    if (viewerIndex > 0) {
      viewerIndex -= 1;
      showCurrent();
    }
  }

  function startSlideshow() {
    playing = true;
    $("#btnPlayPause").textContent = "❚❚";
    const interval = parseInt($("#slideInterval").value, 10);
    slideTimer = setInterval(nextImage, interval);
  }

  function stopSlideshow() {
    playing = false;
    $("#btnPlayPause").textContent = "▶";
    clearInterval(slideTimer);
    slideTimer = null;
  }

  $("#btnPlayPause").addEventListener("click", () => {
    if (playing) stopSlideshow(); else startSlideshow();
  });

  $("#slideInterval").addEventListener("change", () => {
    if (playing) { stopSlideshow(); startSlideshow(); }
  });

  $("#btnViewerClose").addEventListener("click", closeViewer);
  $("#btnNext").addEventListener("click", () => { if (playing) stopSlideshow(); nextImage(); });
  $("#btnPrev").addEventListener("click", () => { if (playing) stopSlideshow(); prevImage(); });

  document.addEventListener("keydown", (e) => {
    if (viewer.style.display === "none") return;
    if (e.key === "ArrowRight") { if (playing) stopSlideshow(); nextImage(); }
    else if (e.key === "ArrowLeft") { if (playing) stopSlideshow(); prevImage(); }
    else if (e.key === "Escape") closeViewer();
    else if (e.key === " ") { e.preventDefault(); if (playing) stopSlideshow(); else startSlideshow(); }
  });

  // Vuốt trái/phải trên di động
  let touchStartX = null;
  const imgWrap = $(".viewer-image-wrap");
  imgWrap.addEventListener("touchstart", (e) => { touchStartX = e.touches[0].clientX; }, { passive: true });
  imgWrap.addEventListener("touchend", (e) => {
    if (touchStartX === null) return;
    const dx = e.changedTouches[0].clientX - touchStartX;
    if (Math.abs(dx) > 50) {
      if (playing) stopSlideshow();
      if (dx < 0) nextImage(); else prevImage();
    }
    touchStartX = null;
  }, { passive: true });

  // ---------- Khởi động ----------
  loadPhotos(true);
})();
