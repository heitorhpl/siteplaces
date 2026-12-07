"""Seed de demonstração: contrato + boletos/NFs, governança, aprovações,
arquivos de produto e um segundo usuário na conta do cliente demo."""
import asyncio, io, os, sys, uuid
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

import requests
from motor.motor_asyncio import AsyncIOMotorClient
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw

STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"
KEY = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": os.environ["EMERGENT_LLM_KEY"]}, timeout=30).json()["storage_key"]


def put(path, data, ctype):
    r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": KEY, "Content-Type": ctype}, data=data, timeout=120)
    r.raise_for_status()
    return r.json()["path"]


def pdf_bytes(title, lines):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(60, 760, title)
    c.setFont("Helvetica", 11)
    y = 720
    for ln in lines:
        c.drawString(60, y, ln)
        y -= 20
    c.save()
    return buf.getvalue()


def jpg_bytes(label, color):
    img = Image.new("RGB", (1080, 1080), color)
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, 1040, 1040], outline=(255, 255, 255), width=6)
    d.text((80, 500), label, fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    client = await db.cms_clients_auth.find_one({"email": "cliente.demo@places.com.br"}, {"_id": 0})
    cid = client["id"]
    now = datetime.now(timezone.utc).isoformat()
    products = await db.cms_client_products.find({"client_id": cid, "is_deleted": {"$ne": True}}, {"_id": 0}).to_list(50)
    pid = products[0]["id"] if products else ""
    print("cliente", cid, "produto", pid, products[0]["name"] if products else "")

    # ---------- contrato + boletos + notas ----------
    await db.cms_client_contracts.delete_many({"client_id": cid, "seeded": True})
    await db.cms_client_billing.delete_many({"client_id": cid, "seeded": True})
    start = date.today() - timedelta(days=200)
    end = start + timedelta(days=365)
    ctr_id = f"ctr_{uuid.uuid4().hex[:12]}"
    ctr_pdf = put(f"places-cms/contracts/{ctr_id}.pdf", pdf_bytes(
        "Contrato de prestação de serviços — Places",
        ["Cliente: Incorporadora Demo Ltda", f"Vigência: {start} a {end}",
         "Escopo: branding, mídia, conteúdo e inteligência", "Valor mensal: R$ 18.500,00"]), "application/pdf")
    await db.cms_client_contracts.insert_one({
        "id": ctr_id, "client_id": cid, "product_ids": [pid] if pid else [], "product_id": pid,
        "cycle": "1º contrato", "number": "PL-2026-014", "scope": "Branding + mídia + conteúdo",
        "start_date": start.isoformat(), "end_date": end.isoformat(), "monthly_value": "R$ 18.500,00",
        "status": "Ativo", "filename": "contrato-places-2026.pdf", "storage_path": ctr_pdf,
        "is_deleted": False, "seeded": True, "created_at": now,
    })
    # contrato guarda-chuva de ciclo anterior
    prev_id = f"ctr_{uuid.uuid4().hex[:12]}"
    await db.cms_client_contracts.insert_one({
        "id": prev_id, "client_id": cid, "product_ids": [], "product_id": "",
        "cycle": "1º contrato", "number": "PL-2025-003", "scope": "Carteira toda — retainer institucional",
        "start_date": (start - timedelta(days=380)).isoformat(), "end_date": (start - timedelta(days=15)).isoformat(),
        "monthly_value": "R$ 12.000,00", "status": "Encerrado", "is_deleted": False, "seeded": True, "created_at": now,
    })

    for i in range(6):
        comp = (start.replace(day=1) + timedelta(days=31 * i))
        bid = f"bil_{uuid.uuid4().hex[:12]}"
        sp = put(f"places-cms/billing/{bid}.pdf", pdf_bytes(
            f"Boleto — competência {comp.strftime('%m/%Y')}",
            ["Places Comunicação", "Valor: R$ 18.500,00", f"Vencimento: {(comp + timedelta(days=9)).strftime('%d/%m/%Y')}"]), "application/pdf")
        await db.cms_client_billing.insert_one({
            "id": bid, "client_id": cid, "contract_id": ctr_id, "kind": "boleto",
            "competence": comp.strftime("%m/%Y"), "due_date": (comp + timedelta(days=9)).isoformat(),
            "amount": "R$ 18.500,00", "status": "Pago" if i < 4 else "Em aberto",
            "filename": f"boleto-{comp.strftime('%m-%Y')}.pdf", "storage_path": sp,
            "is_deleted": False, "seeded": True, "created_at": now,
        })
    for i in range(4):
        comp = (start.replace(day=1) + timedelta(days=31 * i))
        nid = f"bil_{uuid.uuid4().hex[:12]}"
        sp = put(f"places-cms/billing/{nid}.pdf", pdf_bytes(
            f"Nota fiscal de serviço {2300 + i}",
            ["Prestador: Places Comunicação", "Tomador: Incorporadora Demo Ltda", "Valor: R$ 18.500,00"]), "application/pdf")
        await db.cms_client_billing.insert_one({
            "id": nid, "client_id": cid, "contract_id": ctr_id, "kind": "nf",
            "competence": f"NF {2300 + i} · {comp.strftime('%m/%Y')}", "due_date": "",
            "amount": "R$ 18.500,00", "status": "Pago",
            "filename": f"nf-{2300 + i}.pdf", "storage_path": sp, "is_deleted": False, "seeded": True, "created_at": now,
        })

    # ---------- governança ----------
    await db.cms_governance.delete_many({"seeded": True})
    gov = [
        ("apresentacoes", "pdf", "Places — Apresentação institucional 2027", "Quem somos, times, método e cases do mercado imobiliário.", "2027"),
        ("apresentacoes", "video", "O jeito Places de lançar um produto", "Sete minutos sobre como a agência conduz um lançamento do briefing à chave.", "vídeo"),
        ("sla", "pdf", "Service Level Agreement — prazos e carências", "Prazo por tipo de peça, carência, rodadas de ajuste e escalonamento.", "v4"),
        ("sla", "pdf", "Matriz de urgência e prioridade", "Como classificamos normal, prioritária e urgente — e o que cada uma custa.", "anexo"),
        ("regras", "pdf", "Regras operacionais do dia a dia", "Como pedir, como aprovar, quem decide o quê e por onde cada coisa anda.", "obrigatório"),
        ("regras", "video", "Como usar a Área do Cliente em 5 minutos", "Tour guiado pelo portal: demandar, aprovar, acompanhar e ler dados.", "tutorial"),
        ("cultura", "pdf", "Cultura organizacional Places", "Princípios, jeito de pensar e o que esperamos de uma parceria longa.", ""),
    ]
    order = {}
    for section, kind, title, summary, tag in gov:
        order[section] = order.get(section, 0) + 1
        gid = str(uuid.uuid4())
        doc = {"id": gid, "section": section, "kind": kind, "title": title, "summary": summary,
               "tag": tag, "audience": "all", "order": order[section], "is_deleted": False,
               "seeded": True, "created_at": now}
        if kind == "pdf":
            doc["storage_path"] = put(f"places-cms/governance/{gid}.pdf", pdf_bytes(title, [summary, "", "Documento de demonstração."]), "application/pdf")
            doc["filename"] = f"{section}-{order[section]}.pdf"
            doc["size"] = 1200
        else:
            doc["video_url"] = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
            doc["video_id"] = "aqz-KE-bpKQ"
        await db.cms_governance.insert_one(doc)

    # ---------- aprovações ----------
    await db.cms_client_approvals.delete_many({"client_id": cid, "seeded": True})
    items = [
        ("peca", "Post de lançamento — Fase 2", "jpg", (20, 24, 32), "pendente"),
        ("peca", "Anúncio Meta — últimas unidades", "jpg", (58, 32, 18), "pendente"),
        ("orcamento", "Orçamento de produção — tapume da obra", "pdf", None, "pendente"),
        ("texto", "Copy do e-mail de convite ao plantão", "pdf", None, "aprovado"),
        ("midia", "Plano de mídia — outubro", "pdf", None, "aprovado"),
        ("estrategia", "Apresentação de estratégia — sustentação", "pdf", None, "reprovado"),
    ]
    for i, (cat, title, ext, color, status) in enumerate(items):
        aid = f"apr_{uuid.uuid4().hex[:12]}"
        if ext == "jpg":
            data, mime = jpg_bytes(title, color), "image/jpeg"
        else:
            data, mime = pdf_bytes(title, ["Material enviado pela Places para aprovação."]), "application/pdf"
        sp = put(f"places-cms/approvals/{aid}.{ext}", data, mime)
        ref = (date.today() - timedelta(days=9 * i)).isoformat()
        doc = {"id": aid, "client_id": cid, "title": title, "category": cat,
               "product_id": pid, "contract_id": ctr_id, "campaign": "Lançamento Fase 2" if i % 2 == 0 else "Sustentação",
               "notes": "Confira texto legal e preço antes de aprovar." if cat == "peca" else "",
               "ref_date": ref, "year": ref[:4], "filename": f"{title}.{ext}", "mime": mime,
               "size": len(data), "storage_path": sp, "status": status, "is_deleted": False,
               "sent_by": "places", "seeded": True, "created_at": now}
        if status != "pendente":
            doc.update({"decided_by": "Cliente Demo", "decided_by_email": "cliente.demo@places.com.br",
                        "decided_at": now, "decision_notes": "Pode seguir." if status == "aprovado" else "Ajustar o preço destacado."})
        await db.cms_client_approvals.insert_one(doc)

    # ---------- arquivos do produto ----------
    if pid:
        await db.cms_client_product_files.delete_many({"product_id": pid, "seeded": True})
        for title, dtype in [("Projeto arquitetônico — Aurora Bueno", "Projeto arquitetônico"),
                             ("Memorial descritivo — torre única", "Memorial descritivo"),
                             ("Tabela de preços — março", "Tabela de preços")]:
            fid = f"pf_{uuid.uuid4().hex[:12]}"
            data = pdf_bytes(title, ["Documento de demonstração do repositório do produto."])
            sp = put(f"places-cms/product-files/{fid}.pdf", data, "application/pdf")
            await db.cms_client_product_files.insert_one({
                "id": fid, "client_id": cid, "product_id": pid, "title": title, "doc_type": dtype,
                "filename": f"{title}.pdf", "mime": "application/pdf", "size": len(data),
                "storage_path": sp, "is_deleted": False, "uploaded_by": "places", "seeded": True, "created_at": now,
            })

    # ---------- segundo usuário na conta ----------
    import bcrypt
    extra_email = "marketing.demo@places.com.br"
    if not await db.cms_clients_auth.find_one({"email": extra_email}):
        await db.cms_clients_auth.insert_one({
            "id": f"cli_{uuid.uuid4().hex[:12]}", "email": extra_email, "name": "Marina Vasques",
            "company": client.get("company") or "", "account_role": "Marketing da incorporadora",
            "parent_client_id": cid,
            "password_hash": bcrypt.hashpw(b"Demo@2026", bcrypt.gensalt()).decode(),
            "is_active": True, "is_deleted": False, "created_at": now,
        })
    print("seed ok")

asyncio.run(main())
