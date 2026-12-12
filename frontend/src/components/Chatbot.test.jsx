
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Chatbot from "./Chatbot";
import { api, errorMessage } from "../lib/api";

vi.mock("../lib/api", () => ({
  api: {
    post: vi.fn(),
  },
  errorMessage: vi.fn(),
}));

describe("Chatbot Component", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    HTMLElement.prototype.scrollIntoView = vi.fn();
  });

  it("opens and closes the chatbot", async () => {
    const user = userEvent.setup();
    render(<Chatbot />);

    await user.click(
      screen.getByRole("button", { name: "Open chatbot" })
    );

    expect(screen.getByText("Product Enquiry AI")).toBeInTheDocument();

    expect(
      screen.getByPlaceholderText("Ask about our products...")
    ).toBeInTheDocument();

    // Select the header close button (the first matching button).
    await user.click(
      screen.getAllByRole("button", { name: "Close chatbot" })[0]
    );

    expect(
      screen.queryByPlaceholderText("Ask about our products...")
    ).not.toBeInTheDocument();
  });

  it("sends a customer message and displays the AI response", async () => {
    const user = userEvent.setup();

    api.post.mockResolvedValue({
      data: { reply: "We have wireless headphones available." },
    });

    render(<Chatbot />);

    await user.click(screen.getByRole("button", { name: "Open chatbot" }));

    await user.type(
      screen.getByPlaceholderText("Ask about our products..."),
      "What products are available?"
    );

    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(
      screen.getByText("What products are available?")
    ).toBeInTheDocument();

    expect(
      await screen.findByText("We have wireless headphones available.")
    ).toBeInTheDocument();

    expect(api.post).toHaveBeenCalledWith("/assistant/chat", {
      message: "What products are available?",
    });
  });

  it("shows the loading indicator while waiting for AI", async () => {
    const user = userEvent.setup();
    let resolveRequest;

    api.post.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRequest = resolve;
        })
    );

    render(<Chatbot />);

    await user.click(screen.getByRole("button", { name: "Open chatbot" }));

    await user.type(
      screen.getByPlaceholderText("Ask about our products..."),
      "Tell me about headphones"
    );

    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(screen.getByText("Thinking...")).toBeInTheDocument();

    resolveRequest({
      data: { reply: "Here are the headphones." },
    });

    expect(
      await screen.findByText("Here are the headphones.")
    ).toBeInTheDocument();

    expect(screen.queryByText("Thinking...")).not.toBeInTheDocument();
  });

  it("displays an error message when the API request fails", async () => {
    const user = userEvent.setup();

    api.post.mockRejectedValue(new Error("Network error"));

    errorMessage.mockReturnValue(
      "Sorry, something went wrong. Please try again."
    );

    render(<Chatbot />);

    await user.click(screen.getByRole("button", { name: "Open chatbot" }));

    await user.type(
      screen.getByPlaceholderText("Ask about our products..."),
      "Show available products"
    );

    await user.click(screen.getByRole("button", { name: "Send" }));

    expect(
      await screen.findByText(
        "Sorry, something went wrong. Please try again."
      )
    ).toBeInTheDocument();
  });
});
