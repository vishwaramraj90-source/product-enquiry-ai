import { describe, it, expect, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import ProductImage from "./ProductImage";

vi.mock("../lib/api", () => ({
  getImageUrl: vi.fn((url) => url || ""),
}));

describe("ProductImage", () => {
  it("renders the image when a valid URL is provided", () => {
    render(
      <ProductImage
        src="https://res.cloudinary.com/hjz7hkxj/image/upload/v1797080326/0b2fe0d961ee4b9e816199dfa227a9ac.png"
        alt="Wireless Mouse"
      />
    );
    const img = screen.getByRole("img", { name: "Wireless Mouse" });
    expect(img).toHaveAttribute(
      "src",
      "https://res.cloudinary.com/hjz7hkxj/image/upload/v1797080326/0b2fe0d961ee4b9e816199dfa227a9ac.png"
    );
  });

  it("renders fallback placeholder when URL is empty", () => {
    render(<ProductImage src="" alt="Wireless Mouse" />);
    expect(screen.getByText("No image available")).toBeInTheDocument();
  });

  it("switches to fallback placeholder when the image fails to load", () => {
    render(
      <ProductImage src="https://example.com/broken.png" alt="Broken Product" />
    );
    const img = screen.getByRole("img", { name: "Broken Product" });
    fireEvent.error(img);
    expect(screen.getByText("No image available")).toBeInTheDocument();
  });
});
