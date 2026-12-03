(() => {
    const key = 'redchair-theme';
    const root = document.documentElement;
    const media = window.matchMedia('(prefers-color-scheme: dark)');
    let preference = 'system';

    function savedPreference() {
        try {
            const value = localStorage.getItem(key);
            return value === 'light' || value === 'dark' ? value : 'system';
        } catch {
            return 'system';
        }
    }

    function applyTheme() {
        root.dataset.theme = preference === 'system'
            ? (media.matches ? 'dark' : 'light') : preference;
        document.querySelectorAll('[data-theme-select]').forEach(select => {
            select.value = preference;
        });
    }

    preference = savedPreference();
    applyTheme();
    document.addEventListener('DOMContentLoaded', applyTheme);

    document.addEventListener('change', event => {
        if (!event.target.matches('[data-theme-select]')) return;
        const value = event.target.value;
        if (!['system', 'light', 'dark'].includes(value)) return;
        preference = value;
        try {
            if (value === 'system') localStorage.removeItem(key);
            else localStorage.setItem(key, value);
        } catch {}
        applyTheme();
    });

    media.addEventListener('change', () => {
        if (preference === 'system') applyTheme();
    });
    window.addEventListener('storage', event => {
        if (event.key === key || event.key === null) {
            preference = savedPreference();
            applyTheme();
        }
    });
})();
