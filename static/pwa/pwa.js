
(() => {
    const KEY = "mercadinhoLealPwaDismissedAt";
    const SEVEN_DAYS = 7 * 24 * 60 * 60 * 1000;
    let deferredPrompt = null;

    if ("serviceWorker" in navigator) {
        window.addEventListener("load", () => {
            navigator.serviceWorker.register("/service-worker.js", {scope: "/"})
                .catch(error => console.error("Erro ao registrar PWA:", error));
        });
    }

    const installed = () =>
        window.matchMedia("(display-mode: standalone)").matches ||
        window.navigator.standalone === true;

    const dismissed = () => {
        const time = Number(localStorage.getItem(KEY));
        if (!time) return false;
        if (Date.now() - time >= SEVEN_DAYS) {
            localStorage.removeItem(KEY);
            return false;
        }
        return true;
    };

    if (installed() || dismissed() || location.pathname.startsWith("/admin/")) return;

    window.addEventListener("beforeinstallprompt", event => {
        event.preventDefault();
        deferredPrompt = event;
    });

    window.addEventListener("appinstalled", () => {
        deferredPrompt = null;
        document.getElementById("leal-pwa-overlay")?.remove();
    });

    function showInvitation() {
        if (installed() || dismissed()) return;

        const overlay = document.createElement("div");
        overlay.id = "leal-pwa-overlay";
        overlay.innerHTML = `
          <div class="leal-pwa-card" role="dialog" aria-modal="true">
            <div class="leal-pwa-logo">🛒</div>
            <h2>Mercadinho Leal</h2>
            <p>Tenha o Mercadinho Leal sempre à mão. Instale nosso aplicativo e faça suas compras com mais facilidade.</p>
            <button id="leal-pwa-install" type="button">Instalar aplicativo</button>
            <div id="leal-pwa-help"></div>
            <button id="leal-pwa-later" type="button">Talvez depois</button>
          </div>`;
        document.body.appendChild(overlay);
        overlay.classList.add("visible");

        const help = document.getElementById("leal-pwa-help");
        document.getElementById("leal-pwa-install").addEventListener("click", async () => {
            if (deferredPrompt) {
                deferredPrompt.prompt();
                const result = await deferredPrompt.userChoice;
                if (result.outcome === "accepted") overlay.remove();
                deferredPrompt = null;
                return;
            }

            const ios = /iphone|ipad|ipod/i.test(navigator.userAgent) ||
                (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

            help.innerHTML = ios
                ? "<strong>Como instalar no iPhone:</strong><br><br>1. Abra este site no Safari.<br>2. Toque em Compartilhar.<br>3. Escolha Adicionar à Tela de Início.<br>4. Toque em Adicionar."
                : "<strong>Como instalar:</strong><br><br>Abra o menu do navegador e procure por Instalar aplicativo ou Adicionar à tela inicial.";
            help.classList.add("visible");
        });

        document.getElementById("leal-pwa-later").addEventListener("click", () => {
            localStorage.setItem(KEY, Date.now().toString());
            overlay.remove();
        });
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", showInvitation);
    } else {
        showInvitation();
    }
})();
