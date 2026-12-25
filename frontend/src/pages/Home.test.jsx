import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import Home from "./Home";
import { api, errorMessage, formatPrice } from "../lib/api";

vi.mock("../auth/AuthContext", () => ({
  useAuth: () => ({
    isUserAuthenticated: false,
    user: null,
    userLogout: vi.fn(),
  }),
}));

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
  },
  errorMessage: vi.fn(),
  formatPrice: vi.fn((value) => `₹${value}`),
  getImageUrl: vi.fn((url) => url || ""),
}));

vi.mock("../components/Chatbot", () => ({
  default: () => null,
}));

vi.mock("../components/CustomerNotificationBell", () => ({
  default: () => null,
  CUSTOMER_TOKEN_KEY: "pea_customer_token",
  CUSTOMER_TOKEN_EVENT: "pea:customer-token",
}));

const products = [
  {
    id: "product-1",
    name: "Wireless Headphones",
    category: "Electronics",
    description: "Premium wireless headphones",
    price: 2499,
    image_url: "",
  },
  {
    id: "product-2",
    name: "Wireless Mouse",
    category: "Accessories",
    description: "Ergonomic wireless mouse",
    price: 899,
    image_url: "",
  },
];

function renderHome() {
  return render(
    <MemoryRouter>
      <Home />
    </MemoryRouter>
  );
}

describe("Customer Homepage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.sessionStorage.clear();
    api.get.mockImplementation((url) => {
      if (url === "/products") return Promise.resolve({ data: { products } });
      if (url === "/deals") return Promise.resolve({ data: { deals: [] } });
      return Promise.resolve({ data: {} });
    });
  });

  it("renders all four clickable official marketplace logos linking to their official websites", async () => {
    renderHome();

    const expected = [
      { alt: "Amazon logo", name: /Visit Amazon official website/i, href: "https://www.amazon.in/" },
      { alt: "Flipkart logo", name: /Visit Flipkart official website/i, href: "https://www.flipkart.com/" },
      { alt: "Meesho logo", name: /Visit Meesho official website/i, href: "https://www.meesho.com/" },
      { alt: "Myntra logo", name: /Visit Myntra official website/i, href: "https://www.myntra.com/" },
    ];

    expect(await screen.findByAltText("Amazon logo")).toBeInTheDocument();
    for (const item of expected) {
      expect(screen.getByAltText(item.alt)).toBeInTheDocument();
      const link = screen.getByRole("link", { name: item.name });
      expect(link).toHaveAttribute("href", item.href);
      expect(link).toHaveAttribute("target", "_blank");
      expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
  });

  it("updates all four marketplace links to official product search URLs when searching", async () => {
    const user = userEvent.setup();
    renderHome();

    const smartInput = await screen.findByLabelText("Smart product search");
    await user.type(smartInput, "Wireless Headphones");

    const expectedSearch = [
      {
        name: /Search Wireless Headphones on Amazon/i,
        href: "https://www.amazon.in/s?k=Wireless%20Headphones",
      },
      {
        name: /Search Wireless Headphones on Flipkart/i,
        href: "https://www.flipkart.com/search?q=Wireless%20Headphones",
      },
      {
        name: /Search Wireless Headphones on Meesho/i,
        href: "https://www.meesho.com/search?q=Wireless%20Headphones",
      },
      {
        name: /Search Wireless Headphones on Myntra/i,
        href: "https://www.myntra.com/wireless-headphones?rawQuery=Wireless%20Headphones",
      },
    ];

    for (const item of expectedSearch) {
      const link = screen.getByRole("link", { name: item.name });
      expect(link).toHaveAttribute("href", item.href);
      expect(link).toHaveAttribute("target", "_blank");
      expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
  });

  it("displays products after loading", async () => {
    renderHome();

    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.getByText("Wireless Mouse")).toBeInTheDocument();
    expect(formatPrice).toHaveBeenCalledWith(2499);
    expect(formatPrice).toHaveBeenCalledWith(899);
  });

  it("shows an error when products cannot be loaded and retries on click", async () => {
    const user = userEvent.setup();
    api.get.mockRejectedValueOnce(new Error("Network error"));
    api.get.mockResolvedValue({ data: { products } });

    errorMessage.mockReturnValue("Unable to load products.");

    renderHome();

    expect(await screen.findByText("Unable to load products.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Wireless Headphones")).toBeInTheDocument();
  });

  it("filters products using the search box", async () => {
    const user = userEvent.setup();

    renderHome();
    await screen.findByText("Wireless Headphones");

    await user.type(screen.getByPlaceholderText("Search products..."), "Mouse");

    expect(screen.getByText("Wireless Mouse")).toBeInTheDocument();
    expect(screen.queryByText("Wireless Headphones")).not.toBeInTheDocument();
  });

  it("filters products by category", async () => {
    const user = userEvent.setup();

    renderHome();
    await screen.findByText("Wireless Headphones");

    await user.click(screen.getByRole("button", { name: "Electronics" }));

    expect(screen.getByText("Wireless Headphones")).toBeInTheDocument();
    expect(screen.queryByText("Wireless Mouse")).not.toBeInTheDocument();
  });

  it("submits a customer enquiry successfully", async () => {
    const user = userEvent.setup();

    api.post.mockResolvedValue({
      data: {
        message: "Your enquiry has been submitted successfully.",
      },
    });

    renderHome();
    await screen.findByText("Wireless Headphones");

    await user.click(screen.getAllByRole("button", { name: "Send Enquiry" })[0]);

    await user.type(screen.getByPlaceholderText("Enter your name"), "Test Customer");
    await user.type(screen.getByPlaceholderText("you@example.com"), "customer@example.com");
    await user.type(screen.getByPlaceholderText("Enter your phone number"), "9876543210");
    await user.type(
      screen.getByPlaceholderText("What would you like to know about this product?"),
      "Please share more details."
    );

    await user.click(screen.getByRole("button", { name: "Submit Enquiry" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/enquiries", {
        customer_name: "Test Customer",
        email: "customer@example.com",
        phone: "9876543210",
        message: "Please share more details.",
        product_id: "product-1",
      });
    });

    expect(
      await screen.findByText("Your enquiry has been submitted successfully.")
    ).toBeInTheDocument();
  });

  it("allows selecting products into comparison tray", async () => {
    const user = userEvent.setup();
    renderHome();

    await screen.findByText("Wireless Headphones");
    await user.click(screen.getAllByRole("button", { name: "+ Add to Compare" })[0]);
    expect(screen.getByText("1 selected for comparison")).toBeInTheDocument();
  });

  it("validates enquiry fields before submitting", async () => {
    const user = userEvent.setup();
    renderHome();

    await screen.findByText("Wireless Headphones");
    await user.click(screen.getAllByRole("button", { name: "Send Enquiry" })[0]);
    await user.click(screen.getByRole("button", { name: "Submit Enquiry" }));

    expect(api.post).not.toHaveBeenCalled();
    expect(screen.getByText("Enter your name (1–100 characters).")).toBeInTheDocument();
  });
});
