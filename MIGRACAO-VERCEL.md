# Migração Emergent → Vercel

Este repositório roda nos dois lugares. **Sem as variáveis novas, tudo funciona como
antes no Emergent.** Na Vercel, cada integração da Emergent é trocada por uma
equivalente própria, escolhida por variável de ambiente.

## O que mudou no código

| Parte | Antes (Emergent) | Agora (escolhido por variável) | Arquivo |
|---|---|---|---|
| Arquivos (imagens, vídeos, PDFs) | objstore da Emergent | `STORAGE_BACKEND=s3`: AWS S3, Cloudflare R2, Backblaze… | `backend/storage.py` |
| IA (Claude/GPT, voz, imagem) | chave universal Emergent | `AI_PROVIDER=gateway` (Vercel AI Gateway) ou `direct` (Anthropic/OpenAI) | `backend/llm.py` |
| E-mail | e-mail da Emergent | `EMAIL_PROVIDER=resend` | `backend/emailer.py` |
| Login Google (painel e área do cliente) | auth.emergentagent.com | `AUTH_PROVIDER=google` (OAuth próprio) | `backend/auth_google.py` |
| Prévia de importação de planilha | memória do processo | banco (`cms_bi_import_previews`, expira em 1 h) | `backend/business_metrics.py` |
| Tarefas em segundo plano | `asyncio.create_task` | mesma coisa + espera no fim da requisição na Vercel | `backend/bg.py` |
| Upload de mídia acima de 4,5 MB | passava pela API | vai direto do navegador ao bucket (URL assinada) | `frontend/src/admin/lib/upload.js` |
| Download/mídia acima de 4 MB | passava pela API | redireciona para URL assinada do bucket | `backend/storage.py` |
| Export para migração | — | `/api/admin/migration/*` | `backend/migration.py` |
| Índices do banco | — | `POST /api/admin/migration/ensure-indexes` | `backend/migration.py` |
| Hospedagem | servidor do Emergent | `api/index.py` + `vercel.json` + `requirements.txt` | raiz |

As chaves dos arquivos (`places-cms/media/<id>.jpg` etc.) são as mesmas em qualquer
armazenamento, então a migração copia os arquivos sem reescrever o banco.

## Variáveis de ambiente na Vercel

Obrigatórias:

| Variável | Exemplo / observação |
|---|---|
| `MONGO_URL` | string `mongodb+srv://…` do MongoDB Atlas |
| `DB_NAME` | mesmo nome do banco de produção |
| `CLIENT_JWT_SECRET` | **o mesmo valor de hoje no Emergent**, senão todo cliente logado cai |
| `PUBLIC_SITE_URL` | `https://agenciaplaces.com.br` |
| `STORAGE_BACKEND` | `s3` |
| `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` | credenciais do bucket |
| `S3_ENDPOINT_URL` | R2: `https://<conta>.r2.cloudflarestorage.com` (vazio para AWS) |
| `S3_REGION` | R2: `auto`; AWS: ex. `sa-east-1` |
| `AUTH_PROVIDER` | `google` |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | OAuth do Google Cloud |
| `AI_PROVIDER` | `gateway` ou `direct` |
| `AI_GATEWAY_API_KEY` | se `gateway` |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | se `direct`; a OpenAI também é usada para voz (TTS) e ícones |
| `EMAIL_PROVIDER` | `resend` |
| `RESEND_API_KEY`, `EMAIL_FROM_ADDRESS` | endereço de domínio verificado no Resend |

Opcionais: `ADMIN_EMAILS_EXTRA`, `EMAIL_FROM_NAME`, `EMAIL_REPLY_TO`, `CORS_ORIGINS`,
`AI_MODEL_MAP` (JSON para trocar nomes de modelo), `PUBLIC_API_URL`,
`ALLOWED_REDIRECT_ORIGINS`, `PRERENDER_BACKEND_URL` (build: de onde o
pré-render lê cases/insights para as meta tags).

## Configurações fora do código

**Google Cloud (OAuth):** tipo "Aplicativo da Web"; URIs de redirecionamento
autorizados: `https://agenciaplaces.com.br/api/auth/google/callback` e a URL
`*.vercel.app` do projeto (para testar antes da virada).

**Bucket, regra de CORS** (envio direto do painel e downloads grandes):

```json
[{
  "AllowedOrigins": ["https://agenciaplaces.com.br", "https://<projeto>.vercel.app"],
  "AllowedMethods": ["GET", "PUT", "HEAD"],
  "AllowedHeaders": ["*"],
  "ExposeHeaders": ["ETag"],
  "MaxAgeSeconds": 3600
}]
```

**MongoDB Atlas:** liberar acesso de rede `0.0.0.0/0` (a Vercel não tem IP fixo
no plano padrão) e usar usuário com senha forte.

## Passo a passo da migração de dados

1. Publicar no Emergent a versão com a rota de export (branch desta migração).
2. Logado como admin no site atual, baixar:
   - `https://agenciaplaces.com.br/api/admin/migration/manifest` (conferência)
   - `…/api/admin/migration/collections.zip`
   - `…/api/admin/migration/files.zip?offset=0&limit=50`, depois `offset=50`, `100`…
     até o cabeçalho `X-Migration-Remaining` ser `0`.
3. Rodar o import apontando para o Atlas e o bucket:
   ```bash
   pip install -r requirements.txt
   MONGO_URL=… DB_NAME=… STORAGE_BACKEND=s3 S3_BUCKET=… S3_ACCESS_KEY_ID=… \
   S3_SECRET_ACCESS_KEY=… S3_ENDPOINT_URL=… \
   python scripts/migration_import.py --collections places-collections-*.zip \
     --files places-files-*.zip --replace
   ```
   O script cria os índices e confere que todo arquivo citado no banco existe no bucket.
4. Testar na URL `*.vercel.app`.
5. Congelar o CMS antigo, repetir os passos 2 e 3 (cópia final, com `--replace`) e
   apontar o DNS de `agenciaplaces.com.br` para a Vercel.

## Limites da Vercel a saber

- Requisição e resposta de função: até 4,5 MB. Mídia do painel e downloads grandes já
  contornam isso. **Uploads de PDF/planilha na área do cliente e no admin (contratos,
  aprovações, publicações, fontes de dados) continuam passando pela função**, então
  arquivos acima de ~4,5 MB nesses formulários vão falhar na Vercel.
- Duração máxima da função: 300 s (`vercel.json`). A tradução em lote ("traduzir tudo")
  roda dentro desse tempo; se for interrompida, o job fica marcado como `interrupted`
  depois de 20 min e pode ser reiniciado (só traduz o que falta).
- Os crons do Emergent (`.emergent/crons.yml`) estão desligados; não foram recriados.
- Plano Hobby da Vercel é só para uso não comercial; para o site da agência, use o Pro.

## Testes

```bash
# MongoDB local + S3 local (moto_server) + servidor com as variáveis da Vercel
REACT_APP_BACKEND_URL=http://127.0.0.1:8001 pytest backend/tests/test_vercel_migration.py -n 0
```

A suíte antiga (`backend/tests`, `tests/`) foi rodada contra o código original e o
novo, num banco vazio: as falhas são idênticas nos dois (dependem dos dados de produção
e da IA ligada) e o código novo ainda corrigiu os 5 testes de upload.
