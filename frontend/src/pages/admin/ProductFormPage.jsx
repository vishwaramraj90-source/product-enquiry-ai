import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../../lib/api";
import { ALLOWED_IMAGE_TYPES, CATEGORIES, MAX_IMAGE_MB } from "../../lib/constants";
import Alert from "../../components/Alert";
import ProductImage from "../../components/ProductImage";

const EMPTY = {
  name: "",
  brand: "",
  model_number: "",
  description: "",
  category: "",
  price: "",
  mrp: "",
  rating: "",
  variants: "Standard",
  is_trending: false,
  stock: "",
  image_url: "",
};

function isValidHttpUrl(raw) {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

function validate(values, allowedCategories, { isEdit, imageFile }) {
  const errors = {};
  const name = values.name.trim();
  if (name.length < 2 || name.length > 120) errors.name = "Name must be 2–120 characters.";
  if (values.description.length > 1000) errors.description = "Description must be at most 1000 characters.";
  if (!values.category || !allowedCategories.includes(values.category)) {
    errors.category = "Choose a valid category.";
  }
  const price = Number(values.price);
  if (values.price === "" || Number.isNaN(price) || price <= 0 || price > 10000000) {
    errors.price = "Enter a price between 0.01 and 1,00,00,000.";
  } else if (!/^\d+(\.\d{1,2})?$/.test(values.price.trim())) {
    errors.price = "Use up to 2 decimal places.";
  }
  const stockStr = String(values.stock).trim();
  if (!/^\d+$/.test(stockStr) || Number(stockStr) > 1000000) {
    errors.stock = "Stock must be a whole number between 0 and 10,00,000.";
  }

  const trimmedUrl = values.image_url.trim();
  if (!isEdit && !imageFile && !trimmedUrl) {
    errors.image = "Please choose an image file or provide an image URL.";
  }
  if (!imageFile && trimmedUrl && !isValidHttpUrl(trimmedUrl)) {
    errors.image_url = "Enter a valid URL starting with http:// or https://.";
  }
  if (imageFile) {
    if (!ALLOWED_IMAGE_TYPES.includes(imageFile.type)) errors.image = "Only JPG, JPEG, PNG and WEBP images are allowed.";
    else if (imageFile.size > MAX_IMAGE_MB * 1024 * 1024) errors.image = `Image must be ${MAX_IMAGE_MB} MB or smaller.`;
  }
  return errors;
}

function Field({ id, label, error, children }) {
  return (
    <div>
      <label htmlFor={id} className="label">{label}</label>
      {children}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

function specsObjectToRows(specsObj) {
  if (!specsObj || typeof specsObj !== "object") return [];
  return Object.entries(specsObj).map(([key, value], idx) => ({
    id: `spec-${idx}-${key}`,
    key: String(key),
    value: String(value ?? ""),
  }));
}

export default function ProductFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();

  const fileInputRef = useRef(null);
  const [values, setValues] = useState(EMPTY);
  const [categoryOptions, setCategoryOptions] = useState(CATEGORIES);
  const [specRows, setSpecRows] = useState([]);
  const [imageFile, setImageFile] = useState(null);
  const [currentImageUrl, setCurrentImageUrl] = useState("");
  const [loading, setLoading] = useState(isEdit);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const previewUrl = useMemo(() => (imageFile ? URL.createObjectURL(imageFile) : ""), [imageFile]);
  useEffect(() => () => previewUrl && URL.revokeObjectURL(previewUrl), [previewUrl]);

  // Load dynamic categories including admin-created custom categories
  useEffect(() => {
    api
      .get("/admin/categories")
      .then((res) => {
        const names = (res.data.categories || []).map((c) => c.name).filter(Boolean);
        if (names.length) setCategoryOptions(names);
      })
      .catch(() => {
        // Fallback silently to default CATEGORIES
      });
  }, []);

  useEffect(() => {
    if (!isEdit) return;
    let cancelled = false;
    (async () => {
      try {
        const { data } = await api.get(`/admin/products/${id}`);
        if (cancelled) return;
        const p = data.product;
        const externalUrl = p.image_url && /^https?:\/\//i.test(p.image_url) ? p.image_url : "";
        setValues({
          name: p.name,
          brand: p.brand || "",
          model_number: p.model_number || "",
          description: p.description || "",
          category: p.category,
          price: String(p.price),
          mrp: p.mrp ? String(p.mrp) : "",
          rating: p.rating != null ? String(p.rating) : "",
          variants: Array.isArray(p.variants) && p.variants.length ? p.variants.join(", ") : "Standard",
          is_trending: Boolean(p.is_trending),
          stock: String(p.stock),
          image_url: externalUrl,
        });
        setSpecRows(specsObjectToRows(p.specs));
        if (p.category) {
          setCategoryOptions((prev) => (prev.includes(p.category) ? prev : [...prev, p.category]));
        }
        setCurrentImageUrl(p.image_url || "");
      } catch (err) {
        if (!cancelled) setFormError(errorMessage(err, "Could not load this product."));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, isEdit]);

  function updateField(event) {
    const { name, value } = event.target;
    setValues((v) => ({ ...v, [name]: value }));
    setFieldErrors((e) => ({ ...e, [name]: undefined }));
  }

  function handleImageChange(event) {
    const file = event.target.files?.[0] || null;
    setImageFile(file);
    setFieldErrors((e) => ({ ...e, image: undefined, image_url: undefined }));
  }

  function clearSelectedFile() {
    setImageFile(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function addSpecRow() {
    setSpecRows((prev) => [...prev, { id: `spec-${Date.now()}-${prev.length}`, key: "", value: "" }]);
  }

  function updateSpecRow(rowId, field, nextVal) {
    setSpecRows((prev) => prev.map((r) => (r.id === rowId ? { ...r, [field]: nextVal } : r)));
  }

  function removeSpecRow(rowId) {
    setSpecRows((prev) => prev.filter((r) => r.id !== rowId));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    const errors = validate(values, categoryOptions, { isEdit, imageFile });
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    const specsPayload = {};
    for (const row of specRows) {
      const k = row.key.trim();
      const v = row.value.trim();
      if (k) specsPayload[k] = v;
    }

    const body = new FormData();
    body.append("name", values.name.trim());
    body.append("brand", values.brand.trim());
    body.append("model_number", values.model_number.trim());
    body.append("description", values.description.trim());
    body.append("category", values.category);
    body.append("price", values.price.trim());
    if (values.mrp.trim()) body.append("mrp", values.mrp.trim());
    if (values.rating.trim()) body.append("rating", values.rating.trim());
    body.append("variants", values.variants.trim());
    body.append("specs", JSON.stringify(specsPayload));
    body.append("is_trending", String(Boolean(values.is_trending)));
    body.append("stock", String(values.stock).trim());
    if (imageFile) {
      body.append("image", imageFile);
    } else if (values.image_url.trim()) {
      body.append("image_url", values.image_url.trim());
    }

    setSubmitting(true);
    try {
      if (isEdit) {
        await api.put(`/admin/products/${id}`, body);
      } else {
        await api.post("/admin/products", body);
      }
      navigate("/admin/products", {
        replace: true,
        state: { flash: isEdit ? "Product updated." : "Product added." },
      });
    } catch (err) {
      const serverErrors = err.response?.data?.errors;
      if (serverErrors) setFieldErrors(serverErrors);
      setFormError(errorMessage(err, "Could not save the product. Please try again."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return <p className="text-sm text-slate-500">Loading product…</p>;
  }

  const shownUrl = !previewUrl && (values.image_url.trim() || currentImageUrl);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="text-sm text-slate-500">
          <Link to="/admin/products" className="text-brand hover:underline">Products</Link> / {isEdit ? "Edit" : "Add"}
        </p>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">{isEdit ? "Edit product" : "Add product"}</h1>
      </div>

      <form onSubmit={handleSubmit} noValidate className="card space-y-5">
        <Alert type="error" message={formError} onClose={() => setFormError("")} />

        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field id="name" label="Product name" error={fieldErrors.name}>
              <input id="name" name="name" className="input" value={values.name} onChange={updateField} disabled={submitting} />
            </Field>
          </div>

          <div className="sm:col-span-2">
            <Field id="description" label="Description" error={fieldErrors.description}>
              <textarea id="description" name="description" rows={4} className="input" value={values.description} onChange={updateField} disabled={submitting} />
            </Field>
          </div>

          <Field id="category" label="Category" error={fieldErrors.category}>
            <select id="category" name="category" className="input" value={values.category} onChange={updateField} disabled={submitting}>
              <option value="">Select a category</option>
              {categoryOptions.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <p className="mt-1 text-[11px] text-slate-400">
              Need a new category? <Link to="/admin/categories" className="font-semibold text-brand hover:underline">Manage categories</Link>
            </p>
          </Field>

          <Field id="price" label="Price (₹)" error={fieldErrors.price}>
            <input id="price" name="price" inputMode="decimal" className="input" value={values.price} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="stock" label="Stock quantity" error={fieldErrors.stock}>
            <input id="stock" name="stock" inputMode="numeric" className="input" value={values.stock} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="brand" label="Brand (optional)" error={fieldErrors.brand}>
            <input id="brand" name="brand" className="input" value={values.brand} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="model_number" label="Model number (optional)" error={fieldErrors.model_number}>
            <input id="model_number" name="model_number" className="input" value={values.model_number} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="mrp" label="MRP ₹ (optional)" error={fieldErrors.mrp}>
            <input id="mrp" name="mrp" inputMode="decimal" className="input" value={values.mrp} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="rating" label="Rating 0-5 (optional)" error={fieldErrors.rating}>
            <input id="rating" name="rating" inputMode="decimal" className="input" value={values.rating} onChange={updateField} disabled={submitting} />
          </Field>

          <div className="sm:col-span-2">
            <Field id="variants" label="Variants (comma-separated, e.g. Black, Silver)" error={fieldErrors.variants}>
              <input id="variants" name="variants" className="input" value={values.variants} onChange={updateField} disabled={submitting} />
            </Field>
          </div>

          {/* Structured Specifications Editor */}
          <div className="sm:col-span-2 space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-slate-700">
                  Product Specifications
                </p>
                <p className="text-[11px] text-slate-500">
                  Structured key-value specs displayed on product detail &amp; comparison tables.
                </p>
              </div>
              <button
                type="button"
                onClick={addSpecRow}
                disabled={submitting}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                + Add Spec
              </button>
            </div>

            {specRows.length === 0 ? (
              <p className="text-xs text-slate-400">
                No specifications added yet. Click &quot;+ Add Spec&quot; to add attributes like Battery, Bluetooth, or RAM.
              </p>
            ) : (
              <div className="space-y-2">
                {specRows.map((row) => (
                  <div key={row.id} className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_1fr_auto]">
                    <input
                      type="text"
                      placeholder="Spec name (e.g. Battery)"
                      aria-label="Specification name"
                      className="input py-2 text-xs"
                      value={row.key}
                      onChange={(e) => updateSpecRow(row.id, "key", e.target.value)}
                      disabled={submitting}
                    />
                    <input
                      type="text"
                      placeholder="Value (e.g. 30h)"
                      aria-label="Specification value"
                      className="input py-2 text-xs"
                      value={row.value}
                      onChange={(e) => updateSpecRow(row.id, "value", e.target.value)}
                      disabled={submitting}
                    />
                    <button
                      type="button"
                      onClick={() => removeSpecRow(row.id)}
                      disabled={submitting}
                      className="rounded-xl border border-red-200 bg-white px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50"
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
            {fieldErrors.specs && <p className="text-xs text-red-600">{fieldErrors.specs}</p>}
          </div>

          <div className="sm:col-span-2">
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input
                type="checkbox"
                checked={Boolean(values.is_trending)}
                onChange={(e) => setValues((v) => ({ ...v, is_trending: e.target.checked }))}
                disabled={submitting}
                className="h-4 w-4 rounded border-slate-300 text-brand focus:ring-brand"
              />
              Feature in Trending Deals
            </label>
          </div>

          <Field id="image" label={isEdit ? "Replace image file (optional)" : "Product image"} error={fieldErrors.image}>
            <input ref={fileInputRef} id="image" type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" onChange={handleImageChange} disabled={submitting} className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-lg file:border-0 file:bg-violet-50 file:px-3 file:py-2 file:font-semibold file:text-brand hover:file:bg-violet-100" />
            <p className="mt-1 text-xs text-slate-500">JPG, PNG or WEBP, up to {MAX_IMAGE_MB} MB.</p>
          </Field>

          <div className="sm:col-span-2">
            <Field id="image_url" label="Or image URL (Cloudinary / HTTPS, optional if uploading a file)" error={fieldErrors.image_url}>
              <input
                id="image_url"
                name="image_url"
                type="url"
                placeholder="https://res.cloudinary.com/..."
                className="input"
                value={values.image_url}
                onChange={updateField}
                disabled={submitting || Boolean(imageFile)}
              />
            </Field>
          </div>
        </div>

        {(previewUrl || shownUrl) ? (
          <div className="flex items-center gap-4">
            <div className="h-24 w-24 overflow-hidden rounded-lg bg-slate-100 ring-1 ring-slate-200">
              {previewUrl ? (
                <img src={previewUrl} alt="Product preview" className="h-full w-full object-contain" />
              ) : (
                <ProductImage src={shownUrl} alt="Product preview" className="h-full w-full object-contain" />
              )}
            </div>
            <div className="space-y-1">
              <p className="text-sm text-slate-500">{previewUrl ? "New image (not saved yet)" : "Current image"}</p>
              {previewUrl && (
                <button
                  type="button"
                  onClick={clearSelectedFile}
                  className="text-xs font-semibold text-red-600 hover:underline"
                >
                  Remove selected file
                </button>
              )}
            </div>
          </div>
        ) : isEdit ? (
          <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            This product does not currently have an active image. Upload an image file or enter a valid Cloudinary URL above.
          </div>
        ) : null}

        <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
          <Link to="/admin/products" className="btn-secondary">Cancel</Link>
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? "Saving…" : isEdit ? "Save changes" : "Add product"}
          </button>
        </div>
      </form>
    </div>
  );
}
