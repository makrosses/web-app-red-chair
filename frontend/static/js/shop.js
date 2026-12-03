window.addEventListener('pageshow', function (event) {
    if (event.persisted) window.location.reload();
});

function bonusCheckout(total, balance) {
    return {
        points: 0,
        get limit() {
            return Math.min(balance, Math.floor(total * 0.30));
        },
        get discount() {
            return Math.min(Math.max(Number(this.points) || 0, 0), this.limit);
        },
        get payable() {
            return Math.max(total - this.discount, 0);
        },
        format(value) {
            return new Intl.NumberFormat(document.documentElement.lang === 'en' ? 'en-GB' : 'ru-RU', {
                maximumFractionDigits: 2
            }).format(value) + ' ₽';
        }
    };
}
