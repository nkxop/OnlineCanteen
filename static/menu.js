const form = document.querySelector("#checkout");
const drawer = document.querySelector("#order");
const payment = document.querySelector("#payment");
const offers = JSON.parse(document.querySelector("#offers-data").textContent);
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
    form.elements.pickup.value = cart.takeaway ? "away" : "hall";
    form.elements.recipient.value = cart.recipient || "";
    form.elements.comment.value = cart.comment || "";
    const saved = typeof cart.slot === "string" ? cart.slot : "";
    const day = saved.slice(0, 10);
    if (Array.from(form.elements.day.options).some(option => option.value === day)) {
        form.elements.day.value = day;
        form.elements.slot.value = saved.slice(11, 16);
    }
    saveCart();
}

function prepareCart() {
    if (!sameCanteen()) {
        if (Object.keys(cart.items).length && !window.confirm("Очистить корзину другой столовой и начать новый заказ?")) return false;
        cart = emptyCart();
    }
    return true;
}

function changeQuantity(id, delta) {
    if (!prepareCart()) return;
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

function counter(id, dish, quantity) {
    const controls = document.createElement("span");
    controls.className = "steps";
    controls.append(
        quantityButton("Убрать порцию: " + dish.name, "−", () => changeQuantity(id, -1), false),
        String(quantity),
        quantityButton("Добавить порцию: " + dish.name, "+", () => changeQuantity(id, 1), quantity >= dish.stock)
    );
    return controls;
}

function renderCart() {
    const items = sameCanteen() ? cart.items : {};
    const lines = document.querySelector("#cart-lines");
    lines.replaceChildren();
    let subtotal = 0;
    let count = 0;
    for (const [id, dish] of cards) {
        const quantity = items[id] || 0;
        const pick = dish.element.querySelector(".pick");
        const controls = dish.element.querySelector(".card-controls");
        dish.element.classList.toggle("selected", quantity > 0);
        pick.hidden = quantity > 0;
        controls.hidden = !quantity;
        if (!quantity) continue;
        controls.replaceChildren(counter(id, dish, quantity));
        count += quantity;
        subtotal += quantity * dish.price;
        const row = document.createElement("li");
        const name = document.createElement("span");
        name.textContent = dish.name + " · " + quantity * dish.price + " ₽";
        row.append(name, counter(id, dish, quantity));
        lines.append(row);
    }
    const empty = document.querySelector("#empty-cart");
    empty.hidden = count > 0;
    empty.textContent = "Выберите блюдо из меню, чтобы добавить его в заказ.";
    if (!sameCanteen() && Object.keys(cart.items).length) {
        const link = document.createElement("a");
        link.href = "/?canteen=" + encodeURIComponent(cart.canteen) + "#order";
        link.textContent = "Вернуться к корзине другой столовой";
        empty.replaceChildren(link);
    }
    let saving = 0;
    offers.forEach((offer, index) => {
        const sets = Math.min(...offer.ids.map(id => items[id] || 0));
        saving += offer.discount * sets;
        const add = document.querySelector('[data-offer="' + index + '"]');
        add.disabled = offer.ids.some(id => (items[id] || 0) >= cards.get(id).stock);
        add.textContent = add.disabled ? "Недостаточно порций" : "Добавить набор в корзину";
    });
    const discount = document.querySelector("#saving");
    discount.hidden = !saving;
    discount.textContent = "Скидка за набор −" + saving + " ₽";
    const takeaway = form.elements.pickup.value === "away";
    form.elements.takeaway.value = takeaway ? "on" : "";
    const total = subtotal - saving + (count && takeaway ? Number(form.dataset.fee) : 0);
    form.elements.expected.value = total;
    form.elements.cart.value = JSON.stringify(items);
    document.querySelector("#count").textContent = count;
    document.querySelector("#clear").hidden = !count;
    document.querySelector(".mobile-cart").hidden = !count;
    document.querySelector("#mobile-count").textContent = "Корзина (" + count + ")";
    document.querySelectorAll("#total, #mobile-total, #pay-total").forEach(el => {
        el.textContent = total.toLocaleString("ru-RU") + " ₽";
    });
    if (payment) document.querySelector("#pay").disabled = !count;
}

for (const [id, dish] of cards) {
    dish.element.querySelector(".pick").addEventListener("click", () => changeQuantity(id, 1));
}
document.querySelectorAll("[data-open]").forEach(button => {
    button.addEventListener("click", () => document.getElementById(button.dataset.open).showModal());
});
document.querySelectorAll("dialog").forEach(dialog => {
    dialog.querySelector(".close").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const box = dialog.getBoundingClientRect();
        if (event.clientX < box.left || event.clientX > box.right ||
            event.clientY < box.top || event.clientY > box.bottom) dialog.close();
    });
});
document.querySelectorAll("[data-offer]").forEach(button => {
    button.addEventListener("click", () => {
        if (!prepareCart()) return;
        const offer = offers[button.dataset.offer];
        for (const id of offer.ids) cart.items[id] = (cart.items[id] || 0) + 1;
        delete cart.pending;
        saveCart();
        renderCart();
        document.querySelector("#promos").close();
        drawer.showModal();
    });
});
document.querySelector("#clear").addEventListener("click", () => {
    cart = emptyCart();
    form.reset();
    saveCart();
    renderCart();
});
form.addEventListener("input", () => {
    if (!sameCanteen()) return;
    cart.takeaway = form.elements.pickup.value === "away";
    cart.comment = form.elements.comment.value;
    cart.slot = form.elements.day.value + "T" + form.elements.slot.value;
    cart.recipient = form.elements.recipient.value;
    saveCart();
    renderCart();
});

if (payment) {
    const number = document.querySelector("#number");
    const expiry = document.querySelector("#expiry");
    const code = document.querySelector("#code");
    const digits = input => input.value.replace(/[^0-9]/g, "");
    number.oninput = () => number.value = digits(number).slice(0, 16).replace(/(....)(?=.)/g, "$1 ");
    expiry.oninput = () => expiry.value = digits(expiry).slice(0, 4).replace(/^(..)(.)/, "$1/$2");
    code.oninput = () => code.value = digits(code).slice(0, 3);
    document.querySelector("#demo-card").onclick = () => {
        number.value = "0000 0000 0000 0000";
        expiry.value = "12/30";
        code.value = "000";
    };
    function showMethod() {
        const card = form.elements.method.value === "card";
        document.querySelector("#card").hidden = !card;
        document.querySelector("#sbp").hidden = card;
    }
    payment.addEventListener("change", showMethod);
    function validateTime() {
        const time = form.elements.slot;
        const pickup = Date.parse(form.elements.day.value + "T" + time.value + ":00+03:00");
        time.setCustomValidity(pickup <= Date.now() ? "Укажите будущее время по Москве." : "");
    }
    form.elements.day.addEventListener("input", validateTime);
    form.elements.slot.addEventListener("input", validateTime);
    form.addEventListener("reset", () => form.elements.slot.setCustomValidity(""));
    function review() {
        validateTime();
        if (!form.reportValidity() || document.querySelector("#pay").disabled) return;
        showMethod();
        payment.showModal();
    }
    document.querySelector("#pay").onclick = review;
    payment.addEventListener("close", () => {
        number.value = expiry.value = code.value = "";
    });
    form.addEventListener("submit", event => {
        if (!payment.open) {
            event.preventDefault();
            review();
            return;
        }
        if (form.elements.method.value === "card" &&
            (digits(number).length !== 16 || !/^(0[1-9]|1[0-2])[/][0-9]{2}$/.test(expiry.value) || digits(code).length !== 3)) {
            event.preventDefault();
            window.alert("Нажмите «Заполнить учебными данными» или проверьте формат полей.");
            return;
        }
        cart.pending = form.elements.token.value;
        saveCart();
        document.querySelector("#confirm").disabled = true;
    });
} else {
    form.addEventListener("submit", event => event.preventDefault());
}
renderCart();
if (location.hash === "#order") drawer.showModal();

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
