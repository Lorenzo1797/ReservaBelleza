import { backButton, miniApp, viewport } from "@telegram-apps/sdk";
import { useEffect } from "react";

/** Cada llamada al SDK se protege: fuera de Telegram o en clientes antiguos simplemente no hace nada. */
const safely = (fn: () => void) => {
  try {
    fn();
  } catch {
    /* función no disponible en este cliente */
  }
};

const applyTheme = () => {
  let dark = false;
  safely(() => {
    dark = miniApp.isDark();
  });
  if (!dark && typeof window.matchMedia === "function") {
    // Sin Telegram (o sin tema) se respeta la preferencia del sistema.
    dark = window.matchMedia("(prefers-color-scheme: dark)").matches && !("Telegram" in window);
  }
  document.documentElement.dataset.theme = dark ? "dark" : "light";
};

/** Integra la app con Telegram: tema claro/oscuro, viewport completo y aviso de «lista». */
export function setupTelegramUi(): void {
  safely(() => {
    if (miniApp.mountSync.isAvailable()) miniApp.mountSync();
  });
  safely(() => {
    if (miniApp.bindCssVars.isAvailable()) miniApp.bindCssVars();
  });
  safely(() => {
    if (viewport.mount.isAvailable()) {
      void viewport
        .mount()
        .then(() => {
          if (viewport.bindCssVars.isAvailable()) viewport.bindCssVars();
          if (viewport.expand.isAvailable()) viewport.expand();
        })
        .catch(() => undefined);
    }
  });
  safely(() => {
    if (miniApp.ready.isAvailable()) miniApp.ready();
  });
  applyTheme();
  safely(() => {
    miniApp.isDark.sub(applyTheme);
  });
}

/** Muestra el botón «Atrás» nativo de Telegram mientras `onBack` esté definido. */
export function useBackButton(onBack: (() => void) | null): void {
  useEffect(() => {
    if (!onBack) return;
    let off: (() => void) | undefined;
    safely(() => {
      if (backButton.mount.isAvailable()) backButton.mount();
      if (backButton.show.isAvailable()) backButton.show();
      if (backButton.onClick.isAvailable()) off = backButton.onClick(onBack);
    });
    return () => {
      safely(() => off?.());
      safely(() => {
        if (backButton.hide.isAvailable()) backButton.hide();
      });
    };
  }, [onBack]);
}
