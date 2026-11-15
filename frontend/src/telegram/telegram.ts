import { init, isTMA, retrieveRawInitData } from "@telegram-apps/sdk";

/** Devuelve el `initData` firmado de Telegram, o null si la app no corre dentro de Telegram. */
export async function getInitData(): Promise<string | null> {
  try {
    if (!(await isTMA())) return null;
    init();
    return retrieveRawInitData() ?? null;
  } catch {
    return null;
  }
}
