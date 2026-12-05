const form = document.querySelector("#checkout");
const currentCanteen = form.elements.canteen.value;
const cartKey = "mtuci-cart-" + form.dataset.owner;
const guestKey = "mtuci-cart-guest";
const emptyCart = () => ({ canteen: currentCanteen, items: {}, takeaway: false, comment: "", slot: "" });

function readCart(key) {
    try {
        const saved = JSON.parse(localStorage.getItem(key));
        if (saved && typeof saved.items === "object" && saved.items !== null) return saved;
    } catch {
        // Например, браузер запретил хранение данных сайта.
    }
    return null;
}

let cart = readCart(cartKey);
if (form.dataset.owner !== "guest") {
    const guest = readCart(guestKey);
    if (guest && Object.keys(guest.items).length) {
        const replace = !cart || !Object.keys(cart.items).length ||
            window.confirm("Перенести выбранные до входа блюда в корзину аккаунта? Текущая корзина будет заменена.");
        if (replace) cart = guest;
        try {
            if (replace) localStorage.setItem(cartKey, JSON.stringify(cart));
            localStorage.removeItem(guestKey);
        } catch { /* При запрете записи используем корзину в памяти. */ }
    }
}
if (!cart) cart = emptyCart();

function saveCart() {
    try { localStorage.setItem(cartKey, JSON.stringify(cart)); }
    catch { /* Заказ можно оформить и без сохранения корзины при перезагрузке. */ }
}

const cards = new Map();
document.querySelectorAll(".dish-card").forEach(card => {
    cards.set(card.dataset.id, {
        element: card,
        name: card.querySelector("h4").textContent,
        price: Number(card.dataset.price),
        stock: Math.min(99, Number(card.dataset.stock)),
    });
});
const sameCanteen = () => cart.canteen === currentCanteen;

if (sameCanteen()) {
    // С момента последнего визита кухня могла изменить остатки или убрать блюдо.
    for (const [id, quantity] of Object.entries(cart.items)) {
        const stock = cards.get(id)?.stock || 0;
        if (!stock || !Number.isInteger(quantity) || quantity < 1) delete cart.items[id];
        else cart.items[id] = Math.min(quantity, stock);
    }
    form.elements.takeaway.checked = Boolean(cart.takeaway);
    form.elements.comment.value = cart.comment || "";
    if (Array.from(form.elements.slot.options).some(option => option.value === cart.slot)) {
        form.elements.slot.value = cart.slot;
    }
    saveCart();
}

function changeQuantity(id, delta) {
    if (!sameCanteen()) {
        if (Object.keys(cart.items).length && !window.confirm("Очистить корзину другой столовой и начать новый заказ?")) return;
        cart = emptyCart();
    }
    const quantity = Math.min(cards.get(id).stock, (cart.items[id] || 0) + delta);
    if (quantity > 0) cart.items[id] = quantity;
    else delete cart.items[id];
    delete cart.pending;
    saveCart();
    renderCart();
}

function quantityButton(label, symbol, onClick, disabled) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "step";
    button.setAttribute("aria-label", label);
    button.textContent = symbol;
    button.disabled = disabled;
    button.addEventListener("click", onClick);
    return button;
}

function renderCart() {
    const items = sameCanteen() ? cart.items : {};
    const lines = document.querySelector("#cart-lines");
    lines.replaceChildren();
    let subtotal = 0;
    for (const [id, dish] of cards) {
        const quantity = items[id] || 0;
        const pick = dish.element.querySelector(".pick");
        dish.element.classList.toggle("selected", quantity > 0);
        pick.setAttribute("aria-pressed", String(quantity > 0));
        if (!dish.stock) continue;
        pick.textContent = quantity ? "✓ В заказе" : "+ Выбрать";
        if (!quantity) continue;
        subtotal += quantity * dish.price;
        const row = document.createElement("li");
        const name = document.createElement("span");
        name.textContent = dish.name;
        const controls = document.createElement("span");
        controls.className = "steps";
        controls.append(
            quantityButton("Убрать порцию: " + dish.name, "−", () => changeQuantity(id, -1), false),
            String(quantity),
            quantityButton("Добавить порцию: " + dish.name, "+", () => changeQuantity(id, 1), quantity >= dish.stock)
        );
        row.append(name, controls);
        lines.append(row);
    }
    const hasItems = Object.keys(items).length > 0;
    const empty = document.querySelector("#empty-cart");
    empty.hidden = hasItems;
    empty.textContent = "Выберите блюдо из меню, чтобы добавить его в заказ.";
    if (!sameCanteen() && Object.keys(cart.items).length) {
        const link = document.createElement("a");
        link.href = "/?canteen=" + encodeURIComponent(cart.canteen) + "#order";
        link.textContent = "Вернуться к корзине другой столовой";
        empty.replaceChildren(link);
    }
    const total = subtotal + (hasItems && form.elements.takeaway.checked ? 15 : 0);
    document.querySelector("#total").textContent = total.toLocaleString("ru-RU") + " ₽";
    form.elements.cart.value = JSON.stringify(items);
    if (form.querySelector("#pay")) form.querySelector("#pay").disabled = !hasItems || !form.elements.slot.value;
}

for (const [id, dish] of cards) {
    dish.element.querySelector(".pick").addEventListener("click", () => {
        const quantity = sameCanteen() ? (cart.items[id] || 0) : 0;
        changeQuantity(id, quantity ? -quantity : 1);
    });
}
form.addEventListener("input", () => {
    if (sameCanteen()) {
        cart.takeaway = form.elements.takeaway.checked;
        cart.comment = form.elements.comment.value;
        cart.slot = form.elements.slot.value;
        saveCart();
    }
    renderCart();
});
form.addEventListener("submit", () => {
    cart.pending = form.elements.token.value;
    saveCart();
    form.querySelector("#pay").disabled = true;
});
renderCart();

const building = document.querySelector("#building-picker");
const canteen = document.querySelector("#canteen-picker");
const options = Array.from(canteen.options);
function filterCanteens() {
    for (const option of options) {
        option.hidden = option.dataset.building !== building.value;
        option.disabled = option.hidden;
    }
}
filterCanteens();

function changeLocation() {
    if (canteen.value !== cart.canteen && Object.keys(cart.items).length) {
        if (!window.confirm("При смене столовой корзина очистится. Продолжить?")) {
            canteen.value = currentCanteen;
            building.value = options.find(option => option.value === currentCanteen).dataset.building;
            filterCanteens();
            return;
        }
        cart = emptyCart();
        cart.canteen = canteen.value;
        saveCart();
    }
    document.querySelector("#location-form").submit();
}
building.addEventListener("change", () => {
    filterCanteens();
    canteen.value = options.find(option => !option.disabled).value;
    changeLocation();
});
canteen.addEventListener("change", changeLocation);
document.querySelectorAll("[data-filter]").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll("[data-filter]").forEach(filter => {
            filter.setAttribute("aria-pressed", String(filter === button));
        });
        document.querySelectorAll("[data-category]").forEach(section => {
            section.hidden = button.dataset.filter !== "all" && section.dataset.category !== button.dataset.filter;
        });
    });
});
window.addEventListener("pageshow", event => {
    if (event.persisted) window.location.reload();
});
