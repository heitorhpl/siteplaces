// Usado só no build da Vercel (ver vercel.json): tira do package.json os pacotes
// de ferramenta do Emergent, baixados de assets.emergent.sh. O craco.config.js
// já funciona sem eles. No Emergent este script não roda e nada muda.
import fs from "node:fs";

const file = new URL("../package.json", import.meta.url);
const pkg = JSON.parse(fs.readFileSync(file, "utf8"));
let removed = [];
for (const section of ["dependencies", "devDependencies"]) {
  for (const [name, spec] of Object.entries(pkg[section] || {})) {
    if (String(spec).includes("emergent.sh") || name.startsWith("@emergentbase/")) {
      delete pkg[section][name];
      removed.push(name);
    }
  }
}
fs.writeFileSync(file, JSON.stringify(pkg, null, 2) + "\n");
console.log(removed.length ? `Removidos: ${removed.join(", ")}` : "Nada a remover");
