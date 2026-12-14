import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../../lib/api";
import { ALLOWED_IMAGE_TYPES, CATEGORIES, MAX_IMAGE_MB } from "../../lib/constants";
import Alert from "../../components/Alert";
import ProductImage from "../../components/ProductImage";

const EMPTY = { name: "", description: "", category: "", price: "", stock: "", image_url: "" };

function isValidHttpUrl(raw) {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

// Mirrors the backend rules so most mistakes are caught before upload. The server still validates everything.
function validate(values, { isEdit, imageFile }) {
  const errors = {};
  const name = values.name.trim();
  if (name.length < 2 || name.length > 120) errors.name = "Name must be 2–120 characters.";
  if (values.description.length > 1000) errors.description = "Description must be at most 1000 characters.";
  if (!CATEGORIES.includes(values.category)) errors.category = "Choose a category.";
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

export default function ProductFormPage() {
  const { id } = useParams();
  const isEdit = Boolean(id);
  const navigate = useNavigate();

  const fileInputRef = useRef(null);
  const [values, setValues] = useState(EMPTY);
  const [imageFile, setImageFile] = useState(null);
  const [currentImageUrl, setCurrentImageUrl] = useState("");
  const [loading, setLoading] = useState(isEdit);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const previewUrl = useMemo(() => (imageFile ? URL.createObjectURL(imageFile) : ""), [imageFile]);
  useEffect(() => () => previewUrl && URL.revokeObjectURL(previewUrl), [previewUrl]);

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
          description: p.description || "",
          category: p.category,
          price: String(p.price),
          stock: String(p.stock),
          image_url: externalUrl,
        });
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

  async function handleSubmit(event) {
    event.preventDefault();
    setFormError("");
    const errors = validate(values, { isEdit, imageFile });
    setFieldErrors(errors);
    if (Object.keys(errors).length) return;

    const body = new FormData();
    body.append("name", values.name.trim());
    body.append("description", values.description.trim());
    body.append("category", values.category);
    body.append("price", values.price.trim());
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
        <p className="text-sm text-slate-500"><Link to="/admin/products" className="text-brand hover:underline">Products</Link> / {isEdit ? "Edit" : "Add"}</p>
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
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </Field>

          <Field id="price" label="Price (₹)" error={fieldErrors.price}>
            <input id="price" name="price" inputMode="decimal" className="input" value={values.price} onChange={updateField} disabled={submitting} />
          </Field>

          <Field id="stock" label="Stock quantity" error={fieldErrors.stock}>
            <input id="stock" name="stock" inputMode="numeric" className="input" value={values.stock} onChange={updateField} disabled={submitting} />
          </Field>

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
