// Language for the WhatsApp messages we write for the owner (the screens themselves are English for now).
export type Lang = "en" | "hi";

export function getLang(): Lang {
  try {
    return localStorage.getItem("c2c_lang") === "hi" ? "hi" : "en";
  } catch {
    return "en";
  }
}

export function setLang(l: Lang) {
  try {
    localStorage.setItem("c2c_lang", l);
  } catch {}
}
