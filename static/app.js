document.addEventListener("DOMContentLoaded", () => {
  const navbar = document.querySelector(".navbar");
  const onScroll = () => {
    if (!navbar) return;
    navbar.classList.toggle("scrolled", window.scrollY > 40);
  };
  onScroll();
  window.addEventListener("scroll", onScroll);

  document.addEventListener("click", (event) => {
    const btn = event.target.closest(".like-btn");
    if (!btn) return;
    fetch("/api/toggle_like", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ type: btn.dataset.type, id: btn.dataset.id }),
    })
      .then((r) => r.json())
      .then((data) => {
        const icon = btn.querySelector("i");
        if (icon) {
          icon.classList.toggle("fas", data.liked);
          icon.classList.toggle("far", !data.liked);
        }
        const count = btn.querySelector(".like-count");
        if (count) count.textContent = data.total;
      })
      .catch(() => {});
  });

  document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
      const target = document.querySelector(button.dataset.copy);
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.innerText);
        button.textContent = "Copied";
        setTimeout(() => (button.textContent = "Copy prompt"), 1600);
      } catch (err) {
        console.error(err);
      }
    });
  });
});

function incrementPlay(type, id) {
  fetch("/api/increment_play", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ type, id }),
  }).catch(() => {});
}

function incrementArticleClick(event, title, url) {
  event.preventDefault();
  fetch("/api/increment_article_click", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  })
    .then((r) => r.json())
    .then((data) => {
      const holder = event.target.closest(".card, .article-actions");
      const count = holder ? holder.querySelector(".click-count") : null;
      if (count) count.textContent = data.count;
      window.open(url, "_blank");
    })
    .catch(() => window.open(url, "_blank"));
}
