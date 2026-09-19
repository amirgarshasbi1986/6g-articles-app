(function () {
  const canvas = document.getElementById("mesh-bg");
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (canvas && canvas.getContext && !reduceMotion) {
    const ctx = canvas.getContext("2d");
    const nodes = [];
    const N = 42;
    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    function init() {
      nodes.length = 0;
      for (let i = 0; i < N; i++) {
        nodes.push({
          x: Math.random() * canvas.width,
          y: Math.random() * canvas.height,
          vx: (Math.random() - 0.5) * 0.35,
          vy: (Math.random() - 0.5) * 0.35,
        });
      }
    }
    function tick() {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.strokeStyle = "rgba(94,234,212,0.18)";
      ctx.fillStyle = "rgba(125,211,252,0.55)";
      for (const n of nodes) {
        n.x += n.vx;
        n.y += n.vy;
        if (n.x < 0 || n.x > canvas.width) n.vx *= -1;
        if (n.y < 0 || n.y > canvas.height) n.vy *= -1;
        ctx.beginPath();
        ctx.arc(n.x, n.y, 1.6, 0, Math.PI * 2);
        ctx.fill();
      }
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const dx = nodes[i].x - nodes[j].x;
          const dy = nodes[i].y - nodes[j].y;
          const d = Math.hypot(dx, dy);
          if (d < 140) {
            ctx.globalAlpha = 1 - d / 140;
            ctx.beginPath();
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.stroke();
            ctx.globalAlpha = 1;
          }
        }
      }
      requestAnimationFrame(tick);
    }
    resize();
    init();
    tick();
    window.addEventListener("resize", () => {
      resize();
      init();
    });
  }

  async function postJson(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return res.json();
  }

  window.incrementArticleClick = async function (event, title, href) {
    try {
      await postJson("/api/increment_article_click", { title });
    } catch (_err) {
      /* still open the paper */
    }
    if (event && event.metaKey) return;
  };

  window.toggleLike = async function (type, id, btn) {
    const data = await postJson("/api/toggle_like", { type, id });
    if (btn) {
      btn.classList.toggle("on", !!data.liked);
      const count = btn.querySelector(".like-count");
      if (count && (data.like_count != null || data.likes != null)) {
        count.textContent = data.like_count != null ? data.like_count : data.likes;
      }
    }
  };

  window.voteMedia = async function (type, id, value, btn) {
    const data = await postJson("/api/vote", { type, id, value });
    applyVote(btn && btn.closest(".media-stats, .article-actions, .card"), data);
  };

  function applyVote(wrap, data) {
    if (!wrap) return;
    const likes = data.like_count != null ? data.like_count : data.likes;
    const dislikes = data.dislike_count != null ? data.dislike_count : data.dislikes;
    const mine = data.my_vote != null ? data.my_vote : data.user_vote;
    const up = wrap.querySelector(".like-count");
    const down = wrap.querySelector(".dislike-count");
    if (up && likes != null) up.textContent = likes;
    if (down && dislikes != null) down.textContent = dislikes;
    wrap.querySelectorAll(".vote-btn").forEach((b) => b.classList.remove("on"));
    if (mine === 1) wrap.querySelector('.vote-btn[data-value="1"]')?.classList.add("on");
    if (mine === -1) wrap.querySelector('.vote-btn[data-value="-1"]')?.classList.add("on");
  }

  document.addEventListener("click", async (event) => {
    const btn = event.target.closest(".vote-btn");
    if (!btn) return;
    const type = btn.dataset.type;
    const id = btn.dataset.id;
    const value = parseInt(btn.dataset.value || "1", 10);
    if (!type || !id) return;
    event.preventDefault();
    const data = await postJson("/api/vote", { type, id, value });
    applyVote(btn.closest(".media-stats, .article-actions, .card"), data);
  });

  window.incrementPlay = async function (type, id, el) {
    if (el && el.dataset.logged) return;
    if (el) el.dataset.logged = "1";
    const data = await postJson("/api/increment_play", { type, id });
    const wrap = el && (el.closest(".card, .player, .col-lg-8, body") || document);
    const countEl = wrap && wrap.querySelector(".play-count");
    const n = data.play_count != null ? data.play_count : data.count;
    if (countEl && n != null) countEl.textContent = n;
  };

  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const sel = btn.getAttribute("data-copy");
      const node = document.querySelector(sel);
      if (!node) return;
      await navigator.clipboard.writeText(node.innerText);
      btn.textContent = "Copied";
    });
  });
})();
