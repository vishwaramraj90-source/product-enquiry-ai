
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import EnquiriesPage from "./EnquiriesPage";
import { api } from "../../lib/api";
import { exportEnquiries } from "../../lib/exportEnquiries";

vi.mock("../../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
  },
  errorMessage: vi.fn((err, fallback) => err.message || fallback),
}));

vi.mock("../../lib/exportEnquiries", () => ({
  exportEnquiries: vi.fn(),
}));

const enquiries = [
  {
    id: "1",
    customer_name: "Arun",
    email: "arun@gmail.com",
    phone: "9876543210",
    product_name: "Wireless Headphones",
    message: "Please share the price.",
    status: "New",
    created_at: "2026-12-10T10:00:00Z",
  },
  {
    id: "2",
    customer_name: "Priya",
    email: "priya@gmail.com",
    phone: "9876543211",
    product_name: "Smart Watch",
    message: "Is this available?",
    status: "Resolved",
    created_at: "2026-12-10T11:00:00Z",
  },
];

beforeEach(() => {
  vi.clearAllMocks();
  api.get.mockResolvedValue({
    data: { enquiries },
  });
});

describe("EnquiriesPage", () => {
  it("displays customer enquiries", async () => {
    render(<EnquiriesPage />);

    expect(await screen.findByText("Arun")).toBeInTheDocument();
    expect(screen.getByText("Priya")).toBeInTheDocument();
    expect(screen.getByText("Wireless Headphones")).toBeInTheDocument();
  });

  it("displays enquiry counts", async () => {
    render(<EnquiriesPage />);

    await screen.findByText("Arun");

    expect(screen.getByText("Showing 2 of 2 enquiries")).toBeInTheDocument();
    expect(screen.getByText("Total enquiries")).toBeInTheDocument();
  });

  it("searches enquiries by customer name", async () => {
    const user = userEvent.setup();
    render(<EnquiriesPage />);

    await screen.findByText("Arun");

    await user.type(
      screen.getByLabelText("Search enquiries"),
      "Priya"
    );

    expect(screen.getByText("Priya")).toBeInTheDocument();
    expect(screen.queryByText("Arun")).not.toBeInTheDocument();
  });

  it("filters enquiries by status", async () => {
    const user = userEvent.setup();
    render(<EnquiriesPage />);

    await screen.findByText("Arun");

    await user.selectOptions(
      screen.getByLabelText("Filter by status"),
      "Resolved"
    );

    expect(screen.getByText("Priya")).toBeInTheDocument();
    expect(screen.queryByText("Arun")).not.toBeInTheDocument();
  });

  it("updates an enquiry status", async () => {
    const user = userEvent.setup();

    api.patch.mockResolvedValue({
      data: {
        enquiry: { ...enquiries[0], status: "In Progress" },
      },
    });

    render(<EnquiriesPage />);

    await screen.findByText("Arun");

    await user.selectOptions(
      document.getElementById("status-1"),
      "In Progress"
    );

    await waitFor(() => {
      expect(api.patch).toHaveBeenCalledWith("/admin/enquiries/1", {
        status: "In Progress",
      });
    });

    expect(document.getElementById("status-1")).toHaveValue("In Progress");

expect(
  screen.getByText("Arun").closest("article").querySelector("span")
).toHaveTextContent("In Progress");
  });

  it("exports enquiries as CSV", async () => {
    const user = userEvent.setup();
    render(<EnquiriesPage />);

    await screen.findByText("Arun");

    await user.click(
      screen.getByRole("button", { name: "Download CSV" })
    );

    expect(exportEnquiries).toHaveBeenCalledWith(enquiries);
  });

  it("checks email diagnostics via Check Email Setup button", async () => {
    const user = userEvent.setup();
    api.get.mockImplementation((url) => {
      if (url === "/admin/email-status") {
        return Promise.resolve({
          data: {
            configured: true,
            email_provider: "auto",
            mail_server: "smtp.gmail.com",
            mail_port: 587,
            mail_use_tls: true,
            mail_use_ssl: false,
            has_resend_api_key: false,
            problems: [],
            smtp_check: { ok: true, error: null },
          },
        });
      }
      return Promise.resolve({ data: { enquiries } });
    });

    render(<EnquiriesPage />);
    await screen.findByText("Arun");

    await user.click(screen.getByRole("button", { name: "Check Email Setup" }));

    expect(
      await screen.findByText("Live SMTP connection and authentication succeeded.")
    ).toBeInTheDocument();

    api.post.mockResolvedValue({
      data: { ok: true, provider: "resend", message: "Test email delivered via resend." },
    });
    await user.click(screen.getByRole("button", { name: "Send Test Email" }));
    expect(
      await screen.findByText("Test email delivered via resend.")
    ).toBeInTheDocument();
  });

  it("sends an admin reply from enquiry details modal", async () => {
    const user = userEvent.setup();
    api.post.mockResolvedValue({
      data: {
        message: "Reply sent.",
        email_sent: true,
        enquiry: {
          ...enquiries[0],
          status: "In Progress",
          replies: [
            {
              id: "r1",
              sender: "admin",
              message: "The price is ₹2,499.",
              created_at: "2026-12-14T10:30:00Z",
            },
          ],
        },
      },
    });

    render(<EnquiriesPage />);
    await screen.findByText("Arun");

    await user.click(screen.getAllByRole("button", { name: "View details" })[0]);
    await user.type(
      screen.getByPlaceholderText("Write your reply to the customer..."),
      "The price is ₹2,499."
    );
    await user.click(screen.getByRole("button", { name: "Send Reply" }));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith("/admin/enquiries/1/reply", {
        message: "The price is ₹2,499.",
      });
    });

    expect(await screen.findByText("Reply sent.")).toBeInTheDocument();
  });
});
