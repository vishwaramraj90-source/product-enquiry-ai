import { describe, it, expect } from "vitest";
import { errorMessage, getImageUrl, resolveApiBaseUrl } from "./api";

describe("API URL and error utilities", () => {
  it("normalizes backend base URLs with or without /api", () => {
    expect(resolveApiBaseUrl("")).toBe("/api");
    expect(resolveApiBaseUrl("https://product-enquiry-ai.onrender.com")).toBe(
      "https://product-enquiry-ai.onrender.com/api"
    );
    expect(resolveApiBaseUrl("https://product-enquiry-ai.onrender.com/")).toBe(
      "https://product-enquiry-ai.onrender.com/api"
    );
    expect(resolveApiBaseUrl("https://product-enquiry-ai.onrender.com/api/")).toBe(
      "https://product-enquiry-ai.onrender.com/api"
    );
  });

  it("handles relative and absolute image URLs safely", () => {
    expect(getImageUrl("")).toBe("");
    expect(
      getImageUrl("https://res.cloudinary.com/hjz7hkxj/image/upload/v1/mouse.png")
    ).toBe("https://res.cloudinary.com/hjz7hkxj/image/upload/v1/mouse.png");
  });

  it("formats timeout and unreachable server errors distinctly", () => {
    expect(errorMessage({ code: "ECONNABORTED" }, "Fallback")).toContain(
      "waking up"
    );
    expect(errorMessage({}, "Fallback")).toBe(
      "Cannot reach the server. Check that the Flask backend is running."
    );
    expect(
      errorMessage({ response: { data: { error: "Invalid login" } } }, "Fallback")
    ).toBe("Invalid login");
  });
});
