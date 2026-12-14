
export function exportEnquiries(enquiries) {
  if (!enquiries.length) {
    alert("No enquiries available to export.");
    return;
  }

  const columns = [
    "Customer Name",
    "Email",
    "Phone",
    "Product",
    "Message",
    "Status",
    "Submitted Date",
  ];

  const escapeCSV = (value) => {
    let text = String(value ?? "");
    if (/^[=+\-@\t\r]/.test(text)) {
      text = `'${text}`;
    }
    const safeValue = text.replace(/"/g, '""');
    return `"${safeValue}"`;
  };

  const rows = enquiries.map((item) => [
    item.customer_name,
    item.email,
    item.phone,
    item.product_name,
    item.message,
    item.status,
    item.created_at,
  ]);

  const csvContent = [
    columns.map(escapeCSV).join(","),
    ...rows.map((row) => row.map(escapeCSV).join(",")),
  ].join("\r\n");

  const blob = new Blob(["\uFEFF" + csvContent], {
    type: "text/csv;charset=utf-8;",
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");

  link.href = url;
  link.download = "customer-enquiries.csv";
  link.click();

  URL.revokeObjectURL(url);
}
