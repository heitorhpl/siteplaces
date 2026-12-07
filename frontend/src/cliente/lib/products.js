import { useCallback, useEffect, useState } from "react";
import { clientApi, setActiveProduct, getActiveProduct } from "./api";

/** Produtos do cliente (empreendimentos). Tudo na Inteligência é escopado por
 *  um deles — a seleção fica guardada entre as páginas e entre sessões. */
export function useProducts() {
  const [products, setProducts] = useState([]);
  const [productId, setProductId] = useState(getActiveProduct());
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await clientApi.get("/intel/products");
      const list = data || [];
      setProducts(list);
      const valid = list.some((p) => p.id === getActiveProduct());
      const next = valid ? getActiveProduct() : list[0]?.id || "";
      setActiveProduct(next);
      setProductId(next);
    } catch {
      setProducts([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const select = useCallback((id) => {
    setActiveProduct(id);
    setProductId(id);
  }, []);

  return { products, productId, product: products.find((p) => p.id === productId) || null, select, loading, reload: load };
}
