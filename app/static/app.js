(() => {
  // 1. Live Search Suggestions on Home Page
  const searchInput = document.querySelector("[data-live-search]");
  const suggestBox = document.querySelector("[data-suggest-box]");

  if (searchInput && suggestBox) {
    let timer = null;
    searchInput.addEventListener("input", () => {
      const q = searchInput.value.trim();
      clearTimeout(timer);
      if (q.length < 2) {
        suggestBox.innerHTML = "";
        suggestBox.classList.remove("open");
        return;
      }
      timer = setTimeout(async () => {
        try {
          const res = await fetch(`/api/movies?q=${encodeURIComponent(q)}&limit=6`);
          if (!res.ok) return;
          const items = await res.json();
          if (!items.length) {
            suggestBox.innerHTML = `<div class="suggest-empty">Không tìm thấy phim phù hợp</div>`;
            suggestBox.classList.add("open");
            return;
          }
          suggestBox.innerHTML = items
            .map(
              (m) => `
              <a class="suggest-item" href="/recommendations/${m.movie_id}">
                <span class="suggest-title">${m.title}</span>
                <span class="suggest-meta">★ ${Number(m.average_rating).toFixed(2)} · ${m.rating_count} lượt</span>
              </a>`
            )
            .join("");
          suggestBox.classList.add("open");
        } catch (_) {}
      }, 180);
    });

    document.addEventListener("click", (e) => {
      if (!suggestBox.contains(e.target) && e.target !== searchInput) {
        suggestBox.classList.remove("open");
      }
    });
  }

  // 2. Quick Copy Link
  document.querySelectorAll("[data-copy-url]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(window.location.href);
        const orig = btn.textContent;
        btn.textContent = "✓ Đã sao chép link";
        setTimeout(() => (btn.textContent = orig), 1600);
      } catch (_) {}
    });
  });

  // 3. Filter, Sort, View Toggle & Chart on Recommendations Page
  const recContainer = document.querySelector("[data-rec-list]");
  if (!recContainer) return;

  const cards = Array.from(recContainer.querySelectorAll("[data-movie-card]"));
  const genreButtons = document.querySelectorAll("[data-genre-filter]");
  const sortSelect = document.querySelector("[data-sort-select]");
  const minSimInput = document.querySelector("[data-min-sim]");
  const minSimValue = document.querySelector("[data-min-sim-value]");
  const viewButtons = document.querySelectorAll("[data-view-toggle]");
  const visibleCount = document.querySelector("[data-visible-count]");

  let activeGenre = "ALL";

  const applyFilters = () => {
    const minSim = minSimInput ? parseFloat(minSimInput.value) : 0;
    if (minSimValue) minSimValue.textContent = minSim.toFixed(2);

    let shown = 0;
    cards.forEach((card) => {
      const genres = (card.dataset.genres || "").split("|");
      const sim = parseFloat(card.dataset.similarity || "0");
      const matchGenre = activeGenre === "ALL" || genres.includes(activeGenre);
      const matchSim = sim >= minSim;
      const show = matchGenre && matchSim;
      card.style.display = show ? "" : "none";
      if (show) shown += 1;
    });

    if (visibleCount) visibleCount.textContent = `${shown} / ${cards.length} gợi ý`;
  };

  const applySort = () => {
    const mode = sortSelect ? sortSelect.value : "rank";
    const sorted = [...cards].sort((a, b) => {
      if (mode === "similarity") return parseFloat(b.dataset.similarity) - parseFloat(a.dataset.similarity);
      if (mode === "rating") return parseFloat(b.dataset.rating) - parseFloat(a.dataset.rating);
      if (mode === "count") return parseInt(b.dataset.count, 10) - parseInt(a.dataset.count, 10);
      return parseInt(a.dataset.rank, 10) - parseInt(b.dataset.rank, 10);
    });
    sorted.forEach((el) => recContainer.appendChild(el));
  };

  genreButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      genreButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      activeGenre = btn.dataset.genreFilter;
      applyFilters();
    });
  });

  if (sortSelect) sortSelect.addEventListener("change", applySort);
  if (minSimInput) minSimInput.addEventListener("input", applyFilters);

  viewButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      viewButtons.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const view = btn.dataset.viewToggle;
      recContainer.classList.toggle("list-view", view === "list");
    });
  });

  // 4. Compare Modal
  const modal = document.querySelector("[data-compare-modal]");
  const modalBody = document.querySelector("[data-compare-body]");
  const sourceTitle = recContainer.dataset.sourceTitle || "";
  const sourceGenres = (recContainer.dataset.sourceGenres || "").split("|").filter(Boolean);

  document.querySelectorAll("[data-compare-btn]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      const card = btn.closest("[data-movie-card]");
      if (!card || !modal || !modalBody) return;

      const tGenres = (card.dataset.genres || "").split("|").filter(Boolean);
      const commonGenres = tGenres.filter((g) => sourceGenres.includes(g));
      modalBody.innerHTML = `
        <div class="compare-grid">
          <div class="compare-col">
            <p class="eyebrow">Phim gốc</p>
            <h3>${sourceTitle}</h3>
            <p class="section-meta">${sourceGenres.join(", ") || "Không rõ thể loại"}</p>
          </div>
          <div class="compare-col">
            <p class="eyebrow">Phim gợi ý #${card.dataset.rank}</p>
            <h3>${card.dataset.title}</h3>
            <p class="section-meta">${tGenres.join(", ") || "Không rõ thể loại"}</p>
          </div>
        </div>
        <div class="compare-stats">
          <div class="mini-stat"><span>Độ tương đồng</span><strong>${Number(card.dataset.similarity).toFixed(3)}</strong></div>
          <div class="mini-stat"><span>Người chung</span><strong>${card.dataset.common}</strong></div>
          <div class="mini-stat"><span>Điểm TB</span><strong>★ ${Number(card.dataset.rating).toFixed(2)}/5</strong></div>
          <div class="mini-stat"><span>Thể loại trùng</span><strong>${commonGenres.length ? commonGenres.join(", ") : "Không"}</strong></div>
        </div>
      `;
      modal.classList.add("open");
    });
  });

  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal || e.target.closest("[data-close-modal]")) {
        modal.classList.remove("open");
      }
    });
  }

  // 5. Similarity Distribution Chart (if Chart.js loaded)
  const canvas = document.getElementById("simChart");
  if (canvas && window.Chart && cards.length) {
    const topCards = cards.slice(0, 10);
    const labels = topCards.map((c) => `#${c.dataset.rank}`);
    const values = topCards.map((c) => Number(c.dataset.similarity));
    new window.Chart(canvas, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Độ tương đồng (Top 10)",
            data: values,
            backgroundColor: "rgba(124, 108, 255, 0.72)",
            borderColor: "#22d3ee",
            borderWidth: 1,
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: "#9aa4b8" }, grid: { color: "rgba(255,255,255,0.05)" } },
          y: {
            beginAtZero: true,
            max: 1,
            ticks: { color: "#9aa4b8" },
            grid: { color: "rgba(255,255,255,0.07)" },
          },
        },
      },
    });
  }
})();