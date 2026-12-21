(() => {
  // Live dropdown autocomplete
  const input = document.querySelector("[data-live-input]");
  const clearBtn = document.querySelector("[data-clear-input]");
  const dropdown = document.querySelector("[data-suggest-dropdown]");

  if (clearBtn && input) {
    clearBtn.addEventListener("click", () => {
      input.value = "";
      input.focus();
      if (dropdown) dropdown.classList.remove("open");
    });
  }

  if (input && dropdown) {
    let timer = null;
    input.addEventListener("input", () => {
      const q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) {
        dropdown.classList.remove("open");
        dropdown.innerHTML = "";
        return;
      }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/movies?q=${encodeURIComponent(q)}&limit=8`);
          if (!res.ok) return;
          const items = await res.json();
          if (!items.length) {
            dropdown.innerHTML = `<div class="suggest-row"><small>Không tìm thấy phim phù hợp</small></div>`;
            dropdown.classList.add("open");
            return;
          }
          dropdown.innerHTML = items.map((m) => `
            <a class="suggest-row" href="/recommendations/${m.movie_id}">
              <div>
                <strong>${m.title}</strong>
                <small>${(m.genres || "").replaceAll("|", " · ")}</small>
              </div>
              <span class="suggest-rating">★ ${Number(m.average_rating).toFixed(2)}</span>
            </a>
          `).join("");
          dropdown.classList.add("open");
        } catch (_) {}
      }, 180);
    });

    document.addEventListener("click", (e) => {
      if (!dropdown.contains(e.target) && e.target !== input) {
        dropdown.classList.remove("open");
      }
    });
  }

  // Copy link
  document.querySelectorAll("[data-copy-link]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(window.location.href);
        const old = btn.textContent;
        btn.textContent = "✓ Đã sao chép link";
        setTimeout(() => (btn.textContent = old), 1600);
      } catch (_) {}
    });
  });

  // View tabs on recommendations page (Cards vs Network Map)
  const cardsView = document.querySelector("[data-view-cards]");
  const graphView = document.querySelector("[data-view-graph]");
  const tabButtons = document.querySelectorAll("[data-rec-tab]");
  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const mode = btn.dataset.recTab;
      if (cardsView) cardsView.style.display = mode === "cards" ? "" : "none";
      if (graphView) graphView.style.display = mode === "graph" ? "" : "none";
      if (mode === "graph") drawSimilarityGraph();
    });
  });

  function drawSimilarityGraph() {
    const canvas = document.getElementById("networkCanvas");
    const listEl = document.querySelector("[data-rec-list]");
    if (!canvas || !listEl) return;
    const ctx = canvas.getContext("2d");
    const cards = Array.from(listEl.querySelectorAll("[data-movie-card]")).slice(0, 12);
    const w = canvas.width = canvas.parentElement.clientWidth - 20;
    const h = canvas.height = 420;
    ctx.clearRect(0, 0, w, h);

    const cx = w / 2;
    const cy = h / 2;
    const radius = Math.min(w, h) * 0.36;

    cards.forEach((card, idx) => {
      const angle = (idx / cards.length) * Math.PI * 2 - Math.PI / 2;
      const x = cx + Math.cos(angle) * radius;
      const y = cy + Math.sin(angle) * radius;
      const sim = Math.max(0.1, Number(card.dataset.similarity || 0.2));

      ctx.strokeStyle = `rgba(245, 158, 11, ${Math.min(0.9, sim + 0.2)})`;
      ctx.lineWidth = 1.5 + sim * 3;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(x, y);
      ctx.stroke();

      ctx.fillStyle = "#171b26";
      ctx.beginPath();
      ctx.arc(x, y, 18, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#f59e0b";
      ctx.lineWidth = 1.5;
      ctx.stroke();

      ctx.fillStyle = "#fbbf24";
      ctx.font = "bold 11px Inter, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(`#${card.dataset.rank}`, x, y);

      ctx.fillStyle = "#e5e7eb";
      ctx.font = "11px Inter, sans-serif";
      const label = (card.dataset.title || "").slice(0, 22);
      ctx.fillText(label, x, y + 30);
    });

    ctx.fillStyle = "#f59e0b";
    ctx.beginPath();
    ctx.arc(cx, cy, 32, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#0b0d12";
    ctx.font = "bold 12px Inter, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("GỐC", cx, cy);
  }

  // DNA Compare Modal
  const modal = document.querySelector("[data-dna-modal]");
  const modalBody = document.querySelector("[data-dna-body]");
  const listEl = document.querySelector("[data-rec-list]");
  const srcTitle = listEl ? listEl.dataset.sourceTitle : "";
  const srcGenres = listEl ? (listEl.dataset.sourceGenres || "").split("|").filter(Boolean) : [];

  document.querySelectorAll("[data-dna-btn]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const card = btn.closest("[data-movie-card]");
      if (!card || !modal || !modalBody) return;
      const tGenres = (card.dataset.genres || "").split("|").filter(Boolean);
      const overlap = tGenres.filter((g) => srcGenres.includes(g));
      modalBody.innerHTML = `
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:14px">
          <div class="kpi-card"><span>Phim gốc</span><strong style="color:#fff;font-size:1rem">${srcTitle}</strong></div>
          <div class="kpi-card"><span>Phim gợi ý #${card.dataset.rank}</span><strong style="color:#fff;font-size:1rem">${card.dataset.title}</strong></div>
        </div>
        <div class="kpi-grid" style="grid-template-columns:repeat(3,1fr)">
          <div class="kpi-card"><span>Độ tương đồng</span><strong>${Number(card.dataset.similarity).toFixed(3)}</strong></div>
          <div class="kpi-card"><span>Người chung</span><strong>${card.dataset.common}</strong></div>
          <div class="kpi-card"><span>Thể loại trùng</span><strong>${overlap.length ? overlap.join(", ") : "Ít"}</strong></div>
        </div>
      `;
      modal.classList.add("open");
    });
  });

  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal || e.target.closest("[data-close-dna]")) {
        modal.classList.remove("open");
      }
    });
  }

  // Blend AI client calculator
  const blendBtn = document.querySelector("[data-run-blend]");
  const blendOut = document.querySelector("[data-blend-output]");
  if (blendBtn && blendOut) {
    blendBtn.addEventListener("click", async () => {
      const checked = Array.from(document.querySelectorAll("[data-blend-movie]:checked"));
      if (!checked.length) {
        blendOut.innerHTML = `<div class="panel-box">Hãy chọn ít nhất 1 phim để trộn gu.</div>`;
        return;
      }
      blendOut.innerHTML = `<div class="panel-box">Đang tổng hợp gợi ý từ ${checked.length} phim...</div>`;
      const scoreMap = new Map();
      for (const el of checked) {
        const id = el.value;
        const res = await fetch(`/api/movies/${id}/similar?limit=15`);
        if (!res.ok) continue;
        const data = await res.json();
        for (const r of data.recommendations || []) {
          const prev = scoreMap.get(r.movie_id) || { ...r, totalSim: 0, hits: 0 };
          prev.totalSim += Number(r.similarity || 0);
          prev.hits += 1;
          scoreMap.set(r.movie_id, prev);
        }
      }
      const selectedIds = new Set(checked.map((c) => Number(c.value)));
      const merged = Array.from(scoreMap.values())
        .filter((x) => !selectedIds.has(x.movie_id))
        .sort((a, b) => (b.totalSim * (1 + 0.15 * b.hits)) - (a.totalSim * (1 + 0.15 * a.hits)))
        .slice(0, 12);

      blendOut.innerHTML = `
        <div class="section-bar"><h2>Kết quả Trộn gu AI</h2><span class="count-badge">${merged.length} phim</span></div>
        <div class="poster-grid">
          ${merged.map((m, i) => `
            <a class="poster-card" href="/recommendations/${m.movie_id}">
              <div class="poster-art">
                <div class="poster-top"><span class="tag-rank">#${i + 1}</span><span class="tag-rating">★ ${Number(m.average_rating).toFixed(2)}</span></div>
              </div>
              <div class="poster-body">
                <h3>${m.title}</h3>
                <div class="poster-genres">${(m.genres || "").replaceAll("|", ", ")}</div>
                <div class="poster-foot"><span>Khớp ${m.hits}/${checked.length} phim</span><span>Tổng ${m.totalSim.toFixed(2)}</span></div>
              </div>
            </a>
          `).join("")}
        </div>
      `;
    });
  }
})();
