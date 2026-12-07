import React, { useState } from "react";
import { Check, ChevronDown, Plus } from "lucide-react";

const BASE = "w-full bg-black/40 border border-white/12 rounded-lg px-3 py-2.5 text-sm text-white placeholder:text-neutral-600 focus:border-accent-orange outline-none transition-colors";

/**
 * Campo de formulário orientado a seleção. O cliente escolhe; só digita quando
 * não há lista possível (nome, link, relato).
 */
export default function Field({ field, value, onChange, testid }) {
  const id = testid || `field-${field.key}`;

  if (field.type === "select") {
    // Valor que veio de um cadastro antigo e não está na lista continua visível
    // em vez de sumir da ficha.
    const options = field.options.includes(value) || !value ? field.options : [value, ...field.options];
    return (
      <Wrap field={field}>
        <select value={value || ""} onChange={(e) => onChange(e.target.value)} data-testid={id} className={BASE}>
          <option value="">— selecione —</option>
          {options.map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
      </Wrap>
    );
  }

  if (field.type === "select-creatable") {
    return (
      <Wrap field={field}>
        <input list={`dl-${field.key}`} value={value || ""} onChange={(e) => onChange(e.target.value)}
          placeholder={field.placeholder || "escolha na lista ou digite"} data-testid={id} className={BASE} />
        <datalist id={`dl-${field.key}`}>
          {field.options.map((o) => <option key={o} value={o} />)}
        </datalist>
      </Wrap>
    );
  }

  if (field.type === "multiselect") {
    const extra = (Array.isArray(value) ? value : []).filter((v) => !field.options.includes(v));
    return (
      <Wrap field={field}>
        <MultiSelect options={[...extra, ...field.options]} value={value} onChange={onChange} testid={id} />
      </Wrap>
    );
  }

  if (field.type === "textarea") {
    return (
      <Wrap field={field}>
        <textarea rows={3} value={value || ""} onChange={(e) => onChange(e.target.value)}
          placeholder={field.placeholder || ""} data-testid={id} className={BASE} />
      </Wrap>
    );
  }

  return (
    <Wrap field={field}>
      <input type={field.type === "date" ? "date" : "text"} value={value || ""} onChange={(e) => onChange(e.target.value)}
        placeholder={field.placeholder || ""} data-testid={id} className={BASE} />
    </Wrap>
  );
}

function Wrap({ field, children }) {
  return (
    <label className="block">
      <span className="text-[10px] uppercase tracking-widest font-semibold text-neutral-500">
        {field.label}{field.required && <span className="text-accent-orange ml-1">*</span>}
      </span>
      <div className="mt-1">{children}</div>
    </label>
  );
}

export function MultiSelect({ options, value, onChange, testid }) {
  const [open, setOpen] = useState(false);
  const selected = Array.isArray(value) ? value : (value ? String(value).split(" · ") : []);
  const toggle = (o) => onChange(selected.includes(o) ? selected.filter((x) => x !== o) : [...selected, o]);

  return (
    <div className="relative">
      <button type="button" onClick={() => setOpen((s) => !s)} data-testid={testid}
        className={`${BASE} text-left flex items-center gap-2`}>
        <span className={`flex-1 truncate ${selected.length ? "text-white" : "text-neutral-600"}`}>
          {selected.length ? `${selected.length} selecionado(s)` : "— selecione uma ou mais —"}
        </span>
        <ChevronDown className={`w-4 h-4 text-neutral-500 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      {selected.length > 0 && (
        <div className="flex flex-wrap gap-1.5 mt-1.5">
          {selected.map((s) => (
            <button key={s} type="button" onClick={() => toggle(s)}
              className="text-[10px] px-2 py-1 rounded-full bg-accent-orange/15 border border-accent-orange/40 text-accent-orange hover:bg-accent-orange/25">
              {s} ×
            </button>
          ))}
        </div>
      )}
      {open && (
        <>
          <div className="fixed inset-0 z-[60]" onClick={(e) => { e.preventDefault(); setOpen(false); }} />
          <div className="absolute z-[61] mt-1 w-full max-h-60 overflow-auto bg-[#1a1a1a] border border-white/15 rounded-lg shadow-2xl">
            {options.map((o) => {
              const on = selected.includes(o);
              return (
                <button key={o} type="button" onClick={() => toggle(o)}
                  data-testid={`${testid}-opt-${o}`}
                  className={`w-full text-left px-3 py-2 text-xs flex items-center gap-2 hover:bg-white/5 ${on ? "text-accent-orange" : "text-neutral-300"}`}>
                  <span className={`w-3.5 h-3.5 rounded border grid place-items-center shrink-0 ${on ? "bg-accent-orange border-accent-orange" : "border-white/25"}`}>
                    {on && <Check className="w-2.5 h-2.5 text-black" />}
                  </span>
                  {o}
                </button>
              );
            })}
            <button type="button" onClick={() => setOpen(false)}
              className="w-full px-3 py-2 text-[10px] uppercase tracking-widest text-accent-yellow border-t border-white/10 flex items-center justify-center gap-1">
              <Plus className="w-3 h-3 rotate-45" /> fechar
            </button>
          </div>
        </>
      )}
    </div>
  );
}
