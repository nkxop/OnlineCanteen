document.querySelector("#success")?.showModal();
const historyPage = document.querySelector(".history");
const token = historyPage.dataset.completed;
if (token) {
    const key = "mtuci-cart-" + historyPage.dataset.owner;
    try {
        const saved = JSON.parse(localStorage.getItem(key));
        if (saved && saved.pending === token) localStorage.removeItem(key);
    } catch {
        // История заказов доступна и при отключённом хранилище браузера.
    }
}

document.querySelectorAll(".cancel-order").forEach(form => {
    form.addEventListener("submit", event => {
        if (!window.confirm("Отменить заказ и оформить учебный возврат?")) event.preventDefault();
    });
});
