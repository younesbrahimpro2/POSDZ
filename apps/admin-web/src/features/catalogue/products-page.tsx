"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Plus, RefreshCw, Search, X } from "lucide-react";
import { useAuth } from "@/features/auth/auth-provider";

type Locale = "ar" | "fr" | "en";
type Product = {
  id: string;
  sku: string;
  barcode: string | null;
  name: string;
  description: string | null;
  unit_code: string;
  selling_price: string;
  cost_price: string | null;
  is_active: boolean;
};
type ProductList = { items: Product[]; page: number; page_size: number; total: number };
type Category = { id: string; name: string; code: string | null; is_active: boolean };
type TaxRule = { id: string; code: string; label: string; rate: string; valid_from: string; valid_until: string | null; is_active: boolean };

const copy: Record<Locale, Record<string, string>> = {
  ar: {
    title: "المنتجات", subtitle: "إدارة الأصناف والباركود والأسعار.",
    add: "إضافة منتج", search: "ابحث بالاسم أو الرمز أو الباركود",
    sku: "رمز المنتج", barcode: "الباركود", name: "اسم المنتج",
    price: "سعر البيع (دج)", cost: "سعر التكلفة (دج)", unit: "الوحدة",
    create: "حفظ المنتج", cancel: "إلغاء", loading: "جارٍ تحميل المنتجات...",
    empty: "لا توجد منتجات بعد", emptyHint: "أضف أول منتج إلى كتالوج مؤسستك.",
    noResults: "لا توجد نتائج مطابقة", retry: "إعادة المحاولة",
    product: "المنتج", status: "الحالة", active: "نشط", inactive: "مؤرشف",
    showing: "إجمالي المنتجات", previous: "السابق", next: "التالي",
    created: "تم حفظ المنتج بنجاح.", createFailed: "تعذر حفظ المنتج.",
    listFailed: "تعذر تحميل المنتجات.", required: "املأ الحقول المطلوبة.",
    addTitle: "إضافة منتج جديد", noBarcode: "بدون باركود",
  },
  fr: {
    title: "Produits", subtitle: "Gérer les articles, codes-barres et prix.",
    add: "Ajouter un produit", search: "Rechercher par nom, référence ou code-barres",
    sku: "Référence", barcode: "Code-barres", name: "Nom du produit",
    price: "Prix de vente (DZD)", cost: "Coût (DZD)", unit: "Unité",
    create: "Enregistrer", cancel: "Annuler", loading: "Chargement des produits...",
    empty: "Aucun produit", emptyHint: "Ajoutez le premier produit au catalogue.",
    noResults: "Aucun résultat", retry: "Réessayer",
    product: "Produit", status: "État", active: "Actif", inactive: "Archivé",
    showing: "Nombre de produits", previous: "Précédent", next: "Suivant",
    created: "Produit enregistré.", createFailed: "Impossible d'enregistrer le produit.",
    listFailed: "Impossible de charger les produits.", required: "Veuillez remplir les champs obligatoires.",
    addTitle: "Nouveau produit", noBarcode: "Sans code-barres",
    category: "Catégorie", noCategory: "Sans catégorie", taxRule: "Règle fiscale", noTaxRule: "Sans taxe", addCategory: "Créer une catégorie",
    categoryName: "Nom de la catégorie", categoryCode: "Code de catégorie",
    saveCategory: "Enregistrer la catégorie", categoryCreated: "Catégorie créée",
    categoryFailed: "Impossible de créer la catégorie",
  },
  en: {
    title: "Products", subtitle: "Manage items, barcodes and prices.",
    add: "Add product", search: "Search by name, SKU or barcode",
    sku: "SKU", barcode: "Barcode", name: "Product name",
    price: "Selling price (DZD)", cost: "Cost price (DZD)", unit: "Unit",
    create: "Save product", cancel: "Cancel", loading: "Loading products...",
    empty: "No products yet", emptyHint: "Add the first item to your organisation catalogue.",
    noResults: "No matching products", retry: "Retry",
    product: "Product", status: "Status", active: "Active", inactive: "Archived",
    showing: "Total products", previous: "Previous", next: "Next",
    created: "Product saved.", createFailed: "Could not save the product.",
    listFailed: "Could not load products.", required: "Complete the required fields.",
    addTitle: "Add a new product", noBarcode: "No barcode",
    category: "Category", noCategory: "No category", taxRule: "Tax rule", noTaxRule: "No tax rule", addCategory: "Create category",
    categoryName: "Category name", categoryCode: "Category code",
    saveCategory: "Save category", categoryCreated: "Category created",
    categoryFailed: "Could not create the category",
  },
};

function formatDzd(value: string, locale: Locale) {
  const localeName = locale === "ar" ? "ar-DZ" : locale === "fr" ? "fr-DZ" : "en-DZ";
  const normalised = value.trim();
  const negative = normalised.startsWith("-");
  const unsigned = negative ? normalised.slice(1) : normalised;
  const [wholePart = "0", fractionPart = "00"] = unsigned.split(".");
  const wholeValue = BigInt(wholePart || "0");
  const fraction = fractionPart.padEnd(2, "0").slice(0, 2);
  const integerText = new Intl.NumberFormat(localeName, {
    maximumFractionDigits: 0,
    useGrouping: true,
  }).format(wholeValue);

  const template = new Intl.NumberFormat(localeName, {
    style: "currency",
    currency: "DZD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).formatToParts(negative ? -0 : 0);
  const numericTypes = new Set(["integer", "group", "decimal", "fraction"]);
  const firstNumeric = template.findIndex((part) => numericTypes.has(part.type));
  const reverseOffset = [...template].reverse().findIndex((part) => numericTypes.has(part.type));
  const lastNumeric = template.length - 1 - reverseOffset;
  const prefix = template.slice(0, firstNumeric).map((part) => part.value).join("");
  const suffix = template.slice(lastNumeric + 1).map((part) => part.value).join("");
  const decimal = template.find((part) => part.type === "decimal")?.value ?? ".";
  return prefix + integerText + decimal + fraction + suffix;
}

type Props = { locale: Locale };

export function ProductsPage({ locale }: Props) {
  const t = copy[locale];
  const { apiFetch } = useAuth();
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [taxRules, setTaxRules] = useState<TaxRule[]>([]);
  const [selectedTaxRuleId, setSelectedTaxRuleId] = useState("");
  const [selectedCategoryId, setSelectedCategoryId] = useState("");
  const [categoryFormOpen, setCategoryFormOpen] = useState(false);
  const [categoryName, setCategoryName] = useState("");
  const [categoryCode, setCategoryCode] = useState("");
  const [categoryBusy, setCategoryBusy] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [searchDraft, setSearchDraft] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [formOpen, setFormOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [success, setSuccess] = useState("");
  const [reload, setReload] = useState(0);
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [barcode, setBarcode] = useState("");
  const [unitCode, setUnitCode] = useState("unit");
  const [sellingPrice, setSellingPrice] = useState("");
  const [costPrice, setCostPrice] = useState("");

  useEffect(() => {
    let active = true;
    const suffix = new URLSearchParams({
      page: String(page),
      page_size: "25",
      active_only: "true",
    });
    if (query) suffix.set("search", query);

    apiFetch(`/products?${suffix.toString()}`)
      .then(async (response) => {
        if (!response.ok) throw new Error(t.listFailed);
        return (await response.json()) as ProductList;
      })
      .then((result) => {
        if (!active) return;
        setProducts(result.items);
        setTotal(result.total);
        setLoadError("");
      })
      .catch((error: unknown) => {
        if (!active) return;
        setLoadError(error instanceof Error ? error.message : t.listFailed);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [apiFetch, page, query, reload, t.listFailed]);

  const submitSearch = useCallback((event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLoading(true);
    setPage(1);
    setQuery(searchDraft.trim());
  }, [searchDraft]);

  async function submitProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaveError("");
    setSuccess("");
    if (!sku.trim() || !name.trim() || !sellingPrice.trim()) {
      setSaveError(t.required);
      return;
    }

    setSubmitting(true);
    try {
      const payload: Record<string, string> = {
        sku: sku.trim(),
        name: name.trim(),
        unit_code: unitCode.trim() || "unit",
        selling_price: sellingPrice.trim(),
      };
      if (barcode.trim()) payload.barcode = barcode.trim();
      if (costPrice.trim()) payload.cost_price = costPrice.trim();
      if (selectedCategoryId) payload.category_id = selectedCategoryId;
      if (selectedTaxRuleId) payload.tax_rule_id = selectedTaxRuleId;

      const response = await apiFetch("/products", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        let message = t.createFailed;
        try {
          const body = (await response.json()) as { detail?: string };
          if (body.detail) message = body.detail;
        } catch {
          // Keep the localised fallback.
        }
        throw new Error(message);
      }

      setSku("");
      setName("");
      setBarcode("");
      setUnitCode("unit");
      setSellingPrice("");
      setCostPrice("");
      setSelectedCategoryId("");
      setSelectedTaxRuleId("");
      setFormOpen(false);
      setSuccess(t.created);
      setPage(1);
      setQuery("");
      setSearchDraft("");
      setLoading(true);
      setReload((value) => value + 1);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : t.createFailed);
    } finally {
      setSubmitting(false);
    }
  }

  useEffect(() => {
    let active = true;
    apiFetch("/categories")
      .then(async (response) => {
        if (!response.ok) throw new Error(t.categoryFailed);
        return (await response.json()) as Category[];
      })
      .then((result) => {
        if (active) setCategories(result);
      })
      .catch(() => {
        if (active) setCategories([]);
      });
    return () => {
      active = false;
    };
  }, [apiFetch, reload, t.categoryFailed]);

  async function submitNewCategory() {
    if (!categoryName.trim()) {
      setSaveError(t.categoryFailed);
      return;
    }
    setCategoryBusy(true);
    setSaveError("");
    try {
      const response = await apiFetch("/categories", {
        method: "POST",
        body: JSON.stringify({
          name: categoryName.trim(),
          code: categoryCode.trim() || null,
        }),
      });
      if (!response.ok) {
        let message = t.categoryFailed;
        try {
          const body = (await response.json()) as { detail?: string };
          if (body.detail) message = body.detail;
        } catch {
          // Keep the localised fallback.
        }
        throw new Error(message);
      }
      const category = (await response.json()) as Category;
      setCategories((current) => [...current, category].sort((a, b) => a.name.localeCompare(b.name)));
      setSelectedCategoryId(category.id);
      setCategoryName("");
      setCategoryCode("");
      setCategoryFormOpen(false);
      setSuccess(t.categoryCreated);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : t.categoryFailed);
    } finally {
      setCategoryBusy(false);
    }
  }

  useEffect(() => {
    let active = true;
    apiFetch("/accounting/tax-rules")
      .then(async (response) => {
        if (!response.ok) throw new Error(t.categoryFailed);
        return (await response.json()) as TaxRule[];
      })
      .then((result) => {
        if (active) setTaxRules(result.filter((rule) => rule.is_active));
      })
      .catch(() => {
        if (active) setTaxRules([]);
      });
    return () => {
      active = false;
    };
  }, [apiFetch, reload, t.categoryFailed]);

  const pageCount = Math.max(1, Math.ceil(total / 25));

  return (
    <section className="products-workspace" dir={locale === "ar" ? "rtl" : "ltr"}>
      <div className="products-heading">
        <div>
          <h1>{t.title}</h1>
          <p>{t.subtitle}</p>
        </div>
        <button className="primary-button" type="button"
          onClick={() => { setFormOpen((value) => !value); setSaveError(""); }}>
          {formOpen ? <X size={17} /> : <Plus size={17} />}
          {formOpen ? t.cancel : t.add}
        </button>
      </div>

      {success && <div className="products-success" role="status">{success}</div>}

      {formOpen && (
        <form className="product-create-panel" onSubmit={submitProduct}>
          <div className="product-panel-title">
            <h2>{t.addTitle}</h2>
            <button className="category-toggle" type="button"
              onClick={() => setCategoryFormOpen((value) => !value)}>
              {t.addCategory}
            </button>
          </div>
          <div className="product-category-picker">
            <label>
              {t.category}
              <select value={selectedCategoryId}
                onChange={(event) => setSelectedCategoryId(event.target.value)}>
                <option value="">{t.noCategory}</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>{category.name}</option>
                ))}
              </select>
            </label>
          </div>
          {categoryFormOpen && (
            <div className="inline-category-form">
              <label>
                {t.categoryName}
                <input value={categoryName} onChange={(event) => setCategoryName(event.target.value)} />
              </label>
              <label>
                {t.categoryCode}
                <input value={categoryCode} onChange={(event) => setCategoryCode(event.target.value)} dir="ltr" />
              </label>
              <button type="button" disabled={categoryBusy} onClick={() => { void submitNewCategory(); }}>
                {categoryBusy ? t.loading : t.saveCategory}
              </button>
            </div>
          )}
          <div className="product-category-picker">
            <label>
              {t.taxRule}
              <select value={selectedTaxRuleId}
                onChange={(event) => setSelectedTaxRuleId(event.target.value)}>
                <option value="">{t.noTaxRule}</option>
                {taxRules.map((rule) => (
                  <option key={rule.id} value={rule.id}>
                    {rule.label} ({rule.code}) — {rule.rate}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="product-form-grid">
            <label>
              {t.sku}
              <input value={sku} onChange={(event) => setSku(event.target.value)} required maxLength={64} />
            </label>
            <label>
              {t.name}
              <input value={name} onChange={(event) => setName(event.target.value)} required maxLength={200} />
            </label>
            <label>
              {t.barcode}
              <input value={barcode} onChange={(event) => setBarcode(event.target.value)} maxLength={100} />
            </label>
            <label>
              {t.unit}
              <input value={unitCode} onChange={(event) => setUnitCode(event.target.value)} maxLength={20} />
            </label>
            <label>
              {t.price}
              <input value={sellingPrice} onChange={(event) => setSellingPrice(event.target.value)}
                inputMode="decimal" placeholder="0.00" required />
            </label>
            <label>
              {t.cost}
              <input value={costPrice} onChange={(event) => setCostPrice(event.target.value)}
                inputMode="decimal" placeholder="0.00" />
            </label>
          </div>
          {saveError && <div className="auth-error" role="alert">{saveError}</div>}
          <div className="product-form-actions">
            <button className="primary-button" type="submit" disabled={submitting}>
              {submitting ? t.loading : t.create}
            </button>
            <button className="auth-secondary product-cancel" type="button" onClick={() => setFormOpen(false)}>
              {t.cancel}
            </button>
          </div>
        </form>
      )}

      <form className="products-search" onSubmit={submitSearch}>
        <Search size={17} aria-hidden="true" />
        <input value={searchDraft} onChange={(event) => setSearchDraft(event.target.value)}
          placeholder={t.search} aria-label={t.search} />
        <button type="submit">{t.search}</button>
      </form>

      <div className="products-list-panel">
        <div className="products-list-top">
          <span>{t.showing}: <strong>{total}</strong></span>
          <button className="icon-button" type="button" aria-label={t.retry}
            onClick={() => { setLoading(true); setReload((value) => value + 1); }}>
            <RefreshCw size={16} />
          </button>
        </div>

        {loading ? (
          <div className="products-empty" role="status">{t.loading}</div>
        ) : loadError ? (
          <div className="products-empty">
            <p>{loadError}</p>
            <button className="auth-secondary products-retry" type="button"
              onClick={() => { setLoading(true); setReload((value) => value + 1); }}>
              {t.retry}
            </button>
          </div>
        ) : products.length === 0 ? (
          <div className="products-empty">
            <div className="empty-icon"><Search size={21} /></div>
            <strong>{query ? t.noResults : t.empty}</strong>
            <p>{t.emptyHint}</p>
          </div>
        ) : (
          <div className="products-table-scroll">
            <table className="products-table">
              <thead>
                <tr>
                  <th>{t.product}</th>
                  <th>{t.sku}</th>
                  <th>{t.barcode}</th>
                  <th>{t.price}</th>
                  <th>{t.status}</th>
                </tr>
              </thead>
              <tbody>
                {products.map((product) => (
                  <tr key={product.id}>
                    <td>
                      <strong>{product.name}</strong>
                      <small>{product.unit_code}</small>
                    </td>
                    <td dir="ltr">{product.sku}</td>
                    <td dir="ltr">{product.barcode || t.noBarcode}</td>
                    <td className="product-price" dir="ltr">{formatDzd(product.selling_price, locale)}</td>
                    <td><span className="product-active">{product.is_active ? t.active : t.inactive}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="products-pagination">
          <button className="auth-secondary" type="button" disabled={page <= 1}
            onClick={() => { setLoading(true); setPage((value) => Math.max(1, value - 1)); }}>
            {t.previous}
          </button>
          <span>{page} / {pageCount}</span>
          <button className="auth-secondary" type="button" disabled={page >= pageCount}
            onClick={() => { setLoading(true); setPage((value) => Math.min(pageCount, value + 1)); }}>
            {t.next}
          </button>
        </div>
      </div>
    </section>
  );
}
