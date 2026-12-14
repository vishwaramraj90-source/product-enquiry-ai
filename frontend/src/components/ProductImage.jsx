import { useEffect, useState } from "react";
import { getImageUrl } from "../lib/api";

export default function ProductImage({
  src,
  alt,
  className = "h-full w-full object-contain",
  fallbackClassName = "",
  fallbackText = "No image available",
}) {
  const [failed, setFailed] = useState(false);
  const resolved = getImageUrl(src);

  useEffect(() => {
    setFailed(false);
  }, [resolved]);

  if (!resolved || failed) {
    return (
      <div
        className={`flex h-full w-full flex-col items-center justify-center gap-1.5 bg-slate-100 p-3 text-center text-slate-400 ${fallbackClassName}`}
        role="img"
        aria-label={alt || fallbackText}
      >
        <svg
          className="h-8 w-8 shrink-0 text-slate-300"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          aria-hidden="true"
        >
          <rect x="3" y="4" width="18" height="16" rx="2" />
          <circle cx="8.5" cy="9.5" r="1.5" />
          <path d="M21 15l-4.5-4.5a1.5 1.5 0 0 0-2.1 0L7 18" />
        </svg>
        {fallbackText && (
          <span className="text-xs font-medium text-slate-400">
            {fallbackText}
          </span>
        )}
      </div>
    );
  }

  return (
    <img
      src={resolved}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
