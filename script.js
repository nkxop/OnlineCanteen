document.addEventListener('DOMContentLoaded', () => {
    // Состояние корзины: { id: { name, price, qty } }
    const cart = {};

    const dishCards = document.querySelectorAll('.dish-card');
    const cartItemsContainer = document.getElementById('cart-items');
    const totalPriceEl = document.getElementById('total-price');
    const btnToPay = document.getElementById('btn-to-pay');
    const orderForm = document.getElementById('order-form');

    // Элементы модального окна
    const paymentModal = document.getElementById('payment-modal');
    const closePaymentBtn = document.getElementById('close-payment');
    const modalTotalEl = document.getElementById('modal-total');
    const paymentStep = document.getElementById('payment-step');
    const successStep = document.getElementById('success-step');
    const confirmPayBtn = document.getElementById('confirm-pay-btn');
    const finishOrderBtn = document.getElementById('finish-order-btn');
    const orderReceiptEl = document.getElementById('order-receipt');

    // Переключение способов оплаты
    const payRadios = document.querySelectorAll('input[name="pay-type"]');
    const sbpBlock = document.getElementById('sbp-block');
    const cardBlock = document.getElementById('card-block');

    // 1. Логика кнопок в карточках меню
    dishCards.forEach(card => {
        const id = card.dataset.id;
        const name = card.dataset.name;
        const price = Number(card.dataset.price);

        const btnAdd = card.querySelector('.btn-add');
        const counter = card.querySelector('.counter');
        const btnMinus = card.querySelector('.btn-minus');
        const btnPlus = card.querySelector('.btn-plus');
        const qtyValue = card.querySelector('.qty-value');

        btnAdd.addEventListener('click', () => {
            cart[id] = { name, price, qty: 1 };
            updateCardUI(card, 1);
            renderCart();
        });

        btnPlus.addEventListener('click', () => {
            cart[id].qty += 1;
            updateCardUI(card, cart[id].qty);
            renderCart();
        });

        btnMinus.addEventListener('click', () => {
            cart[id].qty -= 1;
            if (cart[id].qty <= 0) {
                delete cart[id];
                updateCardUI(card, 0);
            } else {
                updateCardUI(card, cart[id].qty);
            }
            renderCart();
        });

        function updateCardUI(cardEl, qty) {
            if (qty > 0) {
                cardEl.classList.add('in-cart');
                btnAdd.classList.add('hidden');
                counter.classList.remove('hidden');
                qtyValue.textContent = qty;
            } else {
                cardEl.classList.remove('in-cart');
                btnAdd.classList.remove('hidden');
                counter.classList.add('hidden');
            }
        }
    });

    // 2. Отрисовка корзины и подсчет суммы
    function renderCart() {
        const items = Object.values(cart);
        cartItemsContainer.innerHTML = '';

        if (items.length === 0) {
            cartItemsContainer.innerHTML = '<p class="empty-cart-msg">Корзина пока пуста. Выберите блюда слева.</p>';
            totalPriceEl.textContent = '0 ₽';
            btnToPay.disabled = true;
            return;
        }

        let total = 0;

        items.forEach(item => {
            const itemSum = item.price * item.qty;
            total += itemSum;

            const row = document.createElement('div');
            row.className = 'cart-item';
            row.innerHTML = `
                <span class="cart-item-name">${item.name}</span>
                <span class="cart-item-qty">×${item.qty}</span>
                <span class="cart-item-sum">${itemSum} ₽</span>
            `;
            cartItemsContainer.appendChild(row);
        });

        totalPriceEl.textContent = `${total} ₽`;
        modalTotalEl.textContent = `${total} ₽`;
        btnToPay.disabled = false;
    }

    // 3. Открытие окна оплаты при отправке формы
    orderForm.addEventListener('submit', (e) => {
        e.preventDefault();
        paymentStep.classList.remove('hidden');
        successStep.classList.add('hidden');
        paymentModal.classList.add('open');
    });

    // Закрытие окна по крестику
    closePaymentBtn.addEventListener('click', () => {
        paymentModal.classList.remove('open');
    });

    // 4. Переключение СБП / Карта
    payRadios.forEach(radio => {
        radio.addEventListener('change', (e) => {
            document.querySelectorAll('.pay-method').forEach(label => label.classList.remove('active'));
            e.target.closest('.pay-method').classList.add('active');

            if (e.target.value === 'sbp') {
                sbpBlock.classList.remove('hidden');
                cardBlock.classList.add('hidden');
            } else {
                sbpBlock.classList.add('hidden');
                cardBlock.classList.remove('hidden');
            }
        });
    });

    // Форматирование ввода номера карты (пробелы каждые 4 цифры)
    const cardNumInput = document.getElementById('card-num');
    cardNumInput.addEventListener('input', (e) => {
        let value = e.target.value.replace(/\D/g, '').substring(0, 16);
        e.target.value = value.replace(/(.{4})/g, '$1 ').trim();
    });

    // 5. Подтверждение оплаты
    confirmPayBtn.addEventListener('click', () => {
        const selectedPay = document.querySelector('input[name="pay-type"]:checked').value;

        // Простая проверка полей, если выбрана карта
        if (selectedPay === 'card') {
            const num = document.getElementById('card-num').value.replace(/\s/g, '');
            const exp = document.getElementById('card-exp').value;
            const cvc = document.getElementById('card-cvc').value;

            if (num.length < 16 || exp.length < 5 || cvc.length < 3) {
                alert('Пожалуйста, заполните данные карты корректно.');
                return;
            }
        }

        const studentName = document.getElementById('student-name').value;
        const pickupTime = document.getElementById('pickup-time').value;
        const packType = document.querySelector('input[name="pack"]:checked').value;
        const orderNumber = Math.floor(100 + Math.random() * 900);

        orderReceiptEl.innerHTML = `
            Заказ <strong>№${orderNumber}</strong> для <strong>${studentName}</strong>.<br>
            Ждем вас к <strong>${pickupTime}</strong> (${packType.toLowerCase()}).
        `;

        paymentStep.classList.add('hidden');
        successStep.classList.remove('hidden');
    });

    // 6. Сброс заказа после успешной оплаты
    finishOrderBtn.addEventListener('click', () => {
        paymentModal.classList.remove('open');

        // Очистка корзины и карточек
        for (const key in cart) {
            delete cart[key];
        }
        dishCards.forEach(card => {
            card.classList.remove('in-cart');
            card.querySelector('.btn-add').classList.remove('hidden');
            card.querySelector('.counter').classList.add('hidden');
        });

        orderForm.reset();
        renderCart();
    });
});

// Автоматическое создание выдвижной корзины
document.addEventListener('DOMContentLoaded', () => {
    const openBtn = document.getElementById('open-cart-btn');
    const orderBox = document.querySelector('.order-box');
    const cartItems = document.getElementById('cart-items');
    const orderForm = document.getElementById('order-form');
    if (!openBtn || !orderBox) return;

    // Создаем выдвижную панель
    const overlay = document.createElement('div');
    overlay.className = 'cart-overlay';

    const drawer = document.createElement('aside');
    drawer.className = 'cart-drawer';
    drawer.innerHTML = `
        <div class="cart-drawer-header">
            <h3>🛒 Ваша корзина</h3>
            <div>
                <button type="button" id="clear-cart-btn" class="btn-clear-cart hidden">Очистить</button>
                <button type="button" id="close-cart-btn" class="drawer-close-btn">✕</button>
            </div>
        </div>
        <div class="cart-drawer-body" id="drawer-body"></div>
    `;

    document.body.append(overlay, drawer);
    const drawerBody = document.getElementById('drawer-body');
    drawerBody.append(cartItems, document.querySelector('.cart-total'), orderForm);
    orderBox.closest('.order-sidebar')?.remove();

    const toggleCart = (state) => {
        drawer.classList.toggle('open', state);
        overlay.classList.toggle('open', state);
    };

    openBtn.addEventListener('click', () => toggleCart(true));
    document.getElementById('close-cart-btn').addEventListener('click', () => toggleCart(false));
    overlay.addEventListener('click', () => toggleCart(false));
    orderForm.addEventListener('submit', () => toggleCart(false));

    // Обновляем счетчик на кнопке в шапке при изменении корзины
    const observer = new MutationObserver(() => {
        let count = 0;
        cartItems.querySelectorAll('.cart-item-qty').forEach(el => {
            count += parseInt(el.textContent.replace(/\D/g, '')) || 0;
        });
        document.getElementById('header-cart-count').textContent = count;
        document.getElementById('clear-cart-btn').classList.toggle('hidden', count === 0);
    });
    observer.observe(cartItems, { childList: true, subtree: true });

    // Кнопка очистки
    document.getElementById('clear-cart-btn').addEventListener('click', () => {
        document.querySelectorAll('.dish-card.in-cart').forEach(card => {
            const minus = card.querySelector('.btn-minus');
            while (card.classList.contains('in-cart')) minus.click();
        });
    });
});
