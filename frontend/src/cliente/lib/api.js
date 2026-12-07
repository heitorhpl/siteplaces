import axios from "axios";

const BASE = `${process.env.REACT_APP_BACKEND_URL}/api/client`;

// Client Area API — cookie-based (withCredentials) + optional bearer token
export const clientApi = axios.create({
  baseURL: BASE,
  withCredentials: true,
});

export const CLIENT_API_BASE = BASE;

// Produto ativo (empreendimento): toda a Inteligência é lida e gravada dentro
// de um produto, então o id viaja junto em /intel, /research e /trends.
let activeProductId = localStorage.getItem("places_active_product") || "";

export function setActiveProduct(id) {
  activeProductId = id || "";
  if (id) localStorage.setItem("places_active_product", id);
  else localStorage.removeItem("places_active_product");
}

export function getActiveProduct() {
  return activeProductId;
}

clientApi.interceptors.request.use((config) => {
  if (activeProductId && /\/(intel|research|trends)(\/|$|\?)/.test(config.url || "")) {
    config.params = { product_id: activeProductId, ...(config.params || {}) };
  }
  return config;
});
