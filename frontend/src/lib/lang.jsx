import React, { createContext, useContext, useState, useEffect } from "react";
import { I18N as I18N_DEFAULT } from "@/data/site";
import { useContent } from "@/lib/content";

const LangContext = createContext({ lang: "pt", setLang: () => {}, t: I18N_DEFAULT.pt });

export function LangProvider({ children }) {
  const [lang, setLang] = useState(() => localStorage.getItem("places_lang") || "pt");
  useEffect(() => { localStorage.setItem("places_lang", lang); }, [lang]);
  const { i18n } = useContent();
  // Defensive: require nav/cta keys to consider remote i18n valid, otherwise fall back to defaults
  const remoteValid = !!(i18n && i18n.pt && i18n.pt.nav && i18n.pt.cta);
  const I18N = remoteValid ? i18n : I18N_DEFAULT;
  const value = { lang, setLang, t: I18N[lang] || I18N_DEFAULT.pt };
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export const useLang = () => useContext(LangContext);
