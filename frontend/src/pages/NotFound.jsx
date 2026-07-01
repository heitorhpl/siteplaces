import React from "react";
import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <section className="theme-dark min-h-screen flex items-center justify-center grain relative overflow-hidden">
      <div className="shape-blob bg-accent-orange w-[500px] h-[500px] opacity-40" />
      <div className="relative text-center px-6">
        <div className="font-display text-[10rem] md:text-[16rem] leading-none">404</div>
        <div className="font-display text-3xl md:text-4xl mt-4">Esse lugar ainda não existe.</div>
        <p className="mt-4 text-neutral-400 max-w-md mx-auto">Mas a Places pode ajudar você a construir um.</p>
        <Link to="/" className="mt-8 inline-flex bg-accent-yellow text-black btn-sharp rounded-full hover:bg-black hover:text-white transition-colors" data-testid="not-found-home">Voltar para a Home</Link>
      </div>
    </section>
  );
}
