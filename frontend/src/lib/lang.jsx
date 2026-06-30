import React, { createContext, useContext, useState, useEffect } from "react";
import { I18N } from "@/data/site";

const LangContext = createContext({ lang: "pt", setLang: () => {}, t: I18N.pt });

export function LangProvider({ children }) {
  const [lang, setLang] = useState(() => localStorage.getItem("places_lang") || "pt");
  useEffect(() => { localStorage.setItem("places_lang", lang); }, [lang]);
  const value = { lang, setLang, t: I18N[lang] || I18N.pt };
  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export const useLang = () => useContext(LangContext);
