(() => {
  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {
    tg.ready(); tg.expand();
    try { tg.setHeaderColor("#090909"); tg.setBackgroundColor("#090909"); } catch (_) {}
    const user = tg.initDataUnsafe && tg.initDataUnsafe.user;
    if (user && user.first_name) document.getElementById("welcomeTitle").textContent = "Welcome, " + user.first_name + ".";
  }
  const links = Array.from(document.querySelectorAll(".nav-link"));
  const sections = links.map(link => document.querySelector(link.getAttribute("href"))).filter(Boolean);
  const updateActive = () => {
    let current = "home";
    for (const section of sections) if (section.getBoundingClientRect().top <= 150) current = section.id;
    links.forEach(link => link.classList.toggle("active", link.getAttribute("href") === "#" + current));
  };
  window.addEventListener("scroll", updateActive, { passive: true });
  links.forEach(link => link.addEventListener("click", () => {
    links.forEach(item => item.classList.remove("active")); link.classList.add("active");
  }));
  document.getElementById("profileButton").addEventListener("click", () => {
    const message = "Your member profile will appear here when the secure account connection is added.";
    if (tg && tg.showAlert) tg.showAlert(message); else window.alert(message);
  });
  updateActive();
})();
