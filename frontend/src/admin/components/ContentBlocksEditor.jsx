import React, { useState } from "react";
import { DndContext, closestCenter, PointerSensor, useSensor, useSensors } from "@dnd-kit/core";
import { SortableContext, arrayMove, verticalListSortingStrategy, useSortable } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { GripVertical, Trash2, Plus, Image as ImageIcon, Film, Columns, LayoutGrid, X } from "lucide-react";
import DropZone from "./DropZone";

/**
 * Reorderable content block editor for Case bodies (and reusable elsewhere).
 * Each block is one of: image | video | dual | gallery. Blocks are sorted vertically
 * via drag handles; per-block spacing (px) is a slider. Data shape:
 *   { id, type: "image"|"video"|"dual"|"gallery", spacing_px: number, ...typeSpecific }
 *
 *   image   → { src, alt }
 *   video   → { src, poster, alt }
 *   dual    → { left: {src, alt, kind:"image"|"video", poster?}, right: {...} }
 *   gallery → { items: [{ src, alt, kind:"image"|"video"|"gif", poster? }] }
 */

let _bid = 0;
export const newBlockId = () => `blk_${Date.now()}_${++_bid}`;

function resolveSrc(u) {
  if (!u) return "";
  if (u.startsWith("http")) return u;
  if (u.startsWith("/api/media/")) return `${process.env.REACT_APP_BACKEND_URL}${u}`;
  return u;
}

function SortableBlock({ block, index, onChange, onRemove }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id: block.id });
  const style = { transform: CSS.Transform.toString(transform), transition, opacity: isDragging ? 0.5 : 1 };

  const upd = (patch) => onChange({ ...block, ...patch });

  return (
    <div ref={setNodeRef} style={style} className="border border-black/10 rounded-md bg-white overflow-hidden" data-testid={`block-${block.type}-${index}`}>
      <header className="flex items-center gap-2 px-3 py-2 bg-neutral-50 border-b border-black/10">
        <button {...attributes} {...listeners} className="cursor-grab active:cursor-grabbing text-neutral-400 hover:text-black transition-colors" title="Arrastar para reordenar">
          <GripVertical className="w-4 h-4" />
        </button>
        <BlockIcon type={block.type} />
        <span className="text-xs uppercase tracking-widest text-neutral-500 font-semibold">{TYPE_LABEL[block.type] || block.type}</span>
        <span className="text-[10px] font-mono text-neutral-400">#{index + 1}</span>
        <div className="ml-auto flex items-center gap-3">
          <label className="text-[10px] text-neutral-500 flex items-center gap-1">
            Espaço abaixo:
            <input type="range" min={0} max={200} step={4} value={block.spacing_px ?? 24} onChange={(e) => upd({ spacing_px: Number(e.target.value) })} data-testid={`block-spacing-${index}`} className="w-24" />
            <span className="font-mono w-10">{block.spacing_px ?? 24}px</span>
          </label>
          <button onClick={() => onRemove(block.id)} className="text-red-500 hover:text-red-700 transition-colors" title="Remover"><Trash2 className="w-4 h-4" /></button>
        </div>
      </header>
      <div className="p-3">
        {block.type === "image" && <ImageBlockEditor block={block} upd={upd} index={index} />}
        {block.type === "video" && <VideoBlockEditor block={block} upd={upd} index={index} />}
        {block.type === "dual" && <DualBlockEditor block={block} upd={upd} index={index} />}
        {block.type === "gallery" && <GalleryBlockEditor block={block} upd={upd} index={index} />}
      </div>
    </div>
  );
}

function BlockIcon({ type }) {
  const cls = "w-4 h-4 text-accent-orange";
  if (type === "image") return <ImageIcon className={cls} />;
  if (type === "video") return <Film className={cls} />;
  if (type === "dual") return <Columns className={cls} />;
  if (type === "gallery") return <LayoutGrid className={cls} />;
  return null;
}
const TYPE_LABEL = { image: "Imagem", video: "Vídeo", dual: "Dupla de vídeos/imagens", gallery: "Galeria" };

function MediaField({ value, onChange, accept, label, placeholder, testid }) {
  const isVideo = /\.(mp4|webm|mov)/i.test(value || "") || (value || "").startsWith("/api/media/");
  const isYT = /youtu\.?be/i.test(value || "");
  return (
    <div>
      <label className="text-xs text-neutral-500 block mb-1">{label}</label>
      {value && (
        <div className="mb-2 aspect-video bg-black rounded overflow-hidden max-w-md">
          {isYT ? (
            <div className="w-full h-full flex items-center justify-center text-white/60 text-xs">YouTube: {value}</div>
          ) : isVideo ? (
            <video src={resolveSrc(value)} className="w-full h-full object-cover" muted />
          ) : (
            <img src={resolveSrc(value)} alt="" className="w-full h-full object-cover" />
          )}
        </div>
      )}
      <input value={value || ""} onChange={(e) => onChange(e.target.value)} placeholder={placeholder || "URL YouTube, imagem ou vídeo"} data-testid={testid} className="w-full border border-black/15 px-3 py-2 rounded text-sm font-mono text-xs mb-2" />
      <DropZone multiple={false} accept={accept} hint={accept?.["video/*"] ? "MP4/WebM/MOV · até 100MB" : "Imagem · até 25MB"} onUploaded={(f) => onChange(f.url)} />
    </div>
  );
}

function ImageBlockEditor({ block, upd, index }) {
  return (
    <div className="space-y-3">
      <MediaField value={block.src} onChange={(v) => upd({ src: v })} label="Imagem" testid={`block-image-src-${index}`} />
      <div>
        <label className="text-xs text-neutral-500">Alt (acessibilidade + SEO)</label>
        <input value={block.alt || ""} onChange={(e) => upd({ alt: e.target.value })} placeholder="Ex.: Fachada do empreendimento ao entardecer" data-testid={`block-image-alt-${index}`} className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
      </div>
    </div>
  );
}

function VideoBlockEditor({ block, upd, index }) {
  return (
    <div className="space-y-3">
      <MediaField value={block.src} onChange={(v) => upd({ src: v })} accept={{ "video/*": [".mp4", ".webm", ".mov", ".m4v"] }} label="Vídeo (URL YouTube/Vimeo ou upload)" testid={`block-video-src-${index}`} />
      <MediaField value={block.poster} onChange={(v) => upd({ poster: v })} label="Poster (opcional — capa do vídeo)" testid={`block-video-poster-${index}`} />
      <div>
        <label className="text-xs text-neutral-500">Alt (descrição para SEO)</label>
        <input value={block.alt || ""} onChange={(e) => upd({ alt: e.target.value })} data-testid={`block-video-alt-${index}`} className="w-full border border-black/15 px-3 py-2 rounded text-sm" />
      </div>
    </div>
  );
}

function DualBlockEditor({ block, upd, index }) {
  const setSide = (side, patch) => upd({ [side]: { ...(block[side] || {}), ...patch } });
  const Side = ({ label, side }) => (
    <div className="space-y-2 border border-black/5 rounded p-3">
      <div className="text-xs uppercase tracking-widest text-neutral-500 font-semibold">{label}</div>
      <select value={(block[side] || {}).kind || "image"} onChange={(e) => setSide(side, { kind: e.target.value })} className="border border-black/15 px-2 py-1 rounded text-xs bg-white" data-testid={`block-dual-${side}-kind-${index}`}>
        <option value="image">Imagem</option>
        <option value="video">Vídeo</option>
      </select>
      <MediaField value={(block[side] || {}).src} onChange={(v) => setSide(side, { src: v })} label="Mídia (URL ou upload)" testid={`block-dual-${side}-src-${index}`} />
      <input value={(block[side] || {}).alt || ""} onChange={(e) => setSide(side, { alt: e.target.value })} placeholder="Alt" className="w-full border border-black/15 px-2 py-1.5 rounded text-xs" />
    </div>
  );
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
      <Side label="Esquerda" side="left" />
      <Side label="Direita" side="right" />
    </div>
  );
}

function GalleryBlockEditor({ block, upd, index }) {
  const items = block.items || [];
  const setItem = (i, patch) => {
    const next = items.map((it, j) => j === i ? { ...it, ...patch } : it);
    upd({ items: next });
  };
  const remove = (i) => upd({ items: items.filter((_, j) => j !== i) });
  const addFromUpload = (f) => upd({ items: [...items, { src: f.url, kind: /video/i.test(f.content_type) ? "video" : "image", alt: "" }] });
  const addUrl = () => upd({ items: [...items, { src: "", kind: "image", alt: "" }] });

  return (
    <div className="space-y-3">
      <div className="text-[11px] text-neutral-500">
        Galeria estilo Behance: imagens, GIFs, vídeos upados ou embeds YouTube. Ocupa o espaço de <b>uma</b> imagem — os itens diminuem em altura e se reorganizam automaticamente conforme você adiciona mais.
      </div>
      {items.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
          {items.map((it, i) => (
            <div key={i} className="relative border border-black/10 rounded overflow-hidden">
              <div className="aspect-square bg-neutral-100">
                {it.src && (/youtu\.?be/i.test(it.src) ? (
                  <div className="w-full h-full flex items-center justify-center text-[10px] text-neutral-400 p-2 text-center">YT: {it.src.slice(-24)}</div>
                ) : /\.(mp4|webm|mov)/i.test(it.src) || it.src.startsWith("/api/media/") && it.kind === "video" ? (
                  <video src={resolveSrc(it.src)} className="w-full h-full object-cover" muted />
                ) : (
                  <img src={resolveSrc(it.src)} alt="" className="w-full h-full object-cover" />
                ))}
              </div>
              <button onClick={() => remove(i)} className="absolute top-1 right-1 bg-red-500 text-white rounded p-1 opacity-90"><X className="w-3 h-3" /></button>
              <div className="p-1 space-y-1">
                <select value={it.kind || "image"} onChange={(e) => setItem(i, { kind: e.target.value })} className="w-full border border-black/10 rounded text-[10px] px-1 py-0.5 bg-white">
                  <option value="image">Imagem</option>
                  <option value="video">Vídeo</option>
                  <option value="gif">GIF</option>
                </select>
                <input value={it.src || ""} onChange={(e) => setItem(i, { src: e.target.value })} placeholder="URL/YT" className="w-full border border-black/10 rounded text-[10px] px-1 py-0.5 font-mono" />
                <input value={it.alt || ""} onChange={(e) => setItem(i, { alt: e.target.value })} placeholder="alt" className="w-full border border-black/10 rounded text-[10px] px-1 py-0.5" />
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="flex gap-2 items-center flex-wrap">
        <DropZone multiple onUploaded={(arr) => Array.isArray(arr) ? arr.forEach(addFromUpload) : addFromUpload(arr)} accept={{ "image/*": [], "video/*": [".mp4", ".webm", ".mov"] }} hint="Imagens/GIFs/vídeos — até 25MB (imagem) / 100MB (vídeo)" />
        <button onClick={addUrl} data-testid={`gallery-add-url-${index}`} className="text-xs bg-black text-white px-3 py-2 rounded-full hover:bg-accent-yellow hover:text-black transition-colors"><Plus className="w-3 h-3 inline" /> URL/YouTube</button>
      </div>
    </div>
  );
}

export default function ContentBlocksEditor({ blocks = [], onChange, testidPrefix = "content-blocks" }) {
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }));
  const [defaultSpacing, setDefaultSpacing] = useState(24);

  const handleEnd = (e) => {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const oldIndex = blocks.findIndex((b) => b.id === active.id);
    const newIndex = blocks.findIndex((b) => b.id === over.id);
    onChange(arrayMove(blocks, oldIndex, newIndex));
  };

  const updateBlock = (i, next) => onChange(blocks.map((b, j) => j === i ? next : b));
  const removeBlock = (id) => onChange(blocks.filter((b) => b.id !== id));

  const add = (type) => {
    const base = { id: newBlockId(), type, spacing_px: defaultSpacing };
    if (type === "image") Object.assign(base, { src: "", alt: "" });
    if (type === "video") Object.assign(base, { src: "", poster: "", alt: "" });
    if (type === "dual") Object.assign(base, { left: { kind: "image", src: "", alt: "" }, right: { kind: "image", src: "", alt: "" } });
    if (type === "gallery") Object.assign(base, { items: [] });
    onChange([...blocks, base]);
  };

  return (
    <div className="space-y-4" data-testid={testidPrefix}>
      <div className="flex flex-wrap gap-2 items-center justify-between">
        <div className="flex flex-wrap gap-2">
          <button onClick={() => add("image")} data-testid={`${testidPrefix}-add-image`} className="text-xs bg-accent-yellow text-black px-3 py-2 rounded-full font-semibold hover:bg-black hover:text-white transition-colors"><ImageIcon className="w-3 h-3 inline mr-1" /> Imagem</button>
          <button onClick={() => add("video")} data-testid={`${testidPrefix}-add-video`} className="text-xs bg-accent-yellow text-black px-3 py-2 rounded-full font-semibold hover:bg-black hover:text-white transition-colors"><Film className="w-3 h-3 inline mr-1" /> Vídeo</button>
          <button onClick={() => add("dual")} data-testid={`${testidPrefix}-add-dual`} className="text-xs bg-accent-yellow text-black px-3 py-2 rounded-full font-semibold hover:bg-black hover:text-white transition-colors"><Columns className="w-3 h-3 inline mr-1" /> Dupla</button>
          <button onClick={() => add("gallery")} data-testid={`${testidPrefix}-add-gallery`} className="text-xs bg-accent-yellow text-black px-3 py-2 rounded-full font-semibold hover:bg-black hover:text-white transition-colors"><LayoutGrid className="w-3 h-3 inline mr-1" /> Galeria</button>
        </div>
        <label className="text-[10px] text-neutral-500 flex items-center gap-1">
          Padrão novo bloco:
          <input type="range" min={0} max={200} step={4} value={defaultSpacing} onChange={(e) => setDefaultSpacing(Number(e.target.value))} className="w-20" />
          <span className="font-mono w-10">{defaultSpacing}px</span>
        </label>
      </div>
      {blocks.length === 0 ? (
        <div className="border border-dashed border-black/15 rounded-md p-10 text-center text-sm text-neutral-500">
          Nenhum bloco ainda. Adicione uma imagem, vídeo, dupla ou galeria para começar.
        </div>
      ) : (
        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleEnd}>
          <SortableContext items={blocks.map((b) => b.id)} strategy={verticalListSortingStrategy}>
            <div className="space-y-3">
              {blocks.map((block, i) => (
                <SortableBlock key={block.id} block={block} index={i} onChange={(next) => updateBlock(i, next)} onRemove={removeBlock} />
              ))}
            </div>
          </SortableContext>
        </DndContext>
      )}
    </div>
  );
}
